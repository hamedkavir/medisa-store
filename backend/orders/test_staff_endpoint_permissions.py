"""Authorization matrix for the staff endpoints (Phase 5.4B Part 1).

Each staff endpoint must require active staff status and its exact Django
permission. Staff holding only the other permissions must be refused.
"""

import uuid

from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User


ANONYMOUS_IP = "198.51.100.10"
# (URL name, path argument, HTTP method, required (app_label, codename))
STAFF_ENDPOINTS = (
    ("staff-order-cancel", "pk", "post", ("orders", "cancel_preparing_order")),
    ("order-cod-confirm", "pk", "post", ("orders", "confirm_cod_order")),
    ("payment-resolve-no-transaction", "payment_id", "post", ("payments", "reconcile_ambiguous_payment")),
    ("card-transfer-review", "pk", "post", ("payments", "review_cardtransfersubmission")),
    ("card-transfer-receipt", "pk", "get", ("payments", "review_cardtransfersubmission")),
    ("cod-collection", "pk", "post", ("payments", "record_cod_collection")),
    ("cod-collection-void", "pk", "post", ("payments", "void_codcollection")),
)
ALL_REQUIRED = sorted({required for _, _, _, required in STAFF_ENDPOINTS})


class StaffEndpointAuthorizationTests(TestCase):
    def setUp(self):
        self.counter = 0
        self.customer = self._user()

    def _phone(self):
        self.counter += 1
        return f"0935{self.counter:07d}"

    def _permission(self, app_label, codename):
        return Permission.objects.get(codename=codename, content_type__app_label=app_label)

    def _user(self, *, is_staff=False, is_active=True, perms=()):
        user = User.objects.create_user(
            phone_number=self._phone(), is_staff=is_staff, is_active=is_active
        )
        for app_label, codename in perms:
            user.user_permissions.add(self._permission(app_label, codename))
        return user

    def _grouped_staff(self, required):
        user = self._user(is_staff=True)
        group = Group.objects.create(name=f"staff endpoint matrix {self.counter}")
        group.permissions.add(self._permission(*required))
        user.groups.add(group)
        return user

    def _superuser(self):
        return User.objects.create_superuser(
            phone_number=self._phone(), password="Super-Matrix-Test-1"
        )

    def _call(self, actor, url_name, argument, method):
        client = APIClient(REMOTE_ADDR=ANONYMOUS_IP)
        if actor is not None:
            client.force_login(actor)
        url = reverse(f"api-v1:{url_name}", kwargs={argument: uuid.uuid4()})
        if method == "get":
            return client.get(url)
        return client.post(url, {}, format="json")

    def test_every_staff_endpoint_requires_active_staff_and_its_exact_permission(self):
        for url_name, argument, method, required in STAFF_ENDPOINTS:
            with self.subTest(endpoint=url_name):
                others = [item for item in ALL_REQUIRED if item != required]
                actors = {
                    "anonymous": (None, True),
                    "customer": (self.customer, True),
                    "customer holding the permission": (self._user(perms=[required]), True),
                    "inactive staff with the permission": (
                        self._user(is_staff=True, is_active=False, perms=[required]),
                        True,
                    ),
                    "staff with no permissions": (self._user(is_staff=True), True),
                    "staff with only the other permissions": (
                        self._user(is_staff=True, perms=others),
                        True,
                    ),
                    "staff with the direct permission": (
                        self._user(is_staff=True, perms=[required]),
                        False,
                    ),
                    "staff with the group permission": (self._grouped_staff(required), False),
                    "superuser": (self._superuser(), False),
                }
                for label, (actor, forbidden) in actors.items():
                    with self.subTest(actor=label):
                        response = self._call(actor, url_name, argument, method)
                        if forbidden:
                            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
                        else:
                            self.assertIn(
                                response.status_code,
                                (status.HTTP_400_BAD_REQUEST, status.HTTP_404_NOT_FOUND),
                            )
