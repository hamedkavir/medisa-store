"""Tests for the public, read-only geographic APIs."""

import uuid

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.settings import api_settings
from rest_framework.test import APIClient

from accounts.models import User
from locations.models import City, Province
from locations.views import CityListView, ProvinceListView


class PublicLocationApiTestCase(TestCase):
    def setUp(self):
        # DRF throttle history lives in the cache. Give every test a private
        # in-memory cache so throttle state cannot leak between tests, and the
        # project's real cache is neither read nor cleared.
        self.enterContext(
            self.settings(
                CACHES={
                    "default": {
                        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                        "LOCATION": f"medisa-public-location-api-tests-{uuid.uuid4()}",
                    }
                }
            )
        )
        self.client = APIClient()
        self.provinces_url = reverse("api-v1:locations-provinces")
        self.cities_url = reverse("api-v1:locations-cities")

    def make_province(self, name, **fields):
        return Province.objects.create(name=name, **fields)

    def make_city(self, name, province, **fields):
        return City.objects.create(name=name, province=province, **fields)


class PublicProvinceApiTests(PublicLocationApiTestCase):
    def test_view_explicitly_overrides_the_global_permission(self):
        self.assertEqual(ProvinceListView.permission_classes, (AllowAny,))

    def test_anonymous_user_can_list_provinces_with_standard_pagination(self):
        province = self.make_province("Alpha")

        response = self.client.get(self.provinces_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(set(body), {"count", "next", "previous", "results"})
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["results"], [{"id": province.pk, "name": "Alpha"}])

    def test_only_id_and_name_are_exposed(self):
        self.make_province("Alpha")

        result = self.client.get(self.provinces_url).json()["results"][0]

        self.assertEqual(set(result), {"id", "name"})

    def test_inactive_provinces_are_excluded(self):
        active = self.make_province("Alpha")
        self.make_province("Beta", is_active=False)

        results = self.client.get(self.provinces_url).json()["results"]

        self.assertEqual([item["id"] for item in results], [active.pk])

    def test_ordering_is_by_name(self):
        for name in ("Gamma", "Alpha", "Beta"):
            self.make_province(name)

        results = self.client.get(self.provinces_url).json()["results"]

        self.assertEqual(
            [item["name"] for item in results], ["Alpha", "Beta", "Gamma"]
        )

    def test_pagination_defaults_to_twenty_and_honors_page_size(self):
        Province.objects.bulk_create(
            [Province(name=f"Province {index:03d}") for index in range(25)]
        )

        first = self.client.get(self.provinces_url).json()
        second = self.client.get(self.provinces_url, {"page": 2}).json()
        everything = self.client.get(self.provinces_url, {"page_size": 100}).json()

        self.assertEqual(first["count"], 25)
        self.assertEqual(len(first["results"]), 20)
        self.assertIsNotNone(first["next"])
        self.assertEqual(len(second["results"]), 5)
        self.assertIsNone(second["next"])
        self.assertEqual(len(everything["results"]), 25)
        self.assertEqual(
            [item["id"] for item in first["results"] + second["results"]],
            [item["id"] for item in everything["results"]],
        )

    def test_customer_and_staff_sessions_can_also_read(self):
        customer = User.objects.create_user(phone_number="09121234567")
        staff = User.objects.create_user(phone_number="09351234567", is_staff=True)
        for user in (customer, staff):
            with self.subTest(user=user.phone_number):
                self.client.force_login(user)
                response = self.client.get(self.provinces_url)
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_write_methods_are_not_allowed(self):
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    self.provinces_url, {}, format="json"
                )
                self.assertEqual(
                    response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
                )

    def test_only_json_is_served(self):
        response = self.client.get(self.provinces_url, HTTP_ACCEPT="text/html")

        self.assertEqual(response.status_code, status.HTTP_406_NOT_ACCEPTABLE)

    def test_anonymous_throttle_still_applies_inside_the_isolated_cache(self):
        limit = int(api_settings.DEFAULT_THROTTLE_RATES["anon"].split("/")[0])

        for _ in range(limit):
            response = self.client.get(self.provinces_url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        throttled = self.client.get(self.provinces_url)
        self.assertEqual(throttled.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class PublicCityApiTests(PublicLocationApiTestCase):
    def setUp(self):
        super().setUp()
        self.province = self.make_province("Alpha")
        self.other_province = self.make_province("Beta")

    def test_view_explicitly_overrides_the_global_permission(self):
        self.assertEqual(CityListView.permission_classes, (AllowAny,))

    def test_anonymous_user_can_list_cities_with_province_id(self):
        city = self.make_city("City One", self.province)

        response = self.client.get(self.cities_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        body = response.json()
        self.assertEqual(set(body), {"count", "next", "previous", "results"})
        self.assertEqual(
            body["results"],
            [{"id": city.pk, "name": "City One", "province_id": self.province.pk}],
        )
        self.assertEqual(set(body["results"][0]), {"id", "name", "province_id"})

    def test_inactive_cities_are_excluded(self):
        active = self.make_city("City One", self.province)
        self.make_city("City Two", self.province, is_active=False)

        results = self.client.get(self.cities_url).json()["results"]

        self.assertEqual([item["id"] for item in results], [active.pk])

    def test_cities_of_inactive_provinces_are_excluded(self):
        inactive_province = self.make_province("Gamma", is_active=False)
        visible = self.make_city("City One", self.province)
        hidden = self.make_city("City Two", inactive_province)

        everything = self.client.get(self.cities_url).json()["results"]
        filtered = self.client.get(
            self.cities_url, {"province_id": inactive_province.pk}
        ).json()

        self.assertEqual([item["id"] for item in everything], [visible.pk])
        self.assertNotIn(hidden.pk, [item["id"] for item in everything])
        self.assertEqual(filtered["count"], 0)
        self.assertEqual(filtered["results"], [])

    def test_filtering_by_province_returns_only_its_cities(self):
        first = self.make_city("City One", self.province)
        self.make_city("City Two", self.other_province)

        body = self.client.get(
            self.cities_url, {"province_id": self.province.pk}
        ).json()

        self.assertEqual([item["id"] for item in body["results"]], [first.pk])
        self.assertEqual(
            {item["province_id"] for item in body["results"]}, {self.province.pk}
        )

    def test_unknown_but_well_formed_province_id_returns_an_empty_page(self):
        self.make_city("City One", self.province)

        for value in ("999999", "9223372036854775807"):
            with self.subTest(value=value):
                response = self.client.get(self.cities_url, {"province_id": value})
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.json()["results"], [])

    def test_malformed_province_id_returns_400_with_field_error(self):
        malformed = (
            "",
            "abc",
            "-1",
            "0",
            "1.5",
            "1e3",
            "1 2",
            "۱",  # Persian digit
            "١",  # Arabic-Indic digit
            "9223372036854775808",  # one above bigint
            "99999999999999999999",
        )
        for value in malformed:
            with self.subTest(value=value):
                response = self.client.get(self.cities_url, {"province_id": value})
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("province_id", response.json())

    def test_repeated_province_id_parameter_returns_400(self):
        response = self.client.get(
            f"{self.cities_url}?province_id={self.province.pk}"
            f"&province_id={self.other_province.pk}"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("province_id", response.json())

    def test_ordering_is_by_name_then_id(self):
        for name in ("Gamma", "Alpha", "Beta"):
            self.make_city(name, self.province)
        first_duplicate = self.make_city("Delta", self.province)
        second_duplicate = self.make_city("Delta", self.province)

        results = self.client.get(self.cities_url).json()["results"]

        self.assertEqual(
            [item["name"] for item in results],
            ["Alpha", "Beta", "Delta", "Delta", "Gamma"],
        )
        delta_ids = [item["id"] for item in results if item["name"] == "Delta"]
        self.assertEqual(delta_ids, [first_duplicate.pk, second_duplicate.pk])

    def test_pagination_defaults_to_twenty_and_caps_page_size(self):
        City.objects.bulk_create(
            [
                City(name=f"City {index:03d}", province=self.province)
                for index in range(105)
            ]
        )

        first = self.client.get(self.cities_url).json()
        capped = self.client.get(self.cities_url, {"page_size": 1000}).json()
        last_page = self.client.get(
            self.cities_url, {"page_size": 100, "page": 2}
        ).json()
        missing_page = self.client.get(self.cities_url, {"page": 99})

        self.assertEqual(first["count"], 105)
        self.assertEqual(len(first["results"]), 20)
        self.assertEqual(len(capped["results"]), 100)
        self.assertEqual(len(last_page["results"]), 5)
        self.assertEqual(missing_page.status_code, status.HTTP_404_NOT_FOUND)

    def test_customer_and_staff_sessions_can_also_read(self):
        customer = User.objects.create_user(phone_number="09121234567")
        staff = User.objects.create_user(phone_number="09351234567", is_staff=True)
        for user in (customer, staff):
            with self.subTest(user=user.phone_number):
                self.client.force_login(user)
                response = self.client.get(self.cities_url)
                self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_write_methods_are_not_allowed(self):
        for method in ("post", "put", "patch", "delete"):
            with self.subTest(method=method):
                response = getattr(self.client, method)(
                    self.cities_url, {}, format="json"
                )
                self.assertEqual(
                    response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
                )

    def test_only_json_is_served(self):
        response = self.client.get(self.cities_url, HTTP_ACCEPT="text/html")

        self.assertEqual(response.status_code, status.HTTP_406_NOT_ACCEPTABLE)
