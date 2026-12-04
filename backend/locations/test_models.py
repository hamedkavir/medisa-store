"""Focused model and constraint tests for the locations foundation."""

from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from locations.models import (
    City,
    CitySourceRecord,
    GeographicDataRelease,
    Province,
    ProvinceSourceRecord,
)


class LocationsModelTests(TestCase):
    def setUp(self):
        self._release_counter = 0

    def make_release(self):
        self._release_counter += 1
        return GeographicDataRelease.objects.create(
            source_url="https://example.test/geography.csv",
            release_year=1404,
            retrieval_date=date(2026, 12, 4),
            sha256=f"{self._release_counter:064x}",
            source_counts={"provinces": 31, "cities": 1481},
            transformation_details={"version": "test"},
            attribution="Test fixture",
        )

    def assert_integrity_error(self, operation):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                operation()

    def test_province_name_is_unique(self):
        Province.objects.create(name="تهران")
        self.assert_integrity_error(lambda: Province.objects.create(name="تهران"))

    def test_same_city_name_is_allowed_within_province(self):
        province = Province.objects.create(name="کرمان")

        city_a = City.objects.create(name="علی آباد", province=province)
        city_b = City.objects.create(name="علی آباد", province=province)

        self.assertNotEqual(city_a.pk, city_b.pk)

    def test_same_city_name_is_allowed_in_different_provinces(self):
        province_a = Province.objects.create(name="استان الف")
        province_b = Province.objects.create(name="استان ب")

        city_a = City.objects.create(name="مرکزی", province=province_a)
        city_b = City.objects.create(name="مرکزی", province=province_b)

        self.assertNotEqual(city_a.pk, city_b.pk)

    def test_province_with_referencing_city_is_protected(self):
        province = Province.objects.create(name="تهران")
        City.objects.create(name="نمونه", province=province)

        with self.assertRaises(ProtectedError):
            province.delete()

    def test_source_identifiers_and_codes_are_preserved_as_strings(self):
        release = self.make_release()
        province = Province.objects.create(name="استان نمونه")
        city = City.objects.create(name="شهر نمونه", province=province)

        province_source = ProvinceSourceRecord.objects.create(
            release=release,
            source_id="00123",
            source_code="00",
            source_name="استان نمونه",
            province=province,
        )
        city_source = CitySourceRecord.objects.create(
            release=release,
            source_id="00456",
            source_code="1001",
            source_name="شهر نمونه",
            city=city,
        )

        province_source.refresh_from_db()
        city_source.refresh_from_db()
        self.assertEqual(province_source.source_id, "00123")
        self.assertEqual(province_source.source_code, "00")
        self.assertEqual(city_source.source_id, "00456")
        self.assertEqual(city_source.source_code, "1001")
        self.assertEqual(province_source.release_year, 1404)
        self.assertEqual(city_source.release_year, 1404)

    def test_confirmed_province_identity_can_be_reused_in_another_release(self):
        province = Province.objects.create(name="استان پایدار")
        city = City.objects.create(name="شهر پایدار", province=province)
        release_a = self.make_release()
        release_b = self.make_release()

        source_a = ProvinceSourceRecord.objects.create(
            release=release_a,
            source_id="001",
            source_code="01",
            source_name="استان پایدار",
            province=province,
        )
        source_b = ProvinceSourceRecord.objects.create(
            release=release_b,
            source_id="901",
            source_code="01",
            source_name="استان پایدار",
            province=province,
        )
        city_source_a = CitySourceRecord.objects.create(
            release=release_a,
            source_id="002",
            source_code="1001",
            source_name="شهر پایدار",
            city=city,
        )
        city_source_b = CitySourceRecord.objects.create(
            release=release_b,
            source_id="902",
            source_code="1001",
            source_name="شهر پایدار",
            city=city,
        )

        self.assertEqual(source_a.province_id, source_b.province_id)
        self.assertNotEqual(source_a.release_id, source_b.release_id)
        self.assertEqual(city_source_a.city_id, city_source_b.city_id)
        self.assertNotEqual(city_source_a.release_id, city_source_b.release_id)

    def test_province_source_id_is_unique_within_release(self):
        release = self.make_release()
        province_a = Province.objects.create(name="استان الف")
        province_b = Province.objects.create(name="استان ب")
        ProvinceSourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code="01",
            source_name="استان الف",
            province=province_a,
        )

        self.assert_integrity_error(
            lambda: ProvinceSourceRecord.objects.create(
                release=release,
                source_id="001",
                source_code="02",
                source_name="استان ب",
                province=province_b,
            )
        )

    def test_province_source_code_is_unique_within_release(self):
        release = self.make_release()
        province_a = Province.objects.create(name="استان الف")
        province_b = Province.objects.create(name="استان ب")
        ProvinceSourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code="01",
            source_name="استان الف",
            province=province_a,
        )

        self.assert_integrity_error(
            lambda: ProvinceSourceRecord.objects.create(
                release=release,
                source_id="002",
                source_code="01",
                source_name="استان ب",
                province=province_b,
            )
        )

    def test_city_source_record_is_unique_within_release(self):
        release = self.make_release()
        province = Province.objects.create(name="استان نمونه")
        city_a = City.objects.create(name="شهر الف", province=province)
        city_b = City.objects.create(name="شهر ب", province=province)
        CitySourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code="1001",
            source_name="شهر الف",
            city=city_a,
        )

        self.assert_integrity_error(
            lambda: CitySourceRecord.objects.create(
                release=release,
                source_id="001",
                source_code="1002",
                source_name="شهر ب",
                city=city_b,
            )
        )

    def test_city_source_code_and_internal_city_are_unique_within_release(self):
        release = self.make_release()
        province = Province.objects.create(name="استان نمونه")
        city_a = City.objects.create(name="شهر الف", province=province)
        city_b = City.objects.create(name="شهر ب", province=province)
        CitySourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code="1001",
            source_name="شهر الف",
            city=city_a,
        )

        self.assert_integrity_error(
            lambda: CitySourceRecord.objects.create(
                release=release,
                source_id="002",
                source_code="1001",
                source_name="شهر ب",
                city=city_b,
            )
        )
        self.assert_integrity_error(
            lambda: CitySourceRecord.objects.create(
                release=release,
                source_id="003",
                source_code="1003",
                source_name="شهر الف",
                city=city_a,
            )
        )

    def test_release_lifecycle_has_only_approved_states_and_requires_validation(self):
        self.assertEqual(
            set(GeographicDataRelease.LifecycleState.values),
            {"draft", "validated", "approved", "applied"},
        )
        release = self.make_release()
        self.assertEqual(release.lifecycle_state, GeographicDataRelease.LifecycleState.DRAFT)

        with self.assertRaises(ValidationError):
            release.transition_to(GeographicDataRelease.LifecycleState.APPROVED)
        self.assertEqual(release.lifecycle_state, GeographicDataRelease.LifecycleState.DRAFT)

        release.validation_state = GeographicDataRelease.ValidationState.PASSED
        release.save()
        release.transition_to(GeographicDataRelease.LifecycleState.VALIDATED)
        release.transition_to(GeographicDataRelease.LifecycleState.APPROVED)
        release.transition_to(GeographicDataRelease.LifecycleState.APPLIED)
        self.assertEqual(release.lifecycle_state, GeographicDataRelease.LifecycleState.APPLIED)

        with self.assertRaises(ValidationError):
            release.transition_to(GeographicDataRelease.LifecycleState.DRAFT)

    def test_release_model_rejects_invalid_lifecycle_and_validation_values(self):
        release = self.make_release()
        release.lifecycle_state = "published"
        with self.assertRaises(ValidationError):
            release.save()

    def test_release_lifecycle_cannot_be_bypassed_by_queryset_updates_or_bulk_create(self):
        release = self.make_release()
        with self.assertRaises(ValidationError):
            GeographicDataRelease.objects.filter(pk=release.pk).update(
                lifecycle_state=GeographicDataRelease.LifecycleState.APPROVED
            )
        release.lifecycle_state = GeographicDataRelease.LifecycleState.APPROVED

        with self.assertRaises(ValidationError):
            GeographicDataRelease.objects.bulk_update(
                [release],
                ["lifecycle_state"],
            )
        release.lifecycle_state = GeographicDataRelease.LifecycleState.APPROVED

        with self.assertRaises(ValidationError):
            release.save(update_fields=("lifecycle_state",))

        release.refresh_from_db()
        self.assertEqual(
            release.lifecycle_state,
            GeographicDataRelease.LifecycleState.DRAFT,
        )

        skipped_release = GeographicDataRelease(
            source_url="https://example.test/other-geography.csv",
            release_year=1404,
            retrieval_date=date(2026, 12, 4),
            sha256="f" * 64,
            source_counts={},
            transformation_details={},
            attribution="Test fixture",
            lifecycle_state=GeographicDataRelease.LifecycleState.APPROVED,
        )
        with self.assertRaises(ValidationError):
            GeographicDataRelease.objects.bulk_create([skipped_release])

        release.refresh_from_db()
        release.validation_state = "unchecked"
        with self.assertRaises(ValidationError):
            release.save()

    def test_release_rejects_invalid_hash_and_source_counts(self):
        release = GeographicDataRelease(
            source_url="https://example.test/geography.csv",
            release_year=1404,
            retrieval_date=date(2026, 12, 4),
            sha256="not-a-sha256",
            source_counts={"provinces": True},
            transformation_details={},
            attribution="Test fixture",
        )

        with self.assertRaises(ValidationError) as caught:
            release.full_clean()

        self.assertIn("sha256", caught.exception.message_dict)
        self.assertIn("source_counts", caught.exception.message_dict)
