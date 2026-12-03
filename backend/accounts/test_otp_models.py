"""Database-backed OTP state and PostgreSQL locking tests."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Event
from unittest.mock import patch
from django.db import IntegrityError, connection, transaction
from django.db import close_old_connections
from django.test import SimpleTestCase, TestCase, TransactionTestCase

from accounts.models import PhoneOTP, PhoneOTPThrottle
from accounts.otp_throttling import (
    MAX_HISTORY_EVENTS,
    RETENTION_SECONDS,
    datetime_to_microseconds,
    OTPThrottleHistoryCorrupt,
    OTPThrottleRejected,
    lock_otp_throttles,
    record_allowed_events,
    validate_event_timestamps,
)
from accounts.otp_services import purge_otp_history


PHONE = "+989121234567"
FINGERPRINT = "a" * 64
DIGEST = "b" * 64
NOW = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)


class PhoneOTPTransitionTests(SimpleTestCase):
    def test_allowed_pending_to_sent_transition(self):
        challenge = PhoneOTP(status=PhoneOTP.Status.PENDING)
        sent_at = NOW

        challenge.transition_to(
            PhoneOTP.Status.SENT,
            sent_at=sent_at,
            expires_at=sent_at + timedelta(seconds=120),
        )

        self.assertEqual(challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(challenge.sent_at, sent_at)

    def test_terminal_state_cannot_be_reactivated(self):
        challenge = PhoneOTP(status=PhoneOTP.Status.CONSUMED)
        with self.assertRaises(ValueError):
            challenge.transition_to(PhoneOTP.Status.SENT)

    def test_transition_rejects_unapproved_fields(self):
        challenge = PhoneOTP(status=PhoneOTP.Status.PENDING)
        with self.assertRaises(ValueError):
            challenge.transition_to(PhoneOTP.Status.FAILED, phone_number=PHONE)

    def test_invalid_state_shape_does_not_mutate_the_instance(self):
        challenge = PhoneOTP(status=PhoneOTP.Status.PENDING)
        with self.assertRaises(ValueError):
            challenge.transition_to(
                PhoneOTP.Status.FAILED,
                failure_reason=PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED,
            )
        self.assertEqual(challenge.status, PhoneOTP.Status.PENDING)
        self.assertIsNone(challenge.failure_reason)


class OTPThrottleHistoryValidationTests(SimpleTestCase):
    def test_history_rejects_malformed_unsorted_old_future_and_oversized_values(self):
        now_us = datetime_to_microseconds(NOW)
        self.assertEqual(validate_event_timestamps([now_us], now_us=now_us), [now_us])
        self.assertEqual(validate_event_timestamps([now_us, now_us], now_us=now_us), [now_us, now_us])
        self.assertEqual(
            validate_event_timestamps(
                [now_us - RETENTION_SECONDS * 1_000_000], now_us=now_us
            ),
            [now_us - RETENTION_SECONDS * 1_000_000],
        )
        invalid_histories = (
            None,
            {},
            [True],
            ["123"],
            [-1],
            [now_us + 301_000_000],
            [now_us, now_us - 1],
            [now_us - RETENTION_SECONDS * 1_000_000 - 1],
            [now_us] * (MAX_HISTORY_EVENTS + 1),
        )
        for invalid in invalid_histories:
            with self.subTest(invalid=invalid), self.assertRaises(OTPThrottleHistoryCorrupt):
                validate_event_timestamps(invalid, now_us=now_us)

    def test_retry_after_rounds_up_to_whole_seconds(self):
        rejection = OTPThrottleRejected(PhoneOTPThrottle.Scope.PHONE, 60, 1_000_001)
        self.assertEqual(rejection.retry_after, 2)


class PhoneOTPDatabaseConstraintTests(TestCase):
    def _create_pending(self, *, generation=1, phone=PHONE):
        return PhoneOTP.objects.create(
            phone_number=phone,
            request_ip_fingerprint=FINGERPRINT,
            generation=generation,
            code_digest=DIGEST,
            key_id="v1",
            status=PhoneOTP.Status.PENDING,
            requested_at=NOW,
        )

    def _create_sent(self, *, generation=1, phone=PHONE):
        return PhoneOTP.objects.create(
            phone_number=phone,
            request_ip_fingerprint=FINGERPRINT,
            generation=generation,
            code_digest=DIGEST,
            key_id="v1",
            status=PhoneOTP.Status.SENT,
            requested_at=NOW,
            sent_at=NOW,
            expires_at=NOW + timedelta(seconds=120),
        )

    def test_only_one_sent_challenge_per_phone(self):
        self._create_sent()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self._create_sent(generation=2)

    def test_generation_is_unique_per_phone(self):
        self._create_pending()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self._create_pending(generation=1)
        # A different phone may use the same local generation number.
        self._create_pending(generation=1, phone="+989351234567")

    def test_status_shapes_reject_inconsistent_failure_attempt_and_timestamp_fields(self):
        invalid_rows = [
            {"status": PhoneOTP.Status.PENDING, "failed_attempts": 1},
            {
                "status": PhoneOTP.Status.FAILED,
                "failure_reason": PhoneOTP.FailureReason.DELIVERY_FAILED,
                "sent_at": NOW,
            },
            {
                "status": PhoneOTP.Status.FAILED,
                "failure_reason": PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED,
                "sent_at": NOW,
                "expires_at": NOW + timedelta(seconds=120),
                "failed_attempts": 4,
            },
            {
                "status": PhoneOTP.Status.SENT,
                "sent_at": NOW,
                "expires_at": NOW + timedelta(seconds=120),
                "failed_attempts": 5,
            },
            {
                "status": PhoneOTP.Status.FAILED,
                "failure_reason": PhoneOTP.FailureReason.DELIVERY_TIMEOUT,
                "failed_attempts": 1,
            },
            {
                "status": PhoneOTP.Status.FAILED,
                "failure_reason": PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED,
                "failed_attempts": 5,
            },
            {
                "status": PhoneOTP.Status.INVALIDATED,
                "sent_at": NOW,
                "failed_attempts": 0,
            },
            {
                "status": PhoneOTP.Status.CONSUMED,
                "sent_at": NOW,
                "expires_at": NOW + timedelta(seconds=120),
                "consumed_at": NOW,
                "failed_attempts": 5,
            },
            {
                "status": PhoneOTP.Status.CONSUMED,
                "sent_at": NOW,
                "expires_at": NOW + timedelta(seconds=120),
                "failed_attempts": 0,
            },
            {
                "status": PhoneOTP.Status.EXPIRED,
                "sent_at": NOW,
                "expires_at": NOW + timedelta(seconds=120),
                "failed_attempts": 5,
            },
            {
                "status": PhoneOTP.Status.INVALIDATED,
                "sent_at": NOW,
                "failed_attempts": 1,
            },
            {
                "status": PhoneOTP.Status.INVALIDATED,
                "sent_at": NOW,
                "expires_at": NOW + timedelta(seconds=120),
                "failed_attempts": 5,
            },
        ]
        for index, fields in enumerate(invalid_rows, start=1):
            with self.subTest(fields=fields), self.assertRaises(IntegrityError):
                with transaction.atomic():
                    PhoneOTP.objects.create(
                        phone_number=f"+9891212345{index:02d}",
                        request_ip_fingerprint=FINGERPRINT,
                        generation=1,
                        code_digest=DIGEST,
                        key_id="v1",
                        requested_at=NOW,
                        **fields,
                    )

    def test_delivery_failed_history_and_attempts_exhaustion_shapes_are_valid(self):
        PhoneOTP.objects.create(
            phone_number=PHONE,
            request_ip_fingerprint=FINGERPRINT,
            generation=1,
            code_digest=DIGEST,
            key_id="v1",
            status=PhoneOTP.Status.FAILED,
            failure_reason=PhoneOTP.FailureReason.DELIVERY_FAILED,
            requested_at=NOW,
        )
        PhoneOTP.objects.create(
            phone_number="+989351234567",
            request_ip_fingerprint=FINGERPRINT,
            generation=1,
            code_digest=DIGEST,
            key_id="v1",
            status=PhoneOTP.Status.FAILED,
            failure_reason=PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED,
            requested_at=NOW,
            sent_at=NOW,
            expires_at=NOW + timedelta(seconds=120),
            failed_attempts=5,
        )

    def test_every_valid_phone_otp_state_shape_is_accepted(self):
        valid_shapes = [
            {"status": PhoneOTP.Status.PENDING},
            {"status": PhoneOTP.Status.SENT, "sent_at": NOW, "expires_at": NOW + timedelta(seconds=120)},
            {"status": PhoneOTP.Status.FAILED, "failure_reason": PhoneOTP.FailureReason.DELIVERY_TIMEOUT},
            {"status": PhoneOTP.Status.FAILED, "failure_reason": PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED, "sent_at": NOW, "expires_at": NOW + timedelta(seconds=120), "failed_attempts": 5},
            {"status": PhoneOTP.Status.CONSUMED, "sent_at": NOW, "expires_at": NOW + timedelta(seconds=120), "consumed_at": NOW, "failed_attempts": 2},
            {"status": PhoneOTP.Status.EXPIRED, "sent_at": NOW, "expires_at": NOW + timedelta(seconds=120)},
            {"status": PhoneOTP.Status.INVALIDATED},
            {"status": PhoneOTP.Status.INVALIDATED, "sent_at": NOW, "expires_at": NOW + timedelta(seconds=120), "failed_attempts": 2},
        ]
        for index, fields in enumerate(valid_shapes, start=1):
            with self.subTest(fields=fields):
                PhoneOTP.objects.create(
                    phone_number=f"+9891212345{index:02d}",
                    request_ip_fingerprint=FINGERPRINT,
                    generation=1,
                    code_digest=DIGEST,
                    key_id="v1",
                    requested_at=NOW,
                    **fields,
                )

    def test_corrupt_scope_history_causes_no_partial_event_write(self):
        first = PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.PHONE,
            phone_number=PHONE,
            event_timestamps=[],
            next_generation=0,
            last_activated_generation=0,
            last_activity_at=NOW,
        )
        second = PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
            event_timestamps=[True],
            last_activity_at=NOW,
        )
        now_us = datetime_to_microseconds(NOW)
        with self.assertRaises(OTPThrottleHistoryCorrupt):
            with transaction.atomic():
                record_allowed_events([first, second], now=NOW)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.event_timestamps, [])
        self.assertEqual(second.event_timestamps, [True])

    def test_throttle_rows_are_unique_by_scope_and_identifier(self):
        PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
            event_timestamps=[],
            last_activity_at=NOW,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PhoneOTPThrottle.objects.create(
                    scope=PhoneOTPThrottle.Scope.REQUEST_IP,
                    ip_fingerprint=FINGERPRINT,
                    event_timestamps=[],
                    last_activity_at=NOW,
                )
        # Request and verification quotas have independent rows.
        PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.VERIFY_IP,
            ip_fingerprint=FINGERPRINT,
            event_timestamps=[],
            last_activity_at=NOW,
        )

    def test_declared_indexes_exist(self):
        with connection.cursor() as cursor:
            otp_indexes = connection.introspection.get_constraints(
                cursor, PhoneOTP._meta.db_table
            )
            throttle_indexes = connection.introspection.get_constraints(
                cursor, PhoneOTPThrottle._meta.db_table
            )
        for name in ("otp_phone_req_idx", "otp_ip_req_idx", "otp_state_time_idx"):
            self.assertIn(name, otp_indexes)
        self.assertIn("otp_throttle_idle_idx", throttle_indexes)


class PostgreSQLThrottleConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("OTP mutex tests require PostgreSQL row-level locks.")

    def _run_workers(self, jobs):
        barrier = Barrier(len(jobs))

        def worker(args):
            close_old_connections()
            try:
                args = dict(args)
                barrier.wait(timeout=10)
                record_scopes = args.pop("_record_scopes", ())
                with transaction.atomic():
                    rows = lock_otp_throttles(**args, now=NOW)
                    if record_scopes:
                        record_allowed_events(
                            [row for row in rows if row.scope in record_scopes],
                            now=NOW,
                        )
                    return tuple((row.scope, row.pk) for row in rows)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=len(jobs)) as executor:
            futures = [executor.submit(worker, args) for args in jobs]
            return [future.result(timeout=20) for future in futures]

    def test_simultaneous_creation_for_same_phone_has_one_mutex_row(self):
        results = self._run_workers(
            [
                {
                    "phone_number": PHONE,
                    "request_ip_fingerprint": "1" * 64,
                },
                {
                    "phone_number": PHONE,
                    "request_ip_fingerprint": "2" * 64,
                },
            ]
        )

        phone_ids = [next(pk for scope, pk in result if scope == "phone") for result in results]
        self.assertEqual(phone_ids[0], phone_ids[1])
        self.assertEqual(
            PhoneOTPThrottle.objects.filter(scope=PhoneOTPThrottle.Scope.PHONE).count(),
            1,
        )

    def test_same_ip_different_phones_serializes_without_deadlock(self):
        results = self._run_workers(
            [
                {
                    "phone_number": "+989121234567",
                    "request_ip_fingerprint": FINGERPRINT,
                    "_record_scopes": (PhoneOTPThrottle.Scope.REQUEST_IP,),
                },
                {
                    "phone_number": "+989351234567",
                    "request_ip_fingerprint": FINGERPRINT,
                    "_record_scopes": (PhoneOTPThrottle.Scope.REQUEST_IP,),
                },
            ]
        )
        self.assertEqual(len(results), 2)
        ip_row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
        )
        self.assertEqual(len(ip_row.event_timestamps), 2)

    def test_request_and_verify_ip_scopes_have_separate_counters(self):
        request_rows = self._run_workers(
            [{"request_ip_fingerprint": FINGERPRINT}]
        )
        verify_rows = self._run_workers(
            [{"verify_ip_fingerprint": FINGERPRINT}]
        )
        self.assertEqual(len(request_rows), 1)
        self.assertEqual(len(verify_rows), 1)
        self.assertEqual(
            set(
                PhoneOTPThrottle.objects.filter(
                    ip_fingerprint=FINGERPRINT
                ).values_list("scope", flat=True)
            ),
            {PhoneOTPThrottle.Scope.REQUEST_IP, PhoneOTPThrottle.Scope.VERIFY_IP},
        )

    def test_exhausted_verify_scope_does_not_block_request_scope(self):
        start = NOW - timedelta(minutes=58)
        for index in range(30):
            self._record_one(
                now=start + timedelta(minutes=2 * index), verify_ip=FINGERPRINT
            )
        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW, verify_ip=FINGERPRINT)
        self._record_one(now=NOW, request_ip=FINGERPRINT)
        self.assertEqual(
            len(PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.REQUEST_IP).event_timestamps),
            1,
        )

    def test_cleanup_racing_with_acquisition_preserves_the_new_quota_event(self):
        stale = NOW - timedelta(days=8)
        PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
            event_timestamps=[],
            last_activity_at=stale,
        )
        throttle_id = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
        ).pk
        acquired = Event()
        cleanup_waiting = Event()
        release_acquisition = Event()

        def acquire():
            close_old_connections()
            try:
                with transaction.atomic():
                    rows = lock_otp_throttles(
                        request_ip_fingerprint=FINGERPRINT, now=NOW
                    )
                    record_allowed_events(rows, now=NOW)
                    acquired.set()
                    if not release_acquisition.wait(timeout=10):
                        raise TimeoutError("Cleanup did not contend for the throttle lock.")
            finally:
                close_old_connections()

        def cleanup():
            close_old_connections()
            try:
                if not acquired.wait(timeout=10):
                    raise TimeoutError("Acquisition did not obtain the throttle lock.")
                from accounts import otp_services

                original_lock = otp_services.lock_throttle_identity

                def observe_cleanup_lock(scope, identity):
                    cleanup_waiting.set()
                    return original_lock(scope, identity)

                with patch.object(otp_services, "lock_throttle_identity", observe_cleanup_lock):
                    return purge_otp_history(now=NOW)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            acquire_future = executor.submit(acquire)
            cleanup_future = executor.submit(cleanup)
            try:
                self.assertTrue(cleanup_waiting.wait(timeout=10))
            finally:
                release_acquisition.set()
            acquire_future.result(timeout=20)
            cleanup_future.result(timeout=20)

        row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
        )
        self.assertEqual(row.pk, throttle_id)
        self.assertEqual(row.event_timestamps, [datetime_to_microseconds(NOW)])
        self.assertEqual(
            PhoneOTPThrottle.objects.filter(
                scope=PhoneOTPThrottle.Scope.REQUEST_IP,
                ip_fingerprint=FINGERPRINT,
            ).count(),
            1,
        )

    def test_phone_cooldown_rejects_a_second_event_in_the_window(self):
        with transaction.atomic():
            rows = lock_otp_throttles(phone_number=PHONE, now=NOW)
            record_allowed_events(rows, now=NOW)

        with self.assertRaises(OTPThrottleRejected):
            with transaction.atomic():
                rows = lock_otp_throttles(
                    phone_number=PHONE,
                    now=NOW + timedelta(seconds=59),
                )
                record_allowed_events(rows, now=NOW + timedelta(seconds=59))

    def test_phone_cooldown_allows_event_at_exact_sixty_second_boundary(self):
        self._record_one(now=NOW, phone=PHONE)
        self._record_one(now=NOW + timedelta(seconds=60), phone=PHONE)

    def test_phone_hourly_limit_blocks_the_sixth_event(self):
        for index in range(5):
            self._record_one(now=NOW + timedelta(minutes=2 * index), phone=PHONE)
        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW + timedelta(minutes=10), phone=PHONE)
        row = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.PHONE)
        self.assertEqual(len(row.event_timestamps), 5)

    def test_hourly_boundary_excludes_an_event_exactly_sixty_minutes_old(self):
        now_us = datetime_to_microseconds(NOW)
        history = [now_us - 3_600_000_000]
        history.extend(now_us - offset * 60_000_000 for offset in range(19, 0, -1))
        row = PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
            event_timestamps=history,
            last_activity_at=NOW,
        )
        with transaction.atomic():
            record_allowed_events([row], now=NOW)
        row.refresh_from_db()
        self.assertEqual(len(row.event_timestamps), 21)

    def test_daily_boundary_excludes_an_event_exactly_twenty_four_hours_old(self):
        now_us = datetime_to_microseconds(NOW)
        cutoff = now_us - 86_400_000_000
        history = [cutoff]
        history.extend(cutoff + 1_000_000 + index * 1_700_000_000 for index in range(49))
        row = PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint=FINGERPRINT,
            event_timestamps=history,
            last_activity_at=NOW,
        )
        with transaction.atomic():
            record_allowed_events([row], now=NOW)
        row.refresh_from_db()
        self.assertEqual(len(row.event_timestamps), 51)

    def _record_one(self, *, now, phone=None, request_ip=None, verify_ip=None):
        with transaction.atomic():
            rows = lock_otp_throttles(
                phone_number=phone,
                request_ip_fingerprint=request_ip,
                verify_ip_fingerprint=verify_ip,
                now=now,
            )
            record_allowed_events(rows, now=now)

    def test_request_ip_hourly_limit_blocks_the_21st_event(self):
        start = NOW - timedelta(minutes=38)
        for index in range(20):
            self._record_one(
                now=start + timedelta(minutes=2 * index),
                request_ip=FINGERPRINT,
            )

        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW, request_ip=FINGERPRINT)

    def test_request_ip_daily_limit_blocks_the_51st_event(self):
        start = NOW - timedelta(hours=23)
        for index in range(50):
            self._record_one(
                now=start + timedelta(seconds=1_620 * index),
                request_ip=FINGERPRINT,
            )

        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW, request_ip=FINGERPRINT)

    def test_phone_and_ip_quotas_are_both_required_and_independent(self):
        for index in range(5):
            self._record_one(now=NOW + timedelta(seconds=60 * index), phone=PHONE)
        with self.assertRaises(OTPThrottleRejected):
            with transaction.atomic():
                rows = lock_otp_throttles(
                    phone_number=PHONE,
                    request_ip_fingerprint=FINGERPRINT,
                    now=NOW + timedelta(seconds=300),
                )
                record_allowed_events(rows, now=NOW + timedelta(seconds=300))

        # A different phone still shares and consumes the same IP quota.
        self._record_one(now=NOW, phone="+989351234567", request_ip=FINGERPRINT)

    def test_phone_quota_rejection_does_not_append_request_ip_event(self):
        for index in range(5):
            self._record_one(now=NOW + timedelta(minutes=2 * index), phone=PHONE)
        with self.assertRaises(OTPThrottleRejected):
            with transaction.atomic():
                rows = lock_otp_throttles(
                    phone_number=PHONE,
                    request_ip_fingerprint=FINGERPRINT,
                    now=NOW + timedelta(minutes=10),
                )
                record_allowed_events(rows, now=NOW + timedelta(minutes=10))
        self.assertFalse(
            PhoneOTPThrottle.objects.filter(
                scope=PhoneOTPThrottle.Scope.REQUEST_IP,
                ip_fingerprint=FINGERPRINT,
            ).exists()
        )

    def test_request_ip_quota_rejection_does_not_append_phone_event(self):
        for index in range(20):
            self._record_one(
                now=NOW - timedelta(minutes=40) + timedelta(minutes=2 * index),
                request_ip=FINGERPRINT,
            )
        self._record_one(now=NOW - timedelta(seconds=60), phone=PHONE)
        phone_row = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.PHONE)
        before = list(phone_row.event_timestamps)
        with self.assertRaises(OTPThrottleRejected):
            with transaction.atomic():
                rows = lock_otp_throttles(
                    phone_number=PHONE,
                    request_ip_fingerprint=FINGERPRINT,
                    now=NOW,
                )
                record_allowed_events(rows, now=NOW)
        phone_row.refresh_from_db()
        self.assertEqual(phone_row.event_timestamps, before)

    def test_verify_ip_limits_are_separate_and_enforce_30_hourly_100_daily(self):
        start = NOW - timedelta(minutes=29)
        for index in range(30):
            self._record_one(now=start + timedelta(minutes=index), verify_ip=FINGERPRINT)
        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW, verify_ip=FINGERPRINT)

        daily_start = NOW - timedelta(hours=22)
        other_ip = "c" * 64
        for index in range(100):
            self._record_one(
                now=daily_start + timedelta(seconds=800 * index),
                verify_ip=other_ip,
            )
        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW, verify_ip=other_ip)

    def test_phone_daily_limit_blocks_the_11th_event_despite_hourly_spacing(self):
        start = NOW - timedelta(hours=23)
        for index in range(10):
            self._record_one(
                now=start + timedelta(hours=2.5 * index),
                phone=PHONE,
            )

        with self.assertRaises(OTPThrottleRejected):
            self._record_one(now=NOW, phone=PHONE)
