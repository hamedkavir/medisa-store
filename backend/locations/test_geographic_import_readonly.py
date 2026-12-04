
"""Tests for the PostgreSQL READ ONLY geographic comparison command."""

import json
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TransactionTestCase, override_settings

from locations.models import Province


class ReadOnlyGeographicImportCommandTests(TransactionTestCase):

    def make_source(self):
        return type(
            "ParsedSource",
            (),
            {
                "release_year": 1404,
                "sha256": (
                    "e91f31a9f0882e4e212efe138d2bd0c2518c1d63"
                    "b51abd27399bf344e5db6269"
                ),
                "total_rows": 105475,
                "division_counts": {
                    0: 1, 1: 31, 2: 484, 3: 1193, 5: 1481, 7: 191
                },
                "provinces": [object()] * 31,
                "cities": [object()] * 1481,
            },
        )()

    def test_command_reports_successful_comparison(self):
        source = self.make_source()
        output = StringIO()

        with (
            patch(
                "locations.management.commands."
                "dry_run_geographic_import_readonly."
                "parse_geographic_source",
                return_value=source,
            ),
            patch(
                "locations.management.commands."
                "dry_run_geographic_import_readonly."
                "compare_source_to_database",
                return_value={"additions": {"provinces": [], "cities": []}},
            ) as compare,
        ):
            call_command(
                "dry_run_geographic_import_readonly",
                source="unused-test-source.csv",
                stdout=output,
                skip_checks=True,
            )

        compare.assert_called_once_with(source, using="default")

        report = json.loads(output.getvalue())
        self.assertIn("read-only PostgreSQL transaction", report["mode"])
        self.assertEqual(report["extracted_provinces"], 31)
        self.assertEqual(report["extracted_independent_cities"], 1481)

    def test_transaction_rejects_write_attempt(self):
        source = self.make_source()
        before_count = Province.objects.count()

        def attempt_write(_source, *, using):
            Province.objects.using(using).create(
                name="این رکورد نباید ایجاد شود"
            )
            return {}

        with (
            patch(
                "locations.management.commands."
                "dry_run_geographic_import_readonly."
                "parse_geographic_source",
                return_value=source,
            ),
            patch(
                "locations.management.commands."
                "dry_run_geographic_import_readonly."
                "compare_source_to_database",
                side_effect=attempt_write,
            ),
        ):
            with self.assertRaises(CommandError):
                call_command(
                    "dry_run_geographic_import_readonly",
                    source="unused-test-source.csv",
                    stdout=StringIO(),
                    skip_checks=True,
                )

        self.assertEqual(Province.objects.count(), before_count)

    def test_rejects_non_postgresql_database(self):
        from locations.management.commands.dry_run_geographic_import_readonly import (
            validate_readonly_target,
        )

        with self.assertRaises(CommandError):
            validate_readonly_target({
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": ":memory:",
                "HOST": "",
            })

    @override_settings(MEDISA_TEST_MODE=True)
    def test_test_mode_rejects_primary_database(self):
        from locations.management.commands.dry_run_geographic_import_readonly import (
            validate_readonly_target,
        )

        with self.assertRaises(CommandError):
            validate_readonly_target({
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "medisa_db",
                "HOST": "127.0.0.1",
            })

    @override_settings(MEDISA_TEST_MODE=False)
    def test_production_mode_rejects_test_database(self):
        from locations.management.commands.dry_run_geographic_import_readonly import (
            validate_readonly_target,
        )

        with self.assertRaises(CommandError):
            validate_readonly_target({
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "test_medisa_db",
                "HOST": "127.0.0.1",
            })

    def test_rejects_remote_postgresql_host(self):
        from locations.management.commands.dry_run_geographic_import_readonly import (
            validate_readonly_target,
        )

        with self.assertRaises(CommandError):
            validate_readonly_target({
                "ENGINE": "django.db.backends.postgresql",
                "NAME": "test_medisa_db",
                "HOST": "db.example.invalid",
            })
