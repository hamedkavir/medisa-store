
from datetime import date
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.db.models.query import QuerySet
from django.test import override_settings

from locations.geographic_source import (
    APPROVED_SOURCE_SHA256,
    EXPECTED_INDEPENDENT_CITIES,
    EXPECTED_PROVINCES,
)
from locations.models import (
    City,
    CitySourceRecord,
    GeographicDataRelease,
    Province,
    ProvinceSourceRecord,
)


def make_source():
    provinces = [
        SimpleNamespace(
            source_id=f"province-{i}",
            code=f"{i:03}",
            name=f"استان آزمایشی {i}",
        )
        for i in range(EXPECTED_PROVINCES)
    ]

    cities = [
        SimpleNamespace(
            source_id=f"city-{i}",
            code=f"{i:05}",
            name=f"شهر آزمایشی {i}",
            province_source_id=f"province-{i % EXPECTED_PROVINCES}",
        )
        for i in range(EXPECTED_INDEPENDENT_CITIES)
    ]

    return SimpleNamespace(
        release_year=1404,
        sha256=APPROVED_SOURCE_SHA256,
        provinces=provinces,
        cities=cities,
        total_rows=105475,
        division_counts={
            0: 1, 1: 31, 2: 484, 3: 1193,
            4: 2777, 5: 1481, 6: 99317, 7: 191,
        },
    )


def make_clean_comparison(source):
    return {
        "baseline_release": None,
        "additions": {
            "provinces": [
                {"source_id": item.source_id}
                for item in source.provinces
            ],
            "cities": [
                {"source_id": item.source_id}
                for item in source.cities
            ],
        },
        "changed_requires_human_review": {
            "provinces": [],
            "cities": [],
        },
        "removed_source_records_requires_review": {
            "provinces": [],
            "cities": [],
        },
        "ambiguous_identity_requires_human_review": {
            "provinces": [],
            "cities": [],
        },
        "unmapped_existing_requires_human_review": {
            "provinces": [],
            "cities": [],
        },
        "unchanged": {
            "provinces": [],
            "cities": [],
        },
    }


class GeographicImportCommandTests(TestCase):
    command_args = [
        "--retrieval-date=2026-12-04",
        "--attribution=Approved source dataset",
        "--confirm-import-1404",
    ]

    def run_import(self, extra_args=None):
        output = StringIO()
        args = list(self.command_args)
        if extra_args:
            args.extend(extra_args)

        call_command(
            "import_geographic_data",
            *args,
            stdout=output,
        )
        return output.getvalue()

    def setUp(self):
        self.source = make_source()
        self.comparison = make_clean_comparison(self.source)

        self.parser_patcher = patch(
            "locations.management.commands.import_geographic_data.parse_geographic_source",
            return_value=self.source,
        )
        self.compare_patcher = patch(
            "locations.management.commands.import_geographic_data.compare_source_to_database",
            return_value=self.comparison,
        )

        self.parser_patcher.start()
        self.compare_patcher.start()

        self.addCleanup(self.parser_patcher.stop)
        self.addCleanup(self.compare_patcher.stop)

    def test_import_requires_explicit_confirmation(self):
        with self.assertRaises(CommandError):
            call_command(
                "import_geographic_data",
                "--retrieval-date=2026-12-04",
                "--attribution=test",
            )

        self.assertEqual(GeographicDataRelease.objects.count(), 0)
        self.assertEqual(Province.objects.count(), 0)

    def test_successful_import_creates_complete_dataset(self):
        output = self.run_import()

        self.assertEqual(Province.objects.count(), EXPECTED_PROVINCES)
        self.assertEqual(City.objects.count(), EXPECTED_INDEPENDENT_CITIES)

        self.assertEqual(
            ProvinceSourceRecord.objects.count(),
            EXPECTED_PROVINCES,
        )
        self.assertEqual(
            CitySourceRecord.objects.count(),
            EXPECTED_INDEPENDENT_CITIES,
        )

        release = GeographicDataRelease.objects.get(release_year=1404)

        self.assertEqual(
            release.lifecycle_state,
            GeographicDataRelease.LifecycleState.APPLIED,
        )
        self.assertEqual(
            release.validation_state,
            GeographicDataRelease.ValidationState.PASSED,
        )
        self.assertEqual(release.retrieval_date, date(2026, 12, 4))
        self.assertIn('"status": "applied"', output)

        first_city = City.objects.order_by("pk").first()
        self.assertIsNotNone(first_city.province_id)

    def test_second_import_is_rejected(self):
        self.run_import()

        with self.assertRaises(CommandError):
            self.run_import()

        self.assertEqual(GeographicDataRelease.objects.count(), 1)
        self.assertEqual(Province.objects.count(), EXPECTED_PROVINCES)
        self.assertEqual(City.objects.count(), EXPECTED_INDEPENDENT_CITIES)

    def test_unexpected_comparison_is_rejected_without_writes(self):
        invalid_comparison = make_clean_comparison(self.source)
        invalid_comparison["changed_requires_human_review"]["cities"] = [
            {"source_id": "unexpected"}
        ]

        with patch(
            "locations.management.commands.import_geographic_data.compare_source_to_database",
            return_value=invalid_comparison,
        ):
            with self.assertRaises(CommandError):
                self.run_import()

        self.assertEqual(GeographicDataRelease.objects.count(), 0)
        self.assertEqual(Province.objects.count(), 0)
        self.assertEqual(City.objects.count(), 0)

    def test_non_iso_retrieval_date_is_rejected(self):
        for invalid_date in ("20261204", "2026-2-4"):
            with self.subTest(value=invalid_date):
                with self.assertRaises(CommandError):
                    self.run_import(
                        [f"--retrieval-date={invalid_date}"]
                    )

        self.assertEqual(GeographicDataRelease.objects.count(), 0)

    def test_invalid_calendar_date_is_rejected(self):
        with self.assertRaises(CommandError):
            self.run_import(["--retrieval-date=2026-02-30"])

        self.assertEqual(GeographicDataRelease.objects.count(), 0)

    def test_empty_attribution_is_rejected(self):
        with self.assertRaises(CommandError):
            self.run_import(["--attribution=   "])

        self.assertEqual(GeographicDataRelease.objects.count(), 0)

    def test_non_postgresql_database_is_rejected(self):
        with override_settings(MEDISA_TEST_MODE=True):
            with self.assertRaises(CommandError):
                with patch(
                    "locations.management.commands.import_geographic_data.settings.DATABASES",
                    {
                        "default": {
                            "ENGINE": "django.db.backends.sqlite3",
                            "HOST": "127.0.0.1",
                            "NAME": "test_medisa_db",
                        }
                    },
                ):
                    self.run_import()

    def test_remote_database_host_is_rejected(self):
        with override_settings(MEDISA_TEST_MODE=True):
            with patch(
                "locations.management.commands.import_geographic_data.settings.DATABASES",
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "HOST": "192.168.1.10",
                        "NAME": "test_medisa_db",
                    }
                },
            ):
                with self.assertRaises(CommandError):
                    self.run_import()

    def test_test_mode_cannot_target_production_database(self):
        with override_settings(MEDISA_TEST_MODE=True):
            with patch(
                "locations.management.commands.import_geographic_data.settings.DATABASES",
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "HOST": "127.0.0.1",
                        "NAME": "medisa_db",
                    }
                },
            ):
                with self.assertRaises(CommandError):
                    self.run_import()

    def test_production_mode_cannot_target_test_database(self):
        with override_settings(MEDISA_TEST_MODE=False):
            with patch(
                "locations.management.commands.import_geographic_data.settings.DATABASES",
                {
                    "default": {
                        "ENGINE": "django.db.backends.postgresql",
                        "HOST": "127.0.0.1",
                        "NAME": "test_medisa_db",
                    }
                },
            ):
                with self.assertRaises(CommandError):
                    self.run_import()

    def test_database_failure_rolls_back_everything(self):
        original_bulk_create = QuerySet.bulk_create

        def failing_bulk_create(queryset, *args, **kwargs):
            if queryset.model is CitySourceRecord:
                raise RuntimeError("Simulated database failure")

            return original_bulk_create(queryset, *args, **kwargs)

        with patch.object(
            QuerySet,
            "bulk_create",
            new=failing_bulk_create,
        ):
            with self.assertRaises(CommandError):
                self.run_import()

        self.assertEqual(GeographicDataRelease.objects.count(), 0)
        self.assertEqual(Province.objects.count(), 0)
        self.assertEqual(City.objects.count(), 0)
        self.assertEqual(ProvinceSourceRecord.objects.count(), 0)
        self.assertEqual(CitySourceRecord.objects.count(), 0)
