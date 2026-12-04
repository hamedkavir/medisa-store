"""Tests for the public geographic reference-data API."""

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from locations.models import City, Province


class PublicLocationAPITests(TestCase):
    def setUp(self):
        self.cache_override = override_settings(
            CACHES={
                "default": {
                    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                    "LOCATION": f"locations-public-api-tests-{self._testMethodName}",
                }
            }
        )
        self.cache_override.enable()
        self.addCleanup(self.cache_override.disable)

        self.client = APIClient()
        self.active_province = Province.objects.create(name="استان فعال")
        self.other_province = Province.objects.create(name="استان دیگر")
        self.inactive_province = Province.objects.create(
            name="استان غیرفعال",
            is_active=False,
        )
        self.active_city = City.objects.create(
            name="شهر فعال",
            province=self.active_province,
        )
        City.objects.create(name="شهر دیگر", province=self.other_province)
        City.objects.create(
            name="شهر غیرفعال",
            province=self.active_province,
            is_active=False,
        )
        City.objects.create(
            name="شهر استان غیرفعال",
            province=self.inactive_province,
        )

    def test_provinces_endpoint_is_public_and_returns_only_active_provinces(self):
        response = self.client.get("/api/v1/locations/provinces/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        names = [item["name"] for item in response.data["results"]]
        self.assertEqual(names, ["استان دیگر", "استان فعال"])
        self.assertEqual(set(response.data["results"][0]), {"id", "name"})

    def test_cities_endpoint_is_public_and_excludes_inactive_records(self):
        response = self.client.get("/api/v1/locations/cities/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        names = [item["name"] for item in response.data["results"]]
        self.assertEqual(names, ["شهر دیگر", "شهر فعال"])
        self.assertEqual(
            response.data["results"][1]["province_id"],
            self.active_province.pk,
        )
        self.assertEqual(
            set(response.data["results"][1]),
            {"id", "name", "province_id"},
        )

    def test_cities_can_be_filtered_by_active_province_id(self):
        response = self.client.get(
            "/api/v1/locations/cities/",
            {"province_id": str(self.active_province.pk)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], self.active_city.pk)

    def test_valid_unknown_or_inactive_province_id_returns_empty_list(self):
        unknown_id = max(Province.objects.values_list("pk", flat=True)) + 100
        for province_id in (unknown_id, self.inactive_province.pk):
            with self.subTest(province_id=province_id):
                response = self.client.get(
                    "/api/v1/locations/cities/",
                    {"province_id": str(province_id)},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.data["count"], 0)
                self.assertEqual(response.data["results"], [])

    def test_malformed_province_id_returns_bad_request(self):
        for value in ("", "0", "-1", "+1", "1.0", "١", "1x", "9223372036854775808"):
            with self.subTest(value=value):
                response = self.client.get(
                    "/api/v1/locations/cities/",
                    {"province_id": value},
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("province_id", response.data)

    def test_city_list_supports_bounded_page_size(self):
        response = self.client.get(
            "/api/v1/locations/cities/",
            {"page_size": "1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(len(response.data["results"]), 1)

    def test_public_endpoint_obeys_anonymous_throttle(self):
        response = None
        for _ in range(61):
            response = self.client.get("/api/v1/locations/provinces/")
            if response.status_code == 429:
                break

        self.assertIsNotNone(response)
        self.assertEqual(response.status_code, 429)
