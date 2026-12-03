"""Database integration tests for OTP reservation and delivery transitions."""

from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from django.db import transaction
from django.db import close_old_connections
from django.test import TransactionTestCase

from django.test import TestCase

from accounts.models import PhoneOTP, PhoneOTPThrottle
from accounts.otp_services import (
    record_delivery_failure,
    record_delivery_success,
    record_verification_ip_attempt,
    purge_otp_history,
    reserve_otp_challenge,
    verify_otp_challenge,
)
from accounts.otp_throttling import OTPThrottleRejected


PHONE = "09121234567"
IP = "192.0.2.10"
NOW = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)


class OTPReservationAndDeliveryTests(TestCase):
    def test_reservation_stores_only_digest_and_allocates_generation(self):
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW,
        )
    def test_delivery_success_rejects_timestamp_before_request(self):
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW,
        )

        with self.assertRaisesRegex(ValueError, "cannot precede"):
            record_delivery_success(
                challenge_id=reservation.challenge.pk,
                sent_at=NOW - timedelta(seconds=1),
            )

        reservation.challenge.refresh_from_db()
        self.assertEqual(
            reservation.challenge.status,
            PhoneOTP.Status.PENDING,
        )

    def test_delivery_failure_rejects_timestamp_before_request(self):
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW,
        )

        with self.assertRaisesRegex(ValueError, "cannot precede"):
            record_delivery_failure(
                challenge_id=reservation.challenge.pk,
                failed_at=NOW - timedelta(seconds=1),
            )

        reservation.challenge.refresh_from_db()
        self.assertEqual(
            reservation.challenge.status,
            PhoneOTP.Status.PENDING,
        )
        challenge = PhoneOTP.objects.get(pk=reservation.challenge.pk)
        self.assertEqual(challenge.phone_number, "+989121234567")
        self.assertEqual(challenge.status, PhoneOTP.Status.PENDING)
        self.assertEqual(challenge.generation, 1)
        self.assertEqual(len(challenge.code_digest), 64)
        self.assertNotEqual(challenge.code_digest, reservation.code)
        self.assertNotIn(IP, challenge.request_ip_fingerprint)

    def test_failed_delivery_counts_and_does_not_invalidate_previous_code(self):
        first = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW,
        )
        record_delivery_success(challenge_id=first.challenge.pk, sent_at=NOW)
        first.challenge.refresh_from_db()
        original_expiry = first.challenge.expires_at

        second = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW + timedelta(seconds=60),
        )
        record_delivery_failure(
            challenge_id=second.challenge.pk,
            failed_at=NOW + timedelta(seconds=61),
        )

        first.challenge.refresh_from_db()
        second.challenge.refresh_from_db()
        phone_throttle = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.PHONE,
            phone_number="+989121234567",
        )
        self.assertEqual(first.challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(second.challenge.status, PhoneOTP.Status.FAILED)
        self.assertEqual(first.challenge.expires_at, original_expiry)
        self.assertEqual(len(phone_throttle.event_timestamps), 2)
        self.assertEqual(phone_throttle.active_generation, 1)
        request_ip_row = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.REQUEST_IP)
        self.assertEqual(len(request_ip_row.event_timestamps), 2)

    def test_late_older_delivery_cannot_replace_newer_active_generation(self):
        first = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW,
        )
        second = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW + timedelta(seconds=60),
        )

        record_delivery_success(
            challenge_id=second.challenge.pk,
            sent_at=NOW + timedelta(seconds=61),
        )
        record_delivery_success(
            challenge_id=first.challenge.pk,
            sent_at=NOW + timedelta(seconds=62),
        )

        first.challenge.refresh_from_db()
        second.challenge.refresh_from_db()
        phone_throttle = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.PHONE)
        self.assertEqual(first.challenge.status, PhoneOTP.Status.INVALIDATED)
        self.assertEqual(second.challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(phone_throttle.active_generation, 2)
        self.assertEqual(phone_throttle.last_activated_generation, 2)
        self.assertEqual(
            PhoneOTP.objects.filter(
                phone_number="+989121234567",
                status=PhoneOTP.Status.SENT,
            ).count(),
            1,
        )

    def test_phone_cooldown_and_request_verify_ip_quotas_are_separate(self):
        reserve_otp_challenge(phone_number=PHONE, request_ip=IP, now=NOW)
        request_ip_row = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.REQUEST_IP)
        original_request_events = list(request_ip_row.event_timestamps)

        with self.assertRaises(OTPThrottleRejected):
            reserve_otp_challenge(
                phone_number=PHONE,
                request_ip=IP,
                now=NOW + timedelta(seconds=59),
            )

        request_ip_row.refresh_from_db()
        self.assertEqual(request_ip_row.event_timestamps, original_request_events)

        with transaction.atomic():
            record_verification_ip_attempt(
                phone_number=PHONE,
                request_ip=IP,
                now=NOW + timedelta(seconds=1),
            )
        request_ip_row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP
        )
        verify_ip_row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.VERIFY_IP
        )
        self.assertEqual(len(request_ip_row.event_timestamps), 1)
        self.assertEqual(len(verify_ip_row.event_timestamps), 1)

    def test_purge_removes_history_and_idle_mutex_rows_after_seven_days(self):
        old = NOW - timedelta(days=8)
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=old,
        )
        record_delivery_failure(
            challenge_id=reservation.challenge.pk,
            failed_at=old + timedelta(seconds=1),
        )

        deleted = purge_otp_history(now=NOW)

        self.assertEqual(deleted["phone_otp_rows"], 1)
        self.assertEqual(deleted["throttle_rows"], 2)
        self.assertFalse(PhoneOTP.objects.filter(pk=reservation.challenge.pk).exists())
        self.assertEqual(PhoneOTPThrottle.objects.count(), 0)

    def test_phone_quota_rejection_does_not_append_request_ip_event(self):
        for index in range(10):
            reserve_otp_challenge(
                phone_number=PHONE,
                request_ip=IP,
                now=NOW + timedelta(minutes=61 * index),
            )
        ip_row = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.REQUEST_IP)
        before = list(ip_row.event_timestamps)
        with self.assertRaises(OTPThrottleRejected):
            reserve_otp_challenge(
                phone_number=PHONE,
                request_ip=IP,
                now=NOW + timedelta(minutes=610),
            )
        ip_row.refresh_from_db()
        self.assertEqual(ip_row.event_timestamps, before)
        self.assertEqual(
            PhoneOTP.objects.filter(phone_number="+989121234567").count(),
            10,
        )
        phone_row = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.PHONE)
        self.assertEqual(phone_row.next_generation, 10)

    def test_missing_challenge_delivery_callbacks_return_none(self):
        reservation = reserve_otp_challenge(phone_number=PHONE, request_ip=IP, now=NOW)
        reservation.challenge.delete()
        self.assertIsNone(record_delivery_success(challenge_id=reservation.challenge.pk, sent_at=NOW))
        self.assertIsNone(record_delivery_failure(challenge_id=reservation.challenge.pk, failed_at=NOW))

    def test_cleanup_transitions_and_purges_stale_pending_and_sent_challenges(self):
        old = NOW - timedelta(days=8)
        pending = reserve_otp_challenge(phone_number=PHONE, request_ip=IP, now=old)
        sent = reserve_otp_challenge(
            phone_number="09351234567",
            request_ip=IP,
            now=old + timedelta(seconds=1),
        )
        record_delivery_success(challenge_id=sent.challenge.pk, sent_at=old + timedelta(seconds=1))

        observed = {}
        original_delete = PhoneOTP.delete

        def observe_before_delete(challenge, *args, **kwargs):
            if challenge.pk in {pending.challenge.pk, sent.challenge.pk}:
                throttle = PhoneOTPThrottle.objects.filter(
                    scope=PhoneOTPThrottle.Scope.PHONE,
                    phone_number=challenge.phone_number,
                ).first()
                observed[challenge.pk] = (
                    challenge.status,
                    challenge.failure_reason,
                    throttle.active_generation if throttle else None,
                )
            return original_delete(challenge, *args, **kwargs)

        with patch.object(PhoneOTP, "delete", observe_before_delete):
            deleted = purge_otp_history(now=NOW)

        self.assertEqual(deleted["phone_otp_rows"], 2)
        self.assertEqual(
            observed[pending.challenge.pk],
            (PhoneOTP.Status.FAILED, PhoneOTP.FailureReason.DELIVERY_TIMEOUT, None),
        )
        self.assertEqual(
            observed[sent.challenge.pk],
            (PhoneOTP.Status.EXPIRED, None, None),
        )
        self.assertFalse(PhoneOTP.objects.filter(pk=pending.challenge.pk).exists())
        self.assertFalse(PhoneOTP.objects.filter(pk=sent.challenge.pk).exists())

    def test_cleanup_preserves_fresh_pending_and_sent_challenges_and_mutexes(self):
        pending = reserve_otp_challenge(phone_number=PHONE, request_ip=IP, now=NOW)
        sent = reserve_otp_challenge(
            phone_number="09351234567",
            request_ip=IP,
            now=NOW + timedelta(seconds=1),
        )
        record_delivery_success(challenge_id=sent.challenge.pk, sent_at=NOW + timedelta(seconds=1))

        purge_otp_history(now=NOW + timedelta(seconds=2))

        pending.challenge.refresh_from_db()
        sent.challenge.refresh_from_db()
        self.assertEqual(pending.challenge.status, PhoneOTP.Status.PENDING)
        self.assertEqual(sent.challenge.status, PhoneOTP.Status.SENT)
        for challenge in (pending.challenge, sent.challenge):
            self.assertTrue(
                PhoneOTPThrottle.objects.filter(
                    scope=PhoneOTPThrottle.Scope.PHONE,
                    phone_number=challenge.phone_number,
                ).exists()
            )

    def test_delayed_delivery_callback_cannot_activate_challenge_after_cleanup(self):
        stale = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW - timedelta(days=8),
        )
        purge_otp_history(now=NOW)

        self.assertFalse(PhoneOTP.objects.filter(pk=stale.challenge.pk).exists())
        self.assertIsNone(
            record_delivery_success(challenge_id=stale.challenge.pk, sent_at=NOW)
        )
        self.assertFalse(PhoneOTP.objects.filter(pk=stale.challenge.pk).exists())

    def test_cleanup_preserves_corrupt_throttle_history(self):
        corrupt = PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP,
            ip_fingerprint="d" * 64,
            event_timestamps=[True],
            last_activity_at=NOW - timedelta(days=8),
        )
        purge_otp_history(now=NOW)
        corrupt.refresh_from_db()
        self.assertEqual(corrupt.event_timestamps, [True])

    def test_reservation_quota_writes_roll_back_when_challenge_creation_fails(self):
        with patch("accounts.otp_services.PhoneOTP.objects.create", side_effect=RuntimeError("simulated failure")):
            with self.assertRaisesRegex(RuntimeError, "simulated failure"):
                reserve_otp_challenge(phone_number=PHONE, request_ip=IP, now=NOW)
        self.assertEqual(PhoneOTPThrottle.objects.count(), 0)

    def test_delivery_activation_rolls_back_invalidation_if_new_save_fails(self):
        first = reserve_otp_challenge(phone_number=PHONE, request_ip=IP, now=NOW)
        record_delivery_success(challenge_id=first.challenge.pk, sent_at=NOW)
        second = reserve_otp_challenge(
            phone_number=PHONE, request_ip=IP, now=NOW + timedelta(seconds=60)
        )
        original_save = PhoneOTP.save

        def fail_new_activation(instance, *args, **kwargs):
            if instance.pk == second.challenge.pk and instance.status == PhoneOTP.Status.SENT:
                raise RuntimeError("simulated activation failure")
            return original_save(instance, *args, **kwargs)

        with patch.object(PhoneOTP, "save", fail_new_activation):
            with self.assertRaisesRegex(RuntimeError, "simulated activation failure"):
                record_delivery_success(
                    challenge_id=second.challenge.pk,
                    sent_at=NOW + timedelta(seconds=61),
                )
        first.challenge.refresh_from_db()
        second.challenge.refresh_from_db()
        phone_throttle = PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.PHONE)
        self.assertEqual(first.challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(second.challenge.status, PhoneOTP.Status.PENDING)
        self.assertEqual(phone_throttle.active_generation, first.challenge.generation)


class VerificationQuotaTransactionContractTests(TransactionTestCase):
    def test_verification_quota_records_invalid_phone_without_outer_transaction(self):
        record_verification_ip_attempt(
            phone_number="not-a-phone",
            request_ip=IP,
            now=NOW,
        )
        verify_ip_row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.VERIFY_IP
        )
        self.assertEqual(len(verify_ip_row.event_timestamps), 1)
        self.assertFalse(
            PhoneOTPThrottle.objects.filter(scope=PhoneOTPThrottle.Scope.PHONE).exists()
        )


class OTPVerificationExpiryTests(TestCase):
    def test_challenge_is_expired_at_exact_expiry_instant(self):
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW,
        )
        record_delivery_success(
            challenge_id=reservation.challenge.pk,
            sent_at=NOW,
        )
        reservation.challenge.refresh_from_db()

        result = verify_otp_challenge(
            phone_number=PHONE,
            code=reservation.code,
            now=reservation.challenge.expires_at,
        )

        self.assertFalse(result.accepted)
        reservation.challenge.refresh_from_db()
        self.assertEqual(reservation.challenge.status, PhoneOTP.Status.EXPIRED)
        self.assertIsNone(reservation.challenge.consumed_at)
        phone_throttle = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.PHONE,
            phone_number=reservation.challenge.phone_number,
        )
        self.assertIsNone(phone_throttle.active_generation)


class OTPCleanupDeliveryConcurrencyTests(TransactionTestCase):
    def test_cleanup_racing_with_delayed_delivery_never_leaves_stale_active_code(self):
        stale = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=NOW - timedelta(days=8),
        )
        start = Barrier(2)

        def callback():
            close_old_connections()
            try:
                start.wait(timeout=10)
                return record_delivery_success(
                    challenge_id=stale.challenge.pk,
                    sent_at=NOW,
                )
            finally:
                close_old_connections()

        def cleanup():
            close_old_connections()
            try:
                start.wait(timeout=10)
                return purge_otp_history(now=NOW)
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            callback_future = executor.submit(callback)
            cleanup_future = executor.submit(cleanup)
            callback_future.result(timeout=20)
            cleanup_future.result(timeout=20)

        self.assertFalse(PhoneOTP.objects.filter(pk=stale.challenge.pk).exists())
        throttle = PhoneOTPThrottle.objects.filter(
            scope=PhoneOTPThrottle.Scope.PHONE,
            phone_number="+989121234567",
        ).first()
        if throttle is not None:
            self.assertIsNone(throttle.active_generation)
