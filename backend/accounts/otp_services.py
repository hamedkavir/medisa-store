"""Database-backed OTP foundation; deliberately contains no HTTP or SMS code."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone as datetime_timezone
from uuid import UUID, uuid4

from django.conf import settings
from django.db import transaction

from accounts.models import PhoneOTP, PhoneOTPThrottle
from accounts.otp_security import (
    create_ip_fingerprint,
    create_otp_digest,
    generate_otp,
    is_otp_expired,
)
from accounts.otp_throttling import (
    OTPThrottleHistoryCorrupt,
    datetime_to_microseconds,
    lock_throttle_identity,
    lock_otp_throttles,
    record_allowed_events,
    validate_event_timestamps,
)
from accounts.phone_numbers import normalize_iranian_mobile


OTP_TTL = timedelta(seconds=120)
HISTORY_RETENTION = timedelta(days=7)


@dataclass(frozen=True)
class OTPReservation:
    """A pending challenge plus its transient code for a future SMS adapter."""

    challenge: PhoneOTP
    code: str = field(repr=False)


def reserve_otp_challenge(*, phone_number, request_ip, now=None):
    """Reserve rate-limit capacity and create a pending challenge, without sending."""
    now = datetime.now(datetime_timezone.utc) if now is None else now
    datetime_to_microseconds(now)
    phone_number = normalize_iranian_mobile(phone_number)
    request_ip_fingerprint = create_ip_fingerprint(
        ip_address=request_ip,
        key=settings.MEDISA_IP_HMAC_KEY,
    )

    with transaction.atomic():
        throttle_rows = lock_otp_throttles(
            phone_number=phone_number,
            request_ip_fingerprint=request_ip_fingerprint,
            now=now,
        )
        # They are returned in the documented lock order: phone, request IP.
        record_allowed_events(throttle_rows, now=now)

        phone_throttle = throttle_rows[0]
        phone_throttle.next_generation += 1
        phone_throttle.last_activity_at = now
        phone_throttle.save(
            update_fields=("next_generation", "last_activity_at", "updated_at")
        )

        challenge_id = uuid4()
        code = generate_otp()
        key_id = settings.MEDISA_OTP_ACTIVE_KEY_ID
        digest = create_otp_digest(
            code=code,
            phone_number=phone_number,
            challenge_id=challenge_id,
            generation=phone_throttle.next_generation,
            key=settings.MEDISA_OTP_HMAC_KEYS[key_id],
        )
        challenge = PhoneOTP.objects.create(
            id=challenge_id,
            phone_number=phone_number,
            request_ip_fingerprint=request_ip_fingerprint,
            generation=phone_throttle.next_generation,
            code_digest=digest,
            key_id=key_id,
            status=PhoneOTP.Status.PENDING,
            requested_at=now,
        )
    return OTPReservation(challenge=challenge, code=code)


def record_delivery_success(*, challenge_id, sent_at=None):
    """Activate a delivery; return ``None`` if cleanup already removed it."""
    sent_at = datetime.now(datetime_timezone.utc) if sent_at is None else sent_at
    datetime_to_microseconds(sent_at)
    try:
        phone_number = PhoneOTP.objects.values_list("phone_number", flat=True).get(pk=challenge_id)
    except PhoneOTP.DoesNotExist:
        return None

    with transaction.atomic():
        lock_throttle_identity(PhoneOTPThrottle.Scope.PHONE, {"phone_number": phone_number})
        phone_throttle = PhoneOTPThrottle.objects.select_for_update().filter(
            scope=PhoneOTPThrottle.Scope.PHONE, phone_number=phone_number
        ).first()
        challenge = PhoneOTP.objects.select_for_update().filter(
            pk=challenge_id, phone_number=phone_number
        ).first()
        if challenge is None:
            return None
        if phone_throttle is None:
            raise RuntimeError("OTP challenge exists without its phone throttle mutex.")
        if challenge.status != PhoneOTP.Status.PENDING:
            return challenge
        if sent_at < challenge.requested_at:
            raise ValueError("Delivery timestamp cannot precede the OTP request.")

        sent_challenges = list(
            PhoneOTP.objects.select_for_update()
            .filter(
                phone_number=challenge.phone_number,
                status=PhoneOTP.Status.SENT,
            )
            .order_by("generation")
        )
        for active in sent_challenges:
            if is_otp_expired(expires_at=active.expires_at, now=sent_at):
                active.transition_to(PhoneOTP.Status.EXPIRED)
                active.save(update_fields=("status",))
                if phone_throttle.active_generation == active.generation:
                    phone_throttle.active_generation = None

        if challenge.generation <= phone_throttle.last_activated_generation:
            challenge.transition_to(PhoneOTP.Status.INVALIDATED)
            challenge.save(update_fields=("status",))
            phone_throttle.last_activity_at = sent_at
            phone_throttle.save(update_fields=("active_generation", "last_activity_at", "updated_at"))
            return challenge

        for active in sent_challenges:
            if active.status == PhoneOTP.Status.SENT:
                active.transition_to(PhoneOTP.Status.INVALIDATED)
                active.save(update_fields=("status",))

        challenge.transition_to(
            PhoneOTP.Status.SENT,
            sent_at=sent_at,
            expires_at=sent_at + OTP_TTL,
        )
        challenge.save(update_fields=("status", "sent_at", "expires_at"))
        phone_throttle.last_activated_generation = challenge.generation
        phone_throttle.active_generation = challenge.generation
        phone_throttle.last_activity_at = sent_at
        phone_throttle.save(
            update_fields=(
                "last_activated_generation",
                "active_generation",
                "last_activity_at",
                "updated_at",
            )
        )
        return challenge


def record_delivery_failure(*, challenge_id, reason=PhoneOTP.FailureReason.DELIVERY_FAILED, failed_at=None):
    """Record failure; return ``None`` if cleanup already removed the challenge."""
    failed_at = datetime.now(datetime_timezone.utc) if failed_at is None else failed_at
    datetime_to_microseconds(failed_at)
    try:
        phone_number = PhoneOTP.objects.values_list("phone_number", flat=True).get(pk=challenge_id)
    except PhoneOTP.DoesNotExist:
        return None

    with transaction.atomic():
        lock_throttle_identity(PhoneOTPThrottle.Scope.PHONE, {"phone_number": phone_number})
        phone_throttle = PhoneOTPThrottle.objects.select_for_update().filter(
            scope=PhoneOTPThrottle.Scope.PHONE, phone_number=phone_number
        ).first()
        challenge = PhoneOTP.objects.select_for_update().filter(
            pk=challenge_id, phone_number=phone_number
        ).first()
        if challenge is None:
             return None
        if phone_throttle is None:
            raise RuntimeError("OTP challenge exists without its phone throttle mutex.")
        if challenge.status == PhoneOTP.Status.PENDING:
            if failed_at < challenge.requested_at:
                raise ValueError("Failure timestamp cannot precede the OTP request.")
            challenge.transition_to(
                PhoneOTP.Status.FAILED,
                failure_reason=reason,
            )
            challenge.save(update_fields=("status", "failure_reason"))
            phone_throttle.last_activity_at = failed_at
            phone_throttle.save(update_fields=("last_activity_at", "updated_at"))
        return challenge


def record_verification_ip_attempt(*, phone_number, request_ip, now=None):
    """Record Verify IP within the caller's complete verification transaction.

    An outer ``transaction.atomic()`` must remain open through challenge
    locking, the verification outcome, and any attempt-count update. This
    helper does not start or commit its own transaction.
    """
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError(
            "record_verification_ip_attempt() requires an outer transaction.atomic() block."
        )
    now = datetime.now(datetime_timezone.utc) if now is None else now
    datetime_to_microseconds(now)
    phone_number = normalize_iranian_mobile(phone_number)
    verify_ip_fingerprint = create_ip_fingerprint(
        ip_address=request_ip,
        key=settings.MEDISA_IP_HMAC_KEY,
    )
    rows = lock_otp_throttles(
        phone_number=phone_number,
        verify_ip_fingerprint=verify_ip_fingerprint,
        now=now,
    )
    # The phone mutex is acquired first; only the Verify IP event is counted.
    record_allowed_events([rows[1]], now=now)
    rows[0].last_activity_at = now
    rows[0].save(update_fields=("last_activity_at", "updated_at"))


def purge_otp_history(*, now=None, batch_size=500):
    """Remove request history older than seven days and idle throttle mutexes.

    Every challenge and mutex cleanup uses the same transaction-scoped
    advisory identity lock as request handling. Stale pending and sent
    challenges are transitioned to terminal states before being deleted.
    """
    if type(batch_size) is not int or batch_size <= 0:
        raise ValueError("batch_size must be a positive integer.")
    now = datetime.now(datetime_timezone.utc) if now is None else now
    datetime_to_microseconds(now)
    cutoff = now - HISTORY_RETENTION
    old_challenges = list(
        PhoneOTP.objects.filter(requested_at__lt=cutoff)
        .order_by("phone_number", "generation")
        .values_list("pk", "phone_number")[:batch_size]
    )
    deleted_otp_count = 0
    for challenge_id, phone_number in old_challenges:
        with transaction.atomic():
            identity = {"phone_number": phone_number}
            lock_throttle_identity(PhoneOTPThrottle.Scope.PHONE, identity)
            phone_throttle = (
                PhoneOTPThrottle.objects.select_for_update()
                .filter(scope=PhoneOTPThrottle.Scope.PHONE, **identity)
                .first()
            )
            challenge = PhoneOTP.objects.select_for_update().filter(pk=challenge_id).first()
            if challenge is None:
                continue
            if phone_throttle is None:
                raise RuntimeError(
                    "OTP challenge exists without its phone throttle mutex."
                )
            if challenge.requested_at >= cutoff:
                continue
            if challenge.status == PhoneOTP.Status.PENDING:
                challenge.transition_to(
                    PhoneOTP.Status.FAILED,
                    failure_reason=PhoneOTP.FailureReason.DELIVERY_TIMEOUT,
                )
                challenge.save(update_fields=("status", "failure_reason"))
            elif challenge.status == PhoneOTP.Status.SENT:
                challenge.transition_to(PhoneOTP.Status.EXPIRED)
                challenge.save(update_fields=("status",))
            if phone_throttle and phone_throttle.active_generation == challenge.generation:
                phone_throttle.active_generation = None
                phone_throttle.save(update_fields=("active_generation", "updated_at"))
            challenge.delete()
            deleted_otp_count += 1

    stale_candidates = list(
        PhoneOTPThrottle.objects.filter(last_activity_at__lt=cutoff)
        .order_by("scope", "pk")
        .values_list("pk", "scope", "phone_number", "ip_fingerprint")[:batch_size]
    )
    deleted_throttle_count = 0
    scope_order = {
        PhoneOTPThrottle.Scope.PHONE: 0,
        PhoneOTPThrottle.Scope.REQUEST_IP: 1,
        PhoneOTPThrottle.Scope.VERIFY_IP: 2,
    }
    for throttle_id, scope, phone_number, ip_fingerprint in sorted(
        stale_candidates, key=lambda item: (scope_order[item[1]], item[0])
    ):
        identity = {"phone_number": phone_number} if scope == PhoneOTPThrottle.Scope.PHONE else {"ip_fingerprint": ip_fingerprint}
        with transaction.atomic():
            lock_throttle_identity(scope, identity)
            throttle = (
                PhoneOTPThrottle.objects.select_for_update()
                .filter(pk=throttle_id)
                .first()
            )
            if throttle is None or throttle.last_activity_at >= cutoff:
                continue
            try:
                events = validate_event_timestamps(
                    throttle.event_timestamps,
                    now_us=datetime_to_microseconds(now),
                    allow_older=True,
                )
            except OTPThrottleHistoryCorrupt:
                # Corrupt ledgers cannot safely justify deleting a rate-limit mutex.
                continue
            recent_events = [event for event in events if event >= datetime_to_microseconds(cutoff)]
            if len(recent_events) != len(events):
                # This is explicit seven-day retention cleanup, not quota-time
                # normalization. Malformed values and ordering remain untouched.
                throttle.event_timestamps = recent_events
                throttle.save(update_fields=("event_timestamps", "updated_at"))
            if throttle.scope == PhoneOTPThrottle.Scope.PHONE and PhoneOTP.objects.filter(
                phone_number=throttle.phone_number,
            ).exists():
                continue
            throttle.delete()
            deleted_throttle_count += 1

    return {
        "phone_otp_rows": deleted_otp_count,
        "throttle_rows": deleted_throttle_count,
    }
