"""Database-backed OTP foundation; deliberately contains no HTTP or SMS code."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone as datetime_timezone
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from accounts.models import PhoneOTP, PhoneOTPThrottle
from accounts.otp_security import (
    create_ip_fingerprint,
    create_otp_digest,
    compare_otp_digest,
    generate_otp,
    can_attempt_otp,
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


def _is_duplicate_phone_validation_error(error):
    """Recognize only User.full_clean()'s unique phone field error."""
    error_dict = getattr(error, "error_dict", None)
    if not isinstance(error_dict, dict) or set(error_dict) != {"phone_number"}:
        return False
    field_errors = error_dict["phone_number"]
    return bool(field_errors) and all(
        getattr(field_error, "code", None) == "unique"
        for field_error in field_errors
    )


@dataclass(frozen=True)
class OTPReservation:
    """A pending challenge plus its transient code for a future SMS adapter."""

    challenge: PhoneOTP
    code: str = field(repr=False)


@dataclass(frozen=True)
class OTPVerificationResult:
    """Publicly indistinguishable verification outcome and optional user."""

    user: object = None

    @property
    def accepted(self):
        return self.user is not None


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


def record_verification_ip_attempt(*, request_ip, phone_number=None, now=None):
    """Record one Verify IP event, optionally locking a valid phone first.

    Invalid/missing phone input still consumes the independent Verify IP
    quota. A valid phone uses the shared phone -> Verify IP lock order.
    """
    now = datetime.now(datetime_timezone.utc) if now is None else now
    datetime_to_microseconds(now)
    try:
        phone_number = normalize_iranian_mobile(phone_number) if phone_number is not None else None
    except ValidationError:
        phone_number = None
    verify_ip_fingerprint = create_ip_fingerprint(
        ip_address=request_ip,
        key=settings.MEDISA_IP_HMAC_KEY,
    )
    with transaction.atomic():
        rows = lock_otp_throttles(
            phone_number=phone_number,
            verify_ip_fingerprint=verify_ip_fingerprint,
            now=now,
        )
        # The phone mutex is acquired first when available; only the Verify
        # IP event is counted, never the Request IP quota.
        record_allowed_events([rows[-1]], now=now)
        if phone_number is not None:
            rows[0].last_activity_at = now
            rows[0].save(update_fields=("last_activity_at", "updated_at"))


def verify_otp_challenge(*, phone_number, code, now=None):
    """Atomically verify and consume the active challenge, resolving a customer.

    The phone advisory lock and mutex are held before the challenge lock. The
    transaction also contains customer creation/verification, so the OTP and
    account state commit together. Session login belongs to the HTTP layer and
    must happen only after this function returns successfully.
    """
    from accounts.models import User

    now = datetime.now(datetime_timezone.utc) if now is None else now
    datetime_to_microseconds(now)
    phone_number = normalize_iranian_mobile(phone_number)

    with transaction.atomic():
        identity = {"phone_number": phone_number}
        lock_throttle_identity(PhoneOTPThrottle.Scope.PHONE, identity)
        phone_throttle = (
            PhoneOTPThrottle.objects.select_for_update()
            .filter(scope=PhoneOTPThrottle.Scope.PHONE, **identity)
            .first()
        )
        if phone_throttle is None or phone_throttle.active_generation is None:
            return OTPVerificationResult()

        challenge = (
            PhoneOTP.objects.select_for_update()
            .filter(
                phone_number=phone_number,
                generation=phone_throttle.active_generation,
            )
            .first()
        )
        if challenge is None or challenge.status != PhoneOTP.Status.SENT:
            return OTPVerificationResult()

        if is_otp_expired(expires_at=challenge.expires_at, now=now):
            challenge.transition_to(PhoneOTP.Status.EXPIRED)
            challenge.save(update_fields=("status",))
            phone_throttle.active_generation = None
            phone_throttle.last_activity_at = now
            phone_throttle.save(update_fields=("active_generation", "last_activity_at", "updated_at"))
            return OTPVerificationResult()

        if not can_attempt_otp(
            status=challenge.status,
            expires_at=challenge.expires_at,
            failed_attempts=challenge.failed_attempts,
            now=now,
        ):
            return OTPVerificationResult()

        try:
            key = settings.MEDISA_OTP_HMAC_KEYS[challenge.key_id]
        except (AttributeError, KeyError) as error:
            raise RuntimeError("OTP verification key is unavailable.") from error

        valid_code = compare_otp_digest(
            candidate=code,
            expected_digest=challenge.code_digest,
            phone_number=challenge.phone_number,
            challenge_id=challenge.pk,
            generation=challenge.generation,
            key=key,
        )
        if not valid_code:
            attempts = challenge.failed_attempts + 1
            if attempts == 5:
                challenge.transition_to(
                    PhoneOTP.Status.FAILED,
                    failure_reason=PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED,
                    failed_attempts=attempts,
                )
                challenge.save(update_fields=("status", "failure_reason", "failed_attempts"))
                phone_throttle.active_generation = None
                phone_throttle.last_activity_at = now
                phone_throttle.save(update_fields=("active_generation", "last_activity_at", "updated_at"))
            else:
                challenge.failed_attempts = attempts
                challenge.save(update_fields=("failed_attempts",))
            return OTPVerificationResult()

        user = User.objects.select_for_update().filter(phone_number=phone_number).first()
        if user is None:
            try:
                # The nested atomic block gives a savepoint so a unique-phone
                # race can be handled without breaking the outer transaction.
                with transaction.atomic():
                    user = User.objects.create_user(
                        phone_number=phone_number,
                        phone_verified_at=now,
                    )
            except IntegrityError:
                user = User.objects.select_for_update().filter(phone_number=phone_number).first()
                if user is None:
                    raise
            except ValidationError as error:
                if not _is_duplicate_phone_validation_error(error):
                    raise
                user = User.objects.select_for_update().filter(phone_number=phone_number).first()
                if user is None:
                    # Preserve the manager's original validation failure if
                    # no competing account actually won the unique-phone race.
                    raise

        eligible = user.is_active and not user.is_staff and not user.is_superuser
        if eligible and user.phone_verified_at is None:
            user.phone_verified_at = now
            user.save(update_fields=("phone_verified_at",))

        challenge.transition_to(PhoneOTP.Status.CONSUMED, consumed_at=now)
        challenge.save(update_fields=("status", "consumed_at"))
        phone_throttle.active_generation = None
        phone_throttle.last_activity_at = now
        phone_throttle.save(update_fields=("active_generation", "last_activity_at", "updated_at"))

        # A valid OTP for a staff or inactive account is consumed but never
        # changes that account or establishes an authenticated session.
        return OTPVerificationResult(user=user if eligible else None)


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
