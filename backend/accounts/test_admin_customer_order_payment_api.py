from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase

from accounts.models import SensitiveDataAccessAudit
from addresses.models import CustomerAddress
from locations.models import City, Province
from rest_framework.test import APIClient


User = get_user_model()


class CustomerOrderPaymentAdminAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = User.objects.create_user("+989121110001")
        self.staff.is_staff = True
        self.staff.save(update_fields=("is_staff",))
        self.customer = User.objects.create_user(
            "+989121110002",
            first_name="سارا",
            last_name="احمدی",
        )

    def grant(self, app_label, *codenames):
        for codename in codenames:
            permission = Permission.objects.get(
                content_type__app_label=app_label,
                codename=codename,
            )
            self.staff.user_permissions.add(permission)
        for cache_name in ("_perm_cache", "_user_perm_cache", "_group_perm_cache"):
            if hasattr(self.staff, cache_name):
                delattr(self.staff, cache_name)

    def auth(self, user=None):
        self.client.force_authenticate(user=user)

    def test_customer_list_requires_active_staff_and_view_user(self):
        url = "/api/v1/admin/customers/"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.auth(self.customer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.auth(self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.grant("accounts", "view_user")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.customer.pk)
        self.assertNotIn("phone_number", response.data["results"][0])

    def test_customer_detail_sensitive_phone_requires_permission_reason_and_audit(self):
        self.grant("accounts", "view_user")
        self.auth(self.staff)
        url = f"/api/v1/admin/customers/{self.customer.pk}/?include_sensitive=true&reason=تماس%20با%20مشتری"
        denied = self.client.get(url)
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)

        self.grant("accounts", "view_sensitive_customer_data")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["phone_number"], self.customer.phone_number)
        audit = SensitiveDataAccessAudit.objects.get()
        self.assertEqual(audit.customer, self.customer)
        self.assertEqual(audit.actor, self.staff)
        self.assertEqual(audit.context, SensitiveDataAccessAudit.Context.CUSTOMER_LOOKUP)
        self.assertEqual(audit.accessed_fields, ["phone_number"])

    def test_customer_sensitive_read_requires_reason(self):
        self.grant("accounts", "view_user", "view_sensitive_customer_data")
        self.auth(self.staff)
        response = self.client.get(
            f"/api/v1/admin/customers/{self.customer.pk}/?include_sensitive=true"
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("phone_number", response.data)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)

    def test_customer_address_read_is_audited_and_read_only(self):
        province = Province.objects.create(name="تهران")
        city = City.objects.create(name="تهران", province=province)
        address = CustomerAddress.objects.create(
            user=self.customer,
            recipient_first_name="سارا",
            recipient_last_name="احمدی",
            recipient_phone=self.customer.phone_number,
            city=city,
            postal_code="1234567890",
            street="خیابان نمونه",
            plaque="۱۲",
        )
        self.grant(
            "addresses",
            "view_customeraddress",
        )
        self.grant("accounts", "view_sensitive_customer_data")
        self.auth(self.staff)
        url = (
            f"/api/v1/admin/customers/{self.customer.pk}/addresses/"
            "?reason=بررسی%20نشانی"
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], address.pk)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 1)
        audit = SensitiveDataAccessAudit.objects.get()
        self.assertEqual(
            audit.accessed_fields,
            [
                "title",
                "recipient_first_name",
                "recipient_last_name",
                "recipient_phone",
                "province_name",
                "city_name",
                "postal_code",
                "district",
                "street",
                "plaque",
                "unit",
                "alley",
                "additional_info",
            ],
        )
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 405)

    def test_audit_storage_failure_never_returns_sensitive_customer_data(self):
        self.grant("accounts", "view_user", "view_sensitive_customer_data")
        self.auth(self.staff)
        url = (
            f"/api/v1/admin/customers/{self.customer.pk}/"
            "?include_sensitive=true&reason=بررسی"
        )
        with patch(
            "accounts.admin_customer_api.record_sensitive_data_access",
            side_effect=RuntimeError("audit unavailable"),
        ):
            response = self.client.get(url)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("phone_number", response.data)

    def test_order_and_payment_lists_are_read_only_and_permission_gated(self):
        endpoints = (
            ("/api/v1/admin/orders/", "orders", "view_order"),
            ("/api/v1/admin/payments/", "payments", "view_payment"),
        )
        self.auth(self.staff)
        for url, _app, _permission in endpoints:
            self.assertEqual(self.client.get(url).status_code, 403)

        self.grant("orders", "view_order")
        self.grant("payments", "view_payment")
        for url, _app, _permission in endpoints:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["count"], 0)
            self.assertEqual(self.client.post(url, {}, format="json").status_code, 405)

    def test_nested_order_and_payment_event_endpoints_require_exact_permissions(self):
        self.auth(self.staff)
        order_id = "00000000-0000-0000-0000-000000000001"
        payment_id = "00000000-0000-0000-0000-000000000002"
        self.assertEqual(
            self.client.get(f"/api/v1/admin/orders/{order_id}/events/").status_code,
            403,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/admin/payments/{payment_id}/events/").status_code,
            403,
        )

        self.grant("orders", "view_orderevent")
        self.grant("payments", "view_paymentevent")
        self.assertEqual(
            self.client.get(f"/api/v1/admin/orders/{order_id}/events/").status_code,
            404,
        )
        self.assertEqual(
            self.client.get(f"/api/v1/admin/payments/{payment_id}/events/").status_code,
            404,
        )
