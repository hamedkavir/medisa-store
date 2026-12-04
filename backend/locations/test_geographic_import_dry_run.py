
"""Tests for the isolated PostgreSQL read-only geographic dry-run command."""

import json
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TransactionTestCase, override_settings

from locations.models import Province


class GeographicImportDryRunTests(TransactionTestCase):
    def make_source(self):
        return SimpleNamespace(
            release_year=1404,
            sha256="e91f31a9f0882e4e212efe138d2bd0c2518c1d63"
            "b51abd27399bf344e5db6269",
            total_rows=105475,
            division_counts={
                0: 1, 1: 31, 2: 484, 3: 1193,
                4: 2777, 5: 1481, 6: 99317, 7: 191,
            },
            provinces=[object()] * 31,
            cities=[object()] * 1481,
        )

    def run_dry_run(self, compare_side_effect=None):
        source = self.make_source()
        output = StringIO()

        with (
            patch(
                "locations.management.commands."
                "dry_run_geographic_import."
                "parse_geographic_source",
                return_value=source,
            ),
            patch(
                "locations.management.commands."
                "dry_run_geographic_import."
                "compare_source_to_database",
                return_value={"additions": {"provinces": [], "cities": []}},
                side_effect=compare_side_effect,
            ) if compare_side_effect else patch(
                "locations.management.commands."
                "dry_run_geographic_import."
                "compare_source_to_database",
                return_value={"additions": {"provinces": [], "cities": []}},
            ),
        ):
            call_command(
                "dry_run_geographic_import",
                source="unused-test-source.csv",
                stdout=output,
                skip_checks=True,
            )

        return source, output.getvalue()

    def test_command_reports_successful_comparison(self):
        source, output = self.run_dry_run()

        report = json.loads(output[output.index("{"):])

        self.assertIn("read-only dry-run", report["mode"])
        self.assertEqual(report["release_year"], 1404)
        self.assertEqual(report["sha256"], source.sha256)
        self.assertEqual(report["extracted_provinces"], 31)
        self.assertEqual(report["extracted_independent_cities"], 1481)

    def test_transaction_rejects_write_attempt(self):
        before_count = Province.objects.count()

        def attempt_write(_source, *, using):
            Province.objects.using(using).create(
                name="این رکورد نباید ایجاد شود"
            )
            return {}

        with self.assertRaises(CommandError):
            self.run_dry_run(compare_side_effect=attempt_write)

        self.assertEqual(Province.objects.count(), before_count)

    def test_rejects_non_postgresql_database(self):
        database = {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
            "HOST": "",
        }

        with (
            override_settings(
                MEDISA_TEST_MODE=True,
                DATABASES={"default": database},
            ),
            self.assertRaises(CommandError),
        ):
            call_command(
                "dry_run_geographic_import",
                skip_checks=True,
            )

    def test_rejects_primary_database(self):
        database = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "medisa_db",
            "HOST": "127.0.0.1",
        }

        with (
            override_settings(
                MEDISA_TEST_MODE=True,
                DATABASES={"default": database},
            ),
            self.assertRaises(CommandError),
        ):
            call_command(
                "dry_run_geographic_import",
                skip_checks=True,
            )

    def test_rejects_remote_postgresql_host(self):
        database = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "test_medisa_db",
            "HOST": "db.example.invalid",
        }

        with (
            override_settings(
                MEDISA_TEST_MODE=True,
                DATABASES={"default": database},
            ),
            self.assertRaises(CommandError),
        ):
            call_command(
                "dry_run_geographic_import",
                skip_checks=True,
            )
