"""PostgreSQL locking and fail-closed rolling-window OTP accounting."""

from datetime import datetime, timezone as datetime_timezone
import hashlib

from django.db import connection

from accounts.models import PhoneOTPThrottle


RETENTION_SECONDS = 7 * 24 * 60 * 60
MAX_FUTURE_SKEW_SECONDS = 300
MICROSECONDS_PER_SECOND = 1_000_000
# Seven days plus the approved five-minute future skew spans at most eight
# rolling 24-hour buckets at 100 events each.
MAX_HISTORY_EVENTS = 800
EPOCH = datetime(1970, 1, 1, tzinfo=datetime_timezone.utc)
THROTTLE_LIMITS = {
    PhoneOTPThrottle.Scope.PHONE: (5, 10, 60),
    PhoneOTPThrottle.Scope.REQUEST_IP: (20, 50, None),
    PhoneOTPThrottle.Scope.VERIFY_IP: (30, 100, None),
}


class OTPThrottleHistoryCorrupt(ValueError):
    """Stored quota history is malformed; admission must fail closed."""


class OTPThrottleRejected(Exception):
    """An OTP request or verification IP exceeded its configured limit."""

    def __init__(self, scope, window_seconds, retry_after):
        self.scope = scope
        self.window_seconds = window_seconds
        self.retry_after = max(1, (retry_after + MICROSECONDS_PER_SECOND - 1) // MICROSECONDS_PER_SECOND)
        super().__init__(f"OTP {scope} limit exceeded.")


def datetime_to_microseconds(now):
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("Throttle timestamps must be timezone-aware datetimes.")
    delta = now.astimezone(datetime_timezone.utc) - EPOCH
    return ((delta.days * 86_400 + delta.seconds) * MICROSECONDS_PER_SECOND) + delta.microseconds


def lock_throttle_identity(scope, identity):
    """Acquire a transaction-scoped PostgreSQL lock for one logical quota key.

    All callers, including cleanup, use this lock before creating, locking, or
    deleting the corresponding row. Hash collisions only serialize unrelated
    identities; they cannot merge their quota rows.
    """
    if connection.vendor != "postgresql" or not connection.in_atomic_block:
        raise RuntimeError("OTP advisory locks require a PostgreSQL transaction.")
    if scope == PhoneOTPThrottle.Scope.PHONE:
        identity_value = identity.get("phone_number")
    else:
        identity_value = identity.get("ip_fingerprint")
    if not identity_value:
        raise ValueError("A throttle lock requires its canonical identity.")
    lock_name = f"medisa-otp-throttle:v1:{scope}:{identity_value}".encode("utf-8")
    lock_id = int.from_bytes(hashlib.sha256(lock_name).digest()[:8], "big", signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_id])


def lock_otp_throttles(
    *, phone_number=None, request_ip_fingerprint=None, verify_ip_fingerprint=None, now=None
):
    """Lock identities and rows in canonical phone -> request-IP -> verify-IP order."""
    if connection.vendor != "postgresql":
        raise RuntimeError("OTP row locking requires PostgreSQL.")
    if not connection.in_atomic_block:
        raise RuntimeError("OTP throttle rows must be locked inside a transaction.")
    now = datetime.now(datetime_timezone.utc) if now is None else now
    datetime_to_microseconds(now)

    requested = []
    if phone_number is not None:
        requested.append((0, PhoneOTPThrottle.Scope.PHONE, {"phone_number": phone_number}))
    if request_ip_fingerprint is not None:
        requested.append((1, PhoneOTPThrottle.Scope.REQUEST_IP, {"ip_fingerprint": request_ip_fingerprint}))
    if verify_ip_fingerprint is not None:
        requested.append((2, PhoneOTPThrottle.Scope.VERIFY_IP, {"ip_fingerprint": verify_ip_fingerprint}))
    if not requested:
        raise ValueError("At least one OTP throttle key is required.")

    locked = []
    for _, scope, identity in sorted(requested, key=lambda item: item[0]):
        lock_throttle_identity(scope, identity)
        defaults = {"scope": scope, "event_timestamps": [], "last_activity_at": now}
        if scope == PhoneOTPThrottle.Scope.PHONE:
            defaults.update(next_generation=0, last_activated_generation=0)
        PhoneOTPThrottle.objects.bulk_create(
            [PhoneOTPThrottle(**defaults, **identity)], ignore_conflicts=True
        )
        row = PhoneOTPThrottle.objects.select_for_update().get(scope=scope, **identity)
        locked.append(row)
    return locked


def validate_event_timestamps(events, *, now_us, allow_older=False):
    """Validate the full bounded JSON ledger; never normalize corrupt history."""
    if not isinstance(events, list):
        raise OTPThrottleHistoryCorrupt("OTP throttle history must be a list.")
    if len(events) > MAX_HISTORY_EVENTS:
        raise OTPThrottleHistoryCorrupt("OTP throttle history exceeds its configured maximum.")
    newest_allowed = now_us + MAX_FUTURE_SKEW_SECONDS * MICROSECONDS_PER_SECOND
    oldest_allowed = now_us - RETENTION_SECONDS * MICROSECONDS_PER_SECOND
    previous = None
    for event in events:
        if type(event) is not int or event < 0:
            raise OTPThrottleHistoryCorrupt("OTP throttle timestamps must be nonnegative integers.")
        if event > newest_allowed:
            raise OTPThrottleHistoryCorrupt("OTP throttle timestamp is implausibly far in the future.")
        if not allow_older and event < oldest_allowed:
            raise OTPThrottleHistoryCorrupt("OTP throttle timestamp is older than retained history.")
        if previous is not None and event < previous:
            raise OTPThrottleHistoryCorrupt("OTP throttle timestamps must be sorted.")
        previous = event
    return events


def record_allowed_events(rows, *, now=None):
    """Enforce every scope before saving any row; blocked events are not recorded."""
    if not connection.in_atomic_block:
        raise RuntimeError("OTP quota accounting requires a transaction.")
    now = datetime.now(datetime_timezone.utc) if now is None else now
    now_us = datetime_to_microseconds(now)
    proposed = []

    # Validate all ledgers before any quota decision or write.
    validated = [
        (row, validate_event_timestamps(row.event_timestamps, now_us=now_us))
        for row in rows
    ]
    for row, events in validated:
        hourly_limit, daily_limit, cooldown = THROTTLE_LIMITS[row.scope]
        hour_cutoff = now_us - 60 * 60 * MICROSECONDS_PER_SECOND
        day_cutoff = now_us - 24 * 60 * 60 * MICROSECONDS_PER_SECOND
        hourly = [event for event in events if event > hour_cutoff]
        daily = [event for event in events if event > day_cutoff]
        if cooldown is not None and events:
            elapsed = now_us - max(events)
            remaining_us = cooldown * MICROSECONDS_PER_SECOND - elapsed
            if remaining_us > 0:
                raise OTPThrottleRejected(
                    row.scope, cooldown,
                    remaining_us,
                )
        if len(hourly) >= hourly_limit:
            wait = min(hourly) + 60 * 60 * MICROSECONDS_PER_SECOND - now_us
            raise OTPThrottleRejected(row.scope, 60 * 60, wait)
        if len(daily) >= daily_limit:
            wait = min(daily) + 24 * 60 * 60 * MICROSECONDS_PER_SECOND - now_us
            raise OTPThrottleRejected(row.scope, 24 * 60 * 60, wait)
        proposed.append((row, sorted(events + [now_us])))

    for row, events in proposed:
        row.event_timestamps = events
        row.last_activity_at = now
        row.save(update_fields=("event_timestamps", "last_activity_at", "updated_at"))
