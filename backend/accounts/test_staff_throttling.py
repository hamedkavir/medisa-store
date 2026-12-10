"""Unit tests for the PostgreSQL-backed staff sign-in quotas."""

from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from accounts.models import PhoneOTPThrottle, StaffLoginThrottle, User
from accounts.otp_services import reserve_otp_challenge
from accounts.staff_throttling import (
    StaffLoginRejected,
    StaffThrottleHistoryCorrupt,
    attempt_staff_login,
)


PASSWORD = "Staff-Login-Test-7281"
PHONE = "+989351234567"
IP = "fingerprint-a"


class StaffThrottleTests(TestCase):
    def setUp(self):
        self.base = timezone.now()
        self.staff = User.objects.create_user(phone_number=PHONE, password=PASSWORD, is_staff=True)

    def _attempt(self, *, password="wrong-password", phone=PHONE, ip=IP, offset=0):
        return attempt_staff_login(
            request=None,
            phone_number=phone,
            password=password,
            ip_fingerprint=ip,
            now=self.base + timedelta(seconds=offset),
        )

    def test_sixth_attempt_is_rejected_before_the_password_check(self):
        for offset in range(5):
            self.assertIsNone(self._attempt(ip=f"fp-{offset}", offset=offset))

        with patch("accounts.staff_throttling.authenticate") as authenticate:
            with self.assertRaises(StaffLoginRejected) as raised:
                self._attempt(password=PASSWORD, ip="fp-new", offset=5)

        authenticate.assert_not_called()
        self.assertEqual(raised.exception.retry_after, 895)

    def test_successful_sign_in_does_not_consume_quota(self):
        for offset in range(4):
            self._attempt(ip=f"fp-{offset}", offset=offset)

        self.assertEqual(self._attempt(password=PASSWORD, ip="fp-ok", offset=4), self.staff)
        self.assertIsNone(self._attempt(ip="fp-5", offset=5))
        with self.assertRaises(StaffLoginRejected):
            self._attempt(password=PASSWORD, ip="fp-6", offset=6)

    def test_phone_window_reopens_after_fifteen_minutes(self):
        for _ in range(5):
            self._attempt(ip="fp-same")

        with self.assertRaises(StaffLoginRejected):
            self._attempt(ip="fp-x", offset=899)
        self.assertIsNone(self._attempt(ip="fp-y", offset=900))

    def test_ip_limit_applies_across_different_phones(self):
        for index in range(20):
            self.assertIsNone(
                self._attempt(phone=f"+98912{index:07d}", offset=index)
            )

        with self.assertRaises(StaffLoginRejected):
            self._attempt(phone="+989129999999", offset=20)

    def test_phone_spellings_share_one_quota(self):
        spellings = [
            "09351234567",
            "+98 935 123 4567",
            "۰۹۳۵۱۲۳۴۵۶۷",
            "9351234567",
            "00989351234567",
        ]
        for offset, spelling in enumerate(spellings):
            self.assertIsNone(self._attempt(phone=spelling, ip=f"fp-{offset}", offset=offset))

        with self.assertRaises(StaffLoginRejected):
            self._attempt(ip="fp-spelling", offset=5)

    def test_phone_and_ip_limits_are_independent(self):
        # Five failures exhaust this phone, even though each used a fresh IP.
        for offset in range(5):
            self._attempt(ip=f"fp-phone-{offset}", offset=offset)
        with self.assertRaises(StaffLoginRejected):
            self._attempt(ip="fp-phone-final", offset=5)

        # A different phone from a fresh IP is unaffected by that phone's quota.
        self.assertIsNone(self._attempt(phone="+989351234599", ip="fp-other", offset=6))

        # The IP that carried the five failures is still below its own limit.
        self.assertIsNone(self._attempt(phone="+989351234598", ip="fp-phone-0", offset=7))

    def test_staff_quota_does_not_touch_the_otp_throttles(self):
        for offset in range(5):
            self._attempt(ip=f"fp-{offset}", offset=offset)

        self.assertEqual(PhoneOTPThrottle.objects.count(), 0)
        reservation = reserve_otp_challenge(phone_number=PHONE, request_ip="192.0.2.90")
        self.assertIsNotNone(reservation.challenge.pk)

    def test_malformed_history_fails_closed_without_checking_the_password(self):
        StaffLoginThrottle.objects.create(
            scope=StaffLoginThrottle.Scope.PHONE,
            key=PHONE,
            event_timestamps=["not-a-timestamp"],
            last_activity_at=self.base,
        )

        with patch("accounts.staff_throttling.authenticate") as authenticate:
            with self.assertRaises(StaffThrottleHistoryCorrupt):
                self._attempt(password=PASSWORD)

        authenticate.assert_not_called()
