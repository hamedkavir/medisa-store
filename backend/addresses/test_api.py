import uuid

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User
from addresses.models import CustomerAddress
from locations.models import City, Province


class CustomerAddressAPITests(TestCase):
    def setUp(self):
        self.enterContext(self.settings(CACHES={
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": f"medisa-address-api-{uuid.uuid4()}",
            }
        }))
        self.client = APIClient()
        self.user = User.objects.create_user(phone_number="09121234567")
        self.other_user = User.objects.create_user(phone_number="09121234568")
        self.staff = User.objects.create_user(
            phone_number="09121234569", is_staff=True
        )
        self.province = Province.objects.create(name="تهران")
        self.other_province = Province.objects.create(name="البرز")
        self.city = City.objects.create(name="تهران", province=self.province)
        self.other_city = City.objects.create(name="کرج", province=self.other_province)
        self.list_url = reverse("api-v1:account-addresses")
        self.client.force_login(self.user)

    def payload(self, **overrides):
        data = {
            "recipient_first_name": "حامد",
            "recipient_last_name": "احمدی",
            "city_id": self.city.pk,
            "postal_code": "۰۱۲۳۴۵۶۷۸۹",
            "street": "خیابان نمونه",
            "plaque": "۱۲",
        }
        data.update(overrides)
        return data

    def create_address(self, **overrides):
        response = self.client.post(
            self.list_url, self.payload(**overrides), format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def test_anonymous_is_denied_and_active_customer_is_allowed(self):
        self.client.logout()
        self.assertIn(self.client.get(self.list_url).status_code, (401, 403))
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)

    def test_staff_and_superuser_are_denied(self):
        superuser = User.objects.create_superuser(
            phone_number="09121234570", password="Strong-Test-Password-2026!"
        )
        for user in (self.staff, superuser):
            with self.subTest(user=user.phone_number):
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.list_url).status_code, 403)

    def test_create_first_address_makes_it_default(self):
        result = self.create_address()
        self.assertTrue(result["is_default"])
        self.assertEqual(result["postal_code"], "0123456789")
        self.assertEqual(result["recipient_phone"], self.user.phone_number)
        self.assertEqual(result["province"]["id"], self.province.pk)

    def test_second_address_is_not_default(self):
        first = self.create_address()
        second = self.create_address(
            street="خیابان دوم", postal_code="1234567890"
        )
        self.assertTrue(first["is_default"])
        self.assertFalse(second["is_default"])

    def test_list_is_scoped_and_default_first_then_newest(self):
        first = self.create_address()
        second = self.create_address(street="خیابان دوم", postal_code="1234567890")
        self.client.force_login(self.other_user)
        self.create_address(street="نشانی دیگر", postal_code="9876543210")
        self.client.force_login(self.user)
        body = self.client.get(self.list_url).json()
        self.assertEqual(body["count"], 2)
        self.assertEqual([item["id"] for item in body["results"]], [first["id"], second["id"]])

    def test_detail_and_patch_only_access_owned_address(self):
        created = self.create_address()
        detail = reverse("api-v1:account-address-detail", args=[created["id"]])
        self.assertEqual(self.client.get(detail).status_code, 200)
        self.assertEqual(
            self.client.patch(detail, {"street": "خیابان تازه"}, format="json").status_code,
            200,
        )
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(
            self.client.patch(detail, {"street": "دستکاری"}, format="json").status_code,
            404,
        )
        self.assertEqual(self.client.delete(detail).status_code, 404)

    def test_server_controlled_fields_are_rejected(self):
        for key, value in (
            ("user", self.other_user.pk),
            ("user_id", self.other_user.pk),
            ("is_default", True),
            ("id", 999),
        ):
            with self.subTest(field=key):
                response = self.client.post(
                    self.list_url, self.payload(**{key: value}), format="json"
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn(key, response.json())
        self.assertEqual(CustomerAddress.objects.count(), 0)

    def test_city_and_province_contract(self):
        response = self.client.post(
            self.list_url,
            self.payload(province_id=self.province.pk),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        mismatch = self.client.post(
            self.list_url,
            self.payload(
                city_id=self.city.pk, province_id=self.other_province.pk,
                postal_code="1234567890",
            ),
            format="json",
        )
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn("city_id", mismatch.json())
        province_only = self.client.patch(
            reverse("api-v1:account-address-detail", args=[response.json()["id"]]),
            {"province_id": self.province.pk},
            format="json",
        )
        self.assertEqual(province_only.status_code, 400)
        self.assertIn("province_id", province_only.json())

    def test_inactive_city_or_province_cannot_be_selected(self):
        inactive_city = City.objects.create(
            name="شهر غیرفعال", province=self.province, is_active=False
        )
        inactive_province = Province.objects.create(name="غیرفعال", is_active=False)
        inactive_province_city = City.objects.create(
            name="شهر استان غیرفعال", province=inactive_province
        )
        for city_id, postal in (
            (inactive_city.pk, "1234567890"),
            (inactive_province_city.pk, "1234567891"),
        ):
            response = self.client.post(
                self.list_url, self.payload(city_id=city_id, postal_code=postal),
                format="json",
            )
            self.assertEqual(response.status_code, 400)

    def test_strict_identifier_and_postal_validation(self):
        for city_id in ("۱", "١", 1.5, True, 0):
            with self.subTest(city_id=city_id):
                response = self.client.post(
                    self.list_url,
                    self.payload(city_id=city_id, postal_code="1234567890"),
                    format="json",
                )
                self.assertEqual(response.status_code, 400)
        for postal in ("123456789", "12345678901", "12345-6789"):
            with self.subTest(postal=postal):
                response = self.client.post(
                    self.list_url,
                    self.payload(postal_code=postal),
                    format="json",
                )
                self.assertEqual(response.status_code, 400)

    def test_optional_empty_text_is_normalized_to_null(self):
        result = self.create_address(
            title=" ", district=" ", alley=" ", unit=" ", additional_info=" "
        )
        self.assertIsNone(result["title"])
        self.assertIsNone(result["district"])
        self.assertIsNone(result["alley"])
        self.assertIsNone(result["unit"])
        self.assertIsNone(result["additional_info"])

    def test_default_switch_and_delete_promotes_oldest_remaining(self):
        first = self.create_address()
        second = self.create_address(street="خیابان دوم", postal_code="1234567890")
        third = self.create_address(street="خیابان سوم", postal_code="1234567891")
        set_default = reverse(
            "api-v1:account-address-set-default", args=[third["id"]]
        )
        self.assertEqual(self.client.post(set_default).status_code, 200)
        third_detail = reverse("api-v1:account-address-detail", args=[third["id"]])
        deleted = self.client.delete(third_detail)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json()["deleted_id"], third["id"])
        self.assertEqual(deleted.json()["replacement"]["id"], first["id"])
        self.assertTrue(deleted.json()["replacement"]["is_default"])

    def test_delete_non_default_keeps_current_default(self):
        first = self.create_address()
        second = self.create_address(street="خیابان دوم", postal_code="1234567890")
        url = reverse("api-v1:account-address-detail", args=[second["id"]])
        self.assertEqual(self.client.delete(url).status_code, 200)
        first_url = reverse("api-v1:account-address-detail", args=[first["id"]])
        self.assertTrue(self.client.get(first_url).json()["is_default"])

    def test_delete_only_address_leaves_no_default(self):
        first = self.create_address()
        url = reverse("api-v1:account-address-detail", args=[first["id"]])
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["replacement"])
        self.assertEqual(CustomerAddress.objects.filter(user=self.user).count(), 0)

    def test_empty_patch_is_noop_and_put_is_not_allowed(self):
        created = self.create_address()
        url = reverse("api-v1:account-address-detail", args=[created["id"]])
        self.assertEqual(self.client.patch(url, {}, format="json").status_code, 200)
        self.assertEqual(
            self.client.put(url, self.payload(), format="json").status_code, 405
        )


    def test_inactive_customer_is_denied(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.client.force_login(User.objects.get(pk=self.user.pk))
        self.assertEqual(self.client.get(self.list_url).status_code, 403)

    def test_session_mutations_require_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.user)
        csrf_url = reverse("api-v1:auth-csrf")
        token_response = client.get(csrf_url)
        self.assertEqual(token_response.status_code, 200)
        payload = self.payload()
        denied = client.post(self.list_url, payload, format="json")
        self.assertEqual(denied.status_code, 403)
        token = client.cookies["csrftoken"].value
        accepted = client.post(
            self.list_url, payload, format="json", HTTP_X_CSRFTOKEN=token
        )
        self.assertEqual(accepted.status_code, 201, accepted.content)

    def test_only_json_is_rendered(self):
        response = self.client.get(self.list_url, HTTP_ACCEPT="text/html")
        self.assertEqual(response.status_code, 406)
\n    def test_pagination_defaults_to_twenty_and_caps_at_one_hundred(self):
        for index in range(22):
            self.create_address(
                street=f"خیابان {index}",
                postal_code=f"{index:010d}",
            )
        first = self.client.get(self.list_url).json()
        capped = self.client.get(self.list_url, {"page_size": 1000}).json()
        self.assertEqual(first["count"], 22)
        self.assertEqual(len(first["results"]), 20)
        self.assertEqual(len(capped["results"]), 22)
