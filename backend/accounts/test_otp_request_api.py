"""Integration tests for the CSRF-protected OTP request endpoint."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import PhoneOTP, PhoneOTPThrottle
from accounts.otp_services import (
    record_delivery_failure,
    record_delivery_success,
    reserve_otp_challenge,
)
from accounts.otp_throttling import OTPThrottleRejected
from accounts.sms.base import SMSResult
from accounts.sms.exceptions import (
    SMSConfigurationError,
    SMSRejectedError,
    SMSTemporaryError,
    SMSUnknownOutcomeError,
)


class OTPRequestEndpointTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.provider = Mock()
        self.provider.send_otp.return_value = SMSResult(True, "fake")
        self.reservation = SimpleNamespace(
            challenge=SimpleNamespace(pk=uuid4(), phone_number="+989121234567"),
            code="001234",
        )

    def _csrf_token(self):
        response = self.client.get(reverse("api-v1:auth-csrf"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("csrftoken", response.cookies)
        return response.json()["csrfToken"]

    @patch("accounts.views.record_delivery_success")
    @patch("accounts.views.reserve_otp_challenge")
    @patch("accounts.views.get_sms_provider")
    def test_request_requires_csrf_even_for_anonymous_users(
        self, get_provider, reserve, mark_success
    ):
        get_provider.return_value = self.provider

        response = self.client.post(
            reverse("api-v1:auth-otp-request"),
            {"phone_number": "09121234567"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        reserve.assert_not_called()
        self.provider.send_otp.assert_not_called()
        mark_success.assert_not_called()

    @patch("accounts.views.record_delivery_success")
    @patch("accounts.views.reserve_otp_challenge")
    @patch("accounts.views.get_sms_provider")
    def test_valid_csrf_request_normalizes_phone_and_ignores_forwarded_ip(
        self, get_provider, reserve, mark_success
    ):
        get_provider.return_value = self.provider
        reserve.return_value = self.reservation
        token = self._csrf_token()

        response = self.client.post(
            reverse("api-v1:auth-otp-request"),
            {"phone_number": "۰۹۱۲۱۲۳۴۵۶۷"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
            REMOTE_ADDR="192.0.2.10",
            HTTP_X_FORWARDED_FOR="203.0.113.99",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.json(),
            {"detail": "If the phone number is eligible, an authentication code will be sent."},
        )
        reserve.assert_called_once_with(
            phone_number="+989121234567",
            request_ip="192.0.2.10",
        )
        self.provider.send_otp.assert_called_once_with(
            phone_number="+989121234567",
            code="001234",
        )
        mark_success.assert_called_once()
        self.assertNotIn("001234", response.content.decode("utf-8"))

    @patch("accounts.views.get_sms_provider")
    def test_invalid_phone_is_rejected_before_provider_or_reservation(self, get_provider):
        response = self.client.post(
            reverse("api-v1:auth-otp-request"),
            {"phone_number": "not a phone"},
            format="json",
            HTTP_X_CSRFTOKEN=self._csrf_token(),
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        get_provider.assert_not_called()

    @patch("accounts.views.record_delivery_failure")
    @patch("accounts.views.reserve_otp_challenge")
    @patch("accounts.views.get_sms_provider")
    def test_unknown_delivery_outcome_is_generic_and_never_activated(
        self, get_provider, reserve, mark_failure
    ):
        get_provider.return_value = self.provider
        reserve.return_value = self.reservation
        self.provider.send_otp.side_effect = SMSUnknownOutcomeError()

        response = self.client.post(
            reverse("api-v1:auth-otp-request"),
            {"phone_number": "09121234567"},
            format="json",
            HTTP_X_CSRFTOKEN=self._csrf_token(),
        )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertNotIn("001234", response.content.decode("utf-8"))
        mark_failure.assert_called_once_with(
            challenge_id=self.reservation.challenge.pk,
            reason=PhoneOTP.FailureReason.DELIVERY_TIMEOUT,
        )

    @patch("accounts.views.reserve_otp_challenge")
    @patch("accounts.views.get_sms_provider")
    def test_quota_rejection_returns_retry_after_without_sending(self, get_provider, reserve):
        get_provider.return_value = self.provider
        reserve.side_effect = OTPThrottleRejected("phone", 60, 12_000_000)

        response = self.client.post(
            reverse("api-v1:auth-otp-request"),
            {"phone_number": "09121234567"},
            format="json",
            HTTP_X_CSRFTOKEN=self._csrf_token(),
        )

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(response["Retry-After"], "12")
        self.provider.send_otp.assert_not_called()


class OTPRequestProviderFailureLifecycleTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        csrf = self.client.get(reverse("api-v1:auth-csrf"))
        self.assertEqual(csrf.status_code, status.HTTP_200_OK)
        self.csrf_token = csrf.json()["csrfToken"]

    def test_provider_failures_fail_new_challenge_and_preserve_previous_code(self):
        failures = (
            (SMSRejectedError, PhoneOTP.FailureReason.DELIVERY_FAILED),
            (SMSTemporaryError, PhoneOTP.FailureReason.DELIVERY_FAILED),
            (SMSConfigurationError, PhoneOTP.FailureReason.DELIVERY_FAILED),
            (SMSUnknownOutcomeError, PhoneOTP.FailureReason.DELIVERY_TIMEOUT),
            (False, PhoneOTP.FailureReason.DELIVERY_FAILED),
        )

        for index, (failure, expected_reason) in enumerate(failures):
            with self.subTest(failure=failure):
                phone_number = f"0912000000{index}"
                request_ip = f"192.0.2.{10 + index}"
                first_requested_at = timezone.now() - timedelta(seconds=61)
                previous = reserve_otp_challenge(
                    phone_number=phone_number,
                    request_ip=request_ip,
                    now=first_requested_at,
                )
                record_delivery_success(
                    challenge_id=previous.challenge.pk,
                    sent_at=first_requested_at,
                )
                previous.challenge.refresh_from_db()
                previous_expiry = previous.challenge.expires_at

                provider = Mock()
                if failure is False:
                    provider.send_otp.return_value = SMSResult(False, "fake")
                else:
                    provider.send_otp.side_effect = failure(
                        "private provider response details"
                    )

                with (
                    patch("accounts.views.get_sms_provider", return_value=provider),
                    patch(
                        "accounts.views.record_delivery_failure",
                        wraps=record_delivery_failure,
                    ) as fail_callback,
                    patch(
                        "accounts.views.record_delivery_success",
                        wraps=record_delivery_success,
                    ) as activate_callback,
                ):
                    response = self.client.post(
                        reverse("api-v1:auth-otp-request"),
                        {"phone_number": phone_number},
                        format="json",
                        HTTP_X_CSRFTOKEN=self.csrf_token,
                        REMOTE_ADDR=request_ip,
                    )

                self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
                self.assertEqual(
                    response.json(),
                    {"detail": "The authentication service is temporarily unavailable."},
                )
                self.assertNotIn(
                    "private provider response details",
                    response.content.decode("utf-8"),
                )
                fail_callback.assert_called_once()
                activate_callback.assert_not_called()

                previous.challenge.refresh_from_db()
                failed = PhoneOTP.objects.get(
                    phone_number=previous.challenge.phone_number,
                    generation=2,
                )
                self.assertEqual(previous.challenge.status, PhoneOTP.Status.SENT)
                self.assertEqual(previous.challenge.expires_at, previous_expiry)
                self.assertEqual(failed.status, PhoneOTP.Status.FAILED)
                self.assertEqual(failed.failure_reason, expected_reason)

                phone_throttle = PhoneOTPThrottle.objects.get(
                    scope=PhoneOTPThrottle.Scope.PHONE,
                    phone_number=previous.challenge.phone_number,
                )
                request_ip_throttle = PhoneOTPThrottle.objects.get(
                    scope=PhoneOTPThrottle.Scope.REQUEST_IP,
                    ip_fingerprint=failed.request_ip_fingerprint,
                )
                self.assertEqual(phone_throttle.active_generation, 1)
                self.assertEqual(len(phone_throttle.event_timestamps), 2)
                self.assertEqual(len(request_ip_throttle.event_timestamps), 2)
