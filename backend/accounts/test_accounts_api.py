"""Integration tests for the session-based accounts API."""

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User


class AccountsApiSessionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone_number="09121234567",
            first_name="Sara",
            last_name="Example",
        )
        self.client = APIClient()

    def test_csrf_bootstrap_is_public_and_returns_matching_cookie_token(self):
        response = self.client.get(reverse("api-v1:auth-csrf"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(set(response.json()), {"csrfToken"})
        self.assertIn("csrftoken", response.cookies)
        self.assertTrue(response.cookies["csrftoken"].value)
        self.assertEqual(len(response.json()["csrfToken"]), 64)

    def test_csrf_bootstrap_does_not_allow_unsafe_methods(self):
        response = self.client.post(
            reverse("api-v1:auth-csrf"), {}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_me_requires_authentication_and_returns_profile_and_access_flags(self):
        anonymous_response = self.client.get(reverse("api-v1:auth-me"))
        self.assertEqual(
            anonymous_response.status_code, status.HTTP_403_FORBIDDEN
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("api-v1:auth-me"))
        persisted_response = self.client.get(reverse("api-v1:auth-me"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(persisted_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.json(),
            {
                "id": self.user.pk,
                "phone_number": "+989121234567",
                "first_name": "Sara",
                "last_name": "Example",
                "phone_verified": False,
                "is_staff": False,
                "is_superuser": False,
                "permissions": [],
            },
        )
        self.assertNotIn("password", response.json())
        self.assertNotIn("groups", response.json())
        self.assertNotIn("user_permissions", response.json())

    def test_staff_user_can_access_me_without_changing_staff_status(self):
        staff_user = User.objects.create_user(
            phone_number="09351234567",
            is_staff=True,
            phone_verified_at=timezone.now(),
        )
        self.client.force_login(staff_user)

        response = self.client.get(reverse("api-v1:auth-me"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.json()["phone_verified"])
        self.assertTrue(response.json()["is_staff"])
        self.assertFalse(response.json()["is_superuser"])
        self.assertEqual(response.json()["permissions"], [])
        staff_user.refresh_from_db()
        self.assertTrue(staff_user.is_staff)

    def test_logout_requires_authentication(self):
        response = self.client.post(
            reverse("api-v1:auth-logout"), {}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_logout_enforces_csrf_for_a_real_session_and_ends_the_session(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)

        csrf_response = client.get(reverse("api-v1:auth-csrf"))
        csrf_token = csrf_response.json()["csrfToken"]
        self.assertIn("csrftoken", csrf_response.cookies)

        rejected = client.post(
            reverse("api-v1:auth-logout"), {}, format="json"
        )
        self.assertEqual(rejected.status_code, status.HTTP_403_FORBIDDEN)

        accepted = client.post(
            reverse("api-v1:auth-logout"),
            {},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)

        current_user = client.get(reverse("api-v1:auth-me"))
        self.assertEqual(current_user.status_code, status.HTTP_403_FORBIDDEN)
