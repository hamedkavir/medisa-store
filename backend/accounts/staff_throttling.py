"""PostgreSQL-backed quotas for failed staff password attempts.

Deliberately separate from the OTP throttles: its own table, lock namespace
and limits. Only failed credential attempts are recorded, so a successful
sign-in never consumes quota. Both counters are locked before they are read,
so concurrent attempts cannot pass a limit together.
"""

import hashlib
from math import ceil

from django.contrib.auth import authenticate
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import StaffLoginThrottle
from accounts.phone_numbers import normalize_iranian_mobile


PHONE = StaffLoginThrottle.Scope.PHONE
IP = StaffLoginThrottle.Scope.IP
# (failed attempts allowed, window in seconds) for each scope.
LIMITS = {PHONE: (5, 15 * 60), IP: (20, 60 * 60)}
RETENTION_SECONDS = 60 * 60
MAX_FUTURE_SKEW_SECONDS = 300
MAX_HISTORY_EVENTS = 100


class StaffLoginRejected(Exception):
    """A phone or client-IP staff sign-in quota is exhausted."""

    def __init__(self, retry_after):
        self.retry_after = max(1, ceil(retry_after))
        super().__init__("Staff login quota exceeded.")


class StaffThrottleHistoryCorrupt(ValueError):
    """Stored staff sign-in history is malformed; admission must fail closed."""


def _lock_identity(scope, key):
    if connection.vendor != "postgresql" or not connection.in_atomic_block:
        raise RuntimeError("Staff login throttling requires a PostgreSQL transaction.")
    lock_name = f"medisa-staff-login-throttle:v1:{scope}:{key}".encode("utf-8")
    lock_id = int.from_bytes(hashlib.sha256(lock_name).digest()[:8], "big", signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_id])


def _lock_rows(*, phone_number, ip_fingerprint, now):
    """Lock the phone counter, then the IP counter, in that fixed order."""
    rows = []
    for scope, key in ((PHONE, phone_number), (IP, ip_fingerprint)):
        _lock_identity(scope, key)
        StaffLoginThrottle.objects.bulk_create(
            [StaffLoginThrottle(scope=scope, key=key, event_timestamps=[], last_activity_at=now)],
            ignore_conflicts=True,
        )
        rows.append(StaffLoginThrottle.objects.select_for_update().get(scope=scope, key=key))
    return rows


def _history(row, now_s):
    events = row.event_timestamps
    if not isinstance(events, list) or len(events) > MAX_HISTORY_EVENTS:
        raise StaffThrottleHistoryCorrupt("Staff login history is malformed.")
    newest_allowed = now_s + MAX_FUTURE_SKEW_SECONDS
    previous = None
    for event in events:
        if type(event) is not int or event < 0 or event > newest_allowed:
            raise StaffThrottleHistoryCorrupt("Staff login timestamp is invalid.")
        if previous is not None and event < previous:
            raise StaffThrottleHistoryCorrupt("Staff login timestamps must be sorted.")
        previous = event
    return events


def _ensure_capacity(row, now_s):
    limit, window = LIMITS[row.scope]
    recent = sorted(event for event in _history(row, now_s) if event > now_s - window)
    if len(recent) >= limit:
        # The next attempt opens once enough old failures leave the window.
        reopens_at = recent[len(recent) - limit] + window
        raise StaffLoginRejected(reopens_at - now_s)


def _record_failure(rows, now, now_s):
    for row in rows:
        kept = [event for event in _history(row, now_s) if event > now_s - RETENTION_SECONDS]
        row.event_timestamps = sorted(kept + [now_s])
        row.last_activity_at = now
        row.save(update_fields=("event_timestamps", "last_activity_at"))


def attempt_staff_login(*, request, phone_number, password, ip_fingerprint, now=None):
    """Return the active staff user, or None for a failed credential attempt.

    Raises StaffLoginRejected before any password check when either quota is
    exhausted. Quota is written only for failures, in the same transaction.
    The phone number is normalized here as well, so every spelling shares one
    quota instead of creating a parallel identity.
    """
    phone_number = normalize_iranian_mobile(phone_number)
    now = timezone.now() if now is None else now
    now_s = int(now.timestamp())
    with transaction.atomic():
        phone_row, ip_row = _lock_rows(
            phone_number=phone_number, ip_fingerprint=ip_fingerprint, now=now
        )
        _ensure_capacity(phone_row, now_s)
        _ensure_capacity(ip_row, now_s)
        user = authenticate(request=request, phone_number=phone_number, password=password)
        if user is not None and user.is_active and user.is_staff:
            return user
        _record_failure((phone_row, ip_row), now, now_s)
        return None
