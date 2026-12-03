"""Security and lifecycle tests for the OTP verification endpoint."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import Mock, patch

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import PhoneOTP, PhoneOTPThrottle, User
from accounts.otp_security import create_ip_fingerprint
from accounts.otp_services import (
    record_delivery_failure,
    record_delivery_success,
    reserve_otp_challenge,
    verify_otp_challenge,
)
from accounts.views import OTPVerifyInputSerializer


PHONE = "09121234567"
IP = "192.0.2.44"


class OTPVerifyEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        csrf = self.client.get(reverse("api-v1:auth-csrf"))
        self.assertEqual(csrf.status_code, status.HTTP_200_OK)
        self.csrf_token = csrf.json()["csrfToken"]

    def _post(self, payload, *, token=None, forwarded=None):
        headers = {}
        if token is not None:
            headers["HTTP_X_CSRFTOKEN"] = token
        if forwarded is not None:
            headers["HTTP_X_FORWARDED_FOR"] = forwarded
        return self.client.post(
            reverse("api-v1:auth-otp-verify"),
            payload,
            format="json",
            REMOTE_ADDR=IP,
            **headers,
        )

    def _sent_challenge(self, phone=PHONE):
        requested = timezone.now() - timedelta(seconds=2)
        reservation = reserve_otp_challenge(
            phone_number=phone,
            request_ip=IP,
            now=requested,
        )
        record_delivery_success(
            challenge_id=reservation.challenge.pk,
            sent_at=requested + timedelta(seconds=1),
        )
        reservation.challenge.refresh_from_db()
        return reservation

    def _verify_ip_row(self):
        fingerprint = create_ip_fingerprint(
            ip_address=IP,
            key=settings.MEDISA_IP_HMAC_KEY,
        )
        return PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.VERIFY_IP,
            ip_fingerprint=fingerprint,
        )

    def test_serializer_accepts_ascii_code_and_normalizes_persian_and_arabic_phone_digits(self):
        for phone in ("۰۹۱۲۱۲۳۴۵۶۷", "٠٩١٢١٢٣٤٥٦٧"):
            with self.subTest(phone=phone):
                serializer = OTPVerifyInputSerializer(
                    data={"phone_number": phone, "code": "001234"}
                )
                self.assertTrue(serializer.is_valid())
                self.assertEqual(
                    serializer.validated_data,
                    {"phone_number": "+989121234567", "code": "001234"},
                )

    def test_valid_code_normalizes_phone_creates_minimal_customer_and_session(self):
        challenge = self._sent_challenge()
        request_ip_row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP
        )
        request_events_before = list(request_ip_row.event_timestamps)
        session = self.client.session
        session["prelogin"] = "kept only until login rotates the key"
        session.save()
        old_session_key = session.session_key

        response = self._post(
            {"phone_number": "۰۹۱۲۱۲۳۴۵۶۷", "code": challenge.code},
            token=self.csrf_token,
            forwarded="203.0.113.201",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(
            set(body),
            {"id", "phone_number", "first_name", "last_name", "phone_verified", "csrfToken"},
        )
        self.assertEqual(body["phone_number"], "+989121234567")
        self.assertTrue(body["phone_verified"])
        self.assertNotIn("sessionid", body)
        self.assertNotIn(challenge.code, response.content.decode())

        user = User.objects.get(phone_number="+989121234567")
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertIsNotNone(user.phone_verified_at)
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.CONSUMED)
        self.assertNotEqual(self.client.session.session_key, old_session_key)

        me = self.client.get(reverse("api-v1:auth-me"))
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.json()["id"], user.pk)
        logout = self.client.post(
            reverse("api-v1:auth-logout"),
            {},
            format="json",
            HTTP_X_CSRFTOKEN=body["csrfToken"],
        )
        self.assertEqual(logout.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get(reverse("api-v1:auth-me")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        verify_ip = self._verify_ip_row()
        self.assertEqual(len(verify_ip.event_timestamps), 1)
        self.assertNotIn(IP, verify_ip.ip_fingerprint)
        spoofed_fingerprint = create_ip_fingerprint(
            ip_address="203.0.113.201", key=settings.MEDISA_IP_HMAC_KEY
        )
        self.assertFalse(
            PhoneOTPThrottle.objects.filter(
                scope=PhoneOTPThrottle.Scope.VERIFY_IP,
                ip_fingerprint=spoofed_fingerprint,
            ).exists()
        )
        request_ip_row.refresh_from_db()
        self.assertEqual(request_ip_row.event_timestamps, request_events_before)

    def test_missing_and_invalid_csrf_consume_no_quota_or_challenge_state(self):
        challenge = self._sent_challenge()
        for token in (None, "invalid-csrf-token"):
            with self.subTest(token=token):
                response = self._post(
                    {"phone_number": PHONE, "code": challenge.code},
                    token=token,
                )
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(
            PhoneOTPThrottle.objects.filter(scope=PhoneOTPThrottle.Scope.VERIFY_IP).exists()
        )
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(challenge.challenge.failed_attempts, 0)

    def test_invalid_phone_and_code_consume_verify_quota_without_request_ip_quota(self):
        challenge = self._sent_challenge()
        challenge_fields_before = (
            challenge.challenge.status,
            challenge.challenge.failed_attempts,
            challenge.challenge.code_digest,
            challenge.challenge.generation,
            challenge.challenge.expires_at,
        )
        request_ip_row = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.REQUEST_IP
        )
        request_events_before = list(request_ip_row.event_timestamps)
        for payload in (
            {"phone_number": "not-a-phone", "code": "123456"},
            {"phone_number": PHONE, "code": "۱۲۳۴۵۶"},
            {"phone_number": PHONE, "code": "12345"},
            {"phone_number": PHONE, "code": "1234567"},
            {"phone_number": PHONE, "code": "12a456"},
            {"phone_number": PHONE, "code": 123456},
        ):
            response = self._post(payload, token=self.csrf_token)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(
                response.json(),
                {"detail": "The phone number or verification code is invalid."},
            )

        verify_ip = self._verify_ip_row()
        self.assertEqual(len(verify_ip.event_timestamps), 6)
        request_ip_row.refresh_from_db()
        self.assertEqual(request_ip_row.event_timestamps, request_events_before)
        self.assertNotIn(IP, verify_ip.ip_fingerprint)
        challenge.challenge.refresh_from_db()
        self.assertEqual(
            (
                challenge.challenge.status,
                challenge.challenge.failed_attempts,
                challenge.challenge.code_digest,
                challenge.challenge.generation,
                challenge.challenge.expires_at,
            ),
            challenge_fields_before,
        )

    def test_verify_ip_limit_is_independent_and_returns_retry_after(self):
        for _ in range(30):
            response = self._post(
                {"phone_number": "bad", "code": "000000"},
                token=self.csrf_token,
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        rejected = self._post(
            {"phone_number": "bad", "code": "000000"},
            token=self.csrf_token,
        )
        self.assertEqual(rejected.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", rejected)
        self.assertEqual(len(self._verify_ip_row().event_timestamps), 30)

    def test_verify_ip_daily_limit_is_enforced(self):
        now = timezone.now()
        fingerprint = create_ip_fingerprint(ip_address=IP, key=settings.MEDISA_IP_HMAC_KEY)
        now_us = int(now.timestamp() * 1_000_000)
        PhoneOTPThrottle.objects.create(
            scope=PhoneOTPThrottle.Scope.VERIFY_IP,
            ip_fingerprint=fingerprint,
            event_timestamps=[now_us - index * 600 * 1_000_000 for index in range(100, 0, -1)],
            last_activity_at=now,
        )

        response = self._post(
            {"phone_number": "bad", "code": "000000"}, token=self.csrf_token
        )

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Retry-After", response)
        self.assertEqual(len(self._verify_ip_row().event_timestamps), 100)

    def test_wrong_code_counts_attempts_and_fifth_attempt_invalidates(self):
        challenge = self._sent_challenge()
        for attempt in range(5):
            response = self._post(
                {"phone_number": PHONE, "code": "000000" if challenge.code != "000000" else "000001"},
                token=self.csrf_token,
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            challenge.challenge.refresh_from_db()
            if attempt < 4:
                self.assertEqual(challenge.challenge.status, PhoneOTP.Status.SENT)
                self.assertEqual(challenge.challenge.failed_attempts, attempt + 1)
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.FAILED)
        self.assertEqual(challenge.challenge.failed_attempts, 5)
        self.assertEqual(
            challenge.challenge.failure_reason,
            PhoneOTP.FailureReason.ATTEMPTS_EXHAUSTED,
        )
        self.assertIsNone(
            PhoneOTPThrottle.objects.get(scope=PhoneOTPThrottle.Scope.PHONE).active_generation
        )

    def test_expired_missing_and_failed_challenges_are_generic(self):
        challenge = self._sent_challenge()
        PhoneOTP.objects.filter(pk=challenge.challenge.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        expired = self._post(
            {"phone_number": PHONE, "code": challenge.code}, token=self.csrf_token
        )
        self.assertEqual(expired.status_code, status.HTTP_400_BAD_REQUEST)
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.EXPIRED)

        failed_phone = "09351234567"
        failed = reserve_otp_challenge(phone_number=failed_phone, request_ip="192.0.2.45")
        record_delivery_failure(challenge_id=failed.challenge.pk)
        failed_response = self._post(
            {"phone_number": failed_phone, "code": failed.code}, token=self.csrf_token
        )
        missing_response = self._post(
            {"phone_number": "09221234567", "code": "123456"}, token=self.csrf_token
        )
        self.assertEqual(failed_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(failed_response.json(), missing_response.json())

    def test_old_generation_cannot_verify_after_newer_delivery_activates(self):
        first_requested = timezone.now() - timedelta(seconds=61)
        first = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=first_requested,
        )
        second = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=first_requested + timedelta(seconds=60),
        )
        sent_at = timezone.now()
        record_delivery_success(challenge_id=second.challenge.pk, sent_at=sent_at)
        record_delivery_success(
            challenge_id=first.challenge.pk,
            sent_at=sent_at + timedelta(seconds=1),
        )

        response = self._post(
            {"phone_number": PHONE, "code": first.code}, token=self.csrf_token
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        first.challenge.refresh_from_db()
        second.challenge.refresh_from_db()
        self.assertEqual(first.challenge.status, PhoneOTP.Status.INVALIDATED)
        self.assertEqual(second.challenge.status, PhoneOTP.Status.SENT)

    def test_inactive_and_staff_accounts_consume_code_without_verification_or_login(self):
        for index, flags in enumerate(
            ({"is_active": False}, {"is_staff": True}, {"is_superuser": True})
        ):
            phone = f"0912000000{index}"
            user = User.objects.create_user(phone_number=phone, **flags)
            challenge = self._sent_challenge(phone)
            response = self._post(
                {"phone_number": phone, "code": challenge.code}, token=self.csrf_token
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertEqual(
                response.json(),
                {"detail": "The phone number or verification code is invalid."},
            )
            user.refresh_from_db()
            challenge.challenge.refresh_from_db()
            self.assertIsNone(user.phone_verified_at)
            self.assertEqual(challenge.challenge.status, PhoneOTP.Status.CONSUMED)
            self.assertEqual(
                self.client.get(reverse("api-v1:auth-me")).status_code,
                status.HTTP_403_FORBIDDEN,
            )

    def test_existing_active_customer_is_reused_and_verified(self):
        user = User.objects.create_user(phone_number=PHONE, first_name="Existing")
        challenge = self._sent_challenge()
        response = self._post(
            {"phone_number": PHONE, "code": challenge.code}, token=self.csrf_token
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(User.objects.filter(phone_number=user.phone_number).count(), 1)
        user.refresh_from_db()
        self.assertIsNotNone(user.phone_verified_at)

    def test_duplicate_phone_full_clean_race_recovers_existing_customer(self):
        challenge = self._sent_challenge()
        competing_user = User.objects.create_user(phone_number=PHONE, first_name="Winner")
        queryset = Mock()
        queryset.filter.return_value.first.side_effect = [None, competing_user]
        duplicate_phone_error = ValidationError(
            {
                "phone_number": [
                    ValidationError("A user with this phone already exists.", code="unique")
                ]
            }
        )

        with (
            patch.object(User.objects, "select_for_update", return_value=queryset),
            patch.object(User.objects, "create_user", side_effect=duplicate_phone_error) as create,
        ):
            result = verify_otp_challenge(phone_number=PHONE, code=challenge.code)

        self.assertTrue(result.accepted)
        self.assertEqual(result.user.pk, competing_user.pk)
        create.assert_called_once()
        competing_user.refresh_from_db()
        self.assertIsNotNone(competing_user.phone_verified_at)
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.CONSUMED)

    def test_unrelated_or_unrecoverable_validation_error_is_not_swallowed(self):
        challenge = self._sent_challenge()
        unrelated_error = ValidationError(
            {"first_name": [ValidationError("Invalid name.", code="invalid")]}
        )
        with patch.object(User.objects, "create_user", side_effect=unrelated_error):
            with self.assertRaises(ValidationError):
                verify_otp_challenge(phone_number=PHONE, code=challenge.code)

        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(challenge.challenge.failed_attempts, 0)

        duplicate_phone_error = ValidationError(
            {
                "phone_number": [
                    ValidationError("A user with this phone already exists.", code="unique")
                ]
            }
        )
        queryset = Mock()
        queryset.filter.return_value.first.side_effect = [None, None]
        with (
            patch.object(User.objects, "select_for_update", return_value=queryset),
            patch.object(User.objects, "create_user", side_effect=duplicate_phone_error),
        ):
            with self.assertRaises(ValidationError) as raised:
                verify_otp_challenge(phone_number=PHONE, code=challenge.code)

        self.assertIs(raised.exception, duplicate_phone_error)
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.SENT)

    def test_session_failure_does_not_restore_consumed_otp(self):
        challenge = self._sent_challenge()
        with patch("accounts.views.login", side_effect=RuntimeError("session backend unavailable")):
            response = self._post(
                {"phone_number": PHONE, "code": challenge.code}, token=self.csrf_token
            )
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.CONSUMED)
        retry = self._post(
            {"phone_number": PHONE, "code": challenge.code}, token=self.csrf_token
        )
        self.assertEqual(retry.status_code, status.HTTP_400_BAD_REQUEST)

    def test_account_and_challenge_changes_roll_back_together(self):
        challenge = self._sent_challenge()
        original_save = PhoneOTP.save

        def fail_consumption(instance, *args, **kwargs):
            if instance.pk == challenge.challenge.pk and instance.status == PhoneOTP.Status.CONSUMED:
                raise RuntimeError("simulated consume failure")
            return original_save(instance, *args, **kwargs)

        with patch.object(PhoneOTP, "save", fail_consumption):
            response = self._post(
                {"phone_number": PHONE, "code": challenge.code}, token=self.csrf_token
            )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertFalse(User.objects.filter(phone_number="+989121234567").exists())
        challenge.challenge.refresh_from_db()
        self.assertEqual(challenge.challenge.status, PhoneOTP.Status.SENT)
        self.assertEqual(challenge.challenge.failed_attempts, 0)
        phone_mutex = PhoneOTPThrottle.objects.get(
            scope=PhoneOTPThrottle.Scope.PHONE,
            phone_number="+989121234567",
        )
        self.assertEqual(phone_mutex.active_generation, challenge.challenge.generation)


class OTPVerifyConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def test_concurrent_verification_consumes_challenge_once(self):
        sent_at = timezone.now() - timedelta(seconds=2)
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=sent_at,
        )
        record_delivery_success(
            challenge_id=reservation.challenge.pk,
            sent_at=sent_at + timedelta(seconds=1),
        )
        barrier = Barrier(2)

        def verify():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return verify_otp_challenge(phone_number=PHONE, code=reservation.code).accepted
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(lambda _: verify(), range(2)))

        self.assertEqual(sorted(outcomes), [False, True])
        reservation.challenge.refresh_from_db()
        self.assertEqual(reservation.challenge.status, PhoneOTP.Status.CONSUMED)
        self.assertEqual(User.objects.filter(phone_number="+989121234567").count(), 1)

    def test_concurrent_wrong_attempts_are_counted_atomically(self):
        sent_at = timezone.now() - timedelta(seconds=2)
        reservation = reserve_otp_challenge(
            phone_number=PHONE,
            request_ip=IP,
            now=sent_at,
        )
        record_delivery_success(
            challenge_id=reservation.challenge.pk,
            sent_at=sent_at + timedelta(seconds=1),
        )
        wrong_code = "000000" if reservation.code != "000000" else "000001"
        barrier = Barrier(5)

        def verify_wrong():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return verify_otp_challenge(phone_number=PHONE, code=wrong_code).accepted
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=5) as executor:
            outcomes = list(executor.map(lambda _: verify_wrong(), range(5)))

        self.assertEqual(outcomes, [False] * 5)
        reservation.challenge.refresh_from_db()
        self.assertEqual(reservation.challenge.failed_attempts, 5)
        self.assertEqual(reservation.challenge.status, PhoneOTP.Status.FAILED)
