"""Staff password sign-in, CSRF, session and /auth/me/ access metadata."""

from unittest.mock import Mock, patch

from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import StaffLoginThrottle, User


STAFF_PHONE = "09351234567"
PASSWORD = "Staff-Login-Test-7281"
GENERIC_DETAIL = {"detail": "The phone number or password is invalid."}
REMOTE = "192.0.2.70"
EXPECTED_KEYS = {
    "id",
    "phone_number",
    "first_name",
    "last_name",
    "phone_verified",
    "is_staff",
    "is_superuser",
    "permissions",
    "csrfToken",
}


class StaffLoginApiTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            phone_number=STAFF_PHONE, password=PASSWORD, is_staff=True
        )
        self.client = APIClient(enforce_csrf_checks=True, REMOTE_ADDR=REMOTE)
        self.csrf_token = self.client.get(reverse("api-v1:auth-csrf")).json()["csrfToken"]

    def _login(self, payload, token=None):
        headers = {"HTTP_X_CSRFTOKEN": token} if token is not None else {}
        return self.client.post(
            reverse("api-v1:auth-staff-login"), payload, format="json", **headers
        )

    def test_valid_staff_login_starts_a_session_and_returns_access_metadata(self):
        session_key_before = self.client.session.session_key

        response = self._login(
            {"phone_number": STAFF_PHONE, "password": PASSWORD}, token=self.csrf_token
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(set(body), EXPECTED_KEYS)
        self.assertTrue(body["is_staff"])
        self.assertFalse(body["is_superuser"])
        self.assertEqual(body["permissions"], [])
        self.assertNotEqual(body["csrfToken"], self.csrf_token)
        self.assertNotIn(PASSWORD, response.content.decode())
        self.assertIsNotNone(self.client.session.session_key)
        self.assertNotEqual(self.client.session.session_key, session_key_before)
        self.assertEqual(
            self.client.get(reverse("api-v1:auth-me")).status_code, status.HTTP_200_OK
        )

    def test_missing_client_address_fails_without_recording_a_failure(self):
        client = APIClient(enforce_csrf_checks=True, REMOTE_ADDR="")
        token = client.get(reverse("api-v1:auth-csrf")).json()["csrfToken"]

        response = client.post(
            reverse("api-v1:auth-staff-login"),
            {"phone_number": STAFF_PHONE, "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(), {"detail": "The request could not be processed."}
        )
        self.assertEqual(StaffLoginThrottle.objects.count(), 0)

    def test_superuser_can_sign_in_and_is_flagged(self):
        User.objects.create_superuser(phone_number="09351234568", password=PASSWORD)

        response = self._login(
            {"phone_number": "09351234568", "password": PASSWORD}, token=self.csrf_token
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.json()["is_superuser"])

    def test_every_credential_failure_returns_the_same_generic_response(self):
        User.objects.create_user(phone_number="09121234567", password=PASSWORD)
        User.objects.create_user(
            phone_number="09351234569", password=PASSWORD, is_staff=True, is_active=False
        )
        User.objects.create_user(phone_number="09351234570", is_staff=True)
        cases = {
            "wrong password": {"phone_number": STAFF_PHONE, "password": "wrong-password"},
            "unknown phone": {"phone_number": "09350000000", "password": PASSWORD},
            "customer account": {"phone_number": "09121234567", "password": PASSWORD},
            "inactive staff": {"phone_number": "09351234569", "password": PASSWORD},
            "staff without usable password": {"phone_number": "09351234570", "password": PASSWORD},
        }
        for label, payload in cases.items():
            with self.subTest(label):
                response = self._login(payload, token=self.csrf_token)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertEqual(response.json(), GENERIC_DETAIL)

    def test_malformed_input_is_a_field_validation_error(self):
        for label, payload in {
            "malformed phone": {"phone_number": "not-a-phone", "password": PASSWORD},
            "blank password": {"phone_number": STAFF_PHONE, "password": ""},
        }.items():
            with self.subTest(label):
                response = self._login(payload, token=self.csrf_token)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertNotEqual(response.json(), GENERIC_DETAIL)

    def test_missing_or_invalid_csrf_is_rejected_without_a_session(self):
        payload = {"phone_number": STAFF_PHONE, "password": PASSWORD}

        self.assertEqual(self._login(payload).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self._login(payload, token="x" * 64).status_code, status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.get(reverse("api-v1:auth-me")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_staff_login_never_calls_the_sms_provider(self):
        provider = Mock()
        with patch("accounts.views.get_sms_provider", return_value=provider) as factory:
            response = self._login(
                {"phone_number": STAFF_PHONE, "password": PASSWORD}, token=self.csrf_token
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        factory.assert_not_called()
        provider.send_otp.assert_not_called()

    def test_logout_ends_the_staff_session(self):
        body = self._login(
            {"phone_number": STAFF_PHONE, "password": PASSWORD}, token=self.csrf_token
        ).json()

        logout = self.client.post(
            reverse("api-v1:auth-logout"), {}, format="json", HTTP_X_CSRFTOKEN=body["csrfToken"]
        )

        self.assertEqual(logout.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.get(reverse("api-v1:auth-me")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_five_failures_block_every_spelling_of_the_same_phone(self):
        spellings = [
            "09351234567",
            "+989351234567",
            "۰۹۳۵۱۲۳۴۵۶۷",
            "0935 123 4567",
            "+98 935 123 4567",
        ]
        for spelling in spellings:
            response = self._login(
                {"phone_number": spelling, "password": "wrong-password"},
                token=self.csrf_token,
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        blocked = self._login(
            {"phone_number": STAFF_PHONE, "password": PASSWORD}, token=self.csrf_token
        )

        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertGreater(int(blocked["Retry-After"]), 0)
        self.assertEqual(
            blocked.json(), {"detail": "Too many requests. Please try again later."}
        )
        self.assertEqual(
            self.client.get(reverse("api-v1:auth-me")).status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_me_reports_direct_and_group_permissions_for_staff(self):
        direct = Permission.objects.get(
            codename="cancel_preparing_order", content_type__app_label="orders"
        )
        grouped = Permission.objects.get(
            codename="review_cardtransfersubmission", content_type__app_label="payments"
        )
        self.staff.user_permissions.add(direct)
        group = Group.objects.create(name="Staff login test reviewers")
        group.permissions.add(grouped)
        self.staff.groups.add(group)
        self.client.force_login(self.staff)

        body = self.client.get(reverse("api-v1:auth-me")).json()

        self.assertEqual(
            body["permissions"],
            ["orders.cancel_preparing_order", "payments.review_cardtransfersubmission"],
        )
        self.assertTrue(body["is_staff"])
        self.assertFalse(body["is_superuser"])

    def test_me_superuser_permissions_match_django(self):
        admin = User.objects.create_superuser(phone_number="09351234571", password=PASSWORD)
        self.client.force_login(admin)

        body = self.client.get(reverse("api-v1:auth-me")).json()

        self.assertTrue(body["is_superuser"])
        self.assertEqual(body["permissions"], sorted(admin.get_all_permissions()))
