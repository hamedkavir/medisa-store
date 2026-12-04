"""Validate the approved source file and compare it without database writes."""

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction

from locations.geographic_source import (
    APPROVED_SOURCE_URL,
    EXPECTED_DIVISION_COUNTS,
    GeographicSourceValidationError,
    compare_source_to_database,
    parse_geographic_source,
)


class Command(BaseCommand):
    help = (
        "Read and validate the approved geographic CSV, then print a database "
        "comparison report. DRY-RUN ONLY: this command never writes records."
    )

    def add_arguments(self, parser):
        default_source = Path(settings.BASE_DIR) / "data" / "1404" / "iran.csv"
        parser.add_argument(
            "--source",
            default=str(default_source),
            help="CSV source path (default: backend/data/1404/iran.csv).",
        )

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.WARNING(
                "DRY-RUN ONLY — source validation and database reads; no database writes."
            )
        )
        database = settings.DATABASES.get("default", {})
        if (
            database.get("ENGINE") != "django.db.backends.postgresql"
            or database.get("NAME") != "test_medisa_db"
            or database.get("HOST") not in {"127.0.0.1", "localhost"}
            or not getattr(settings, "MEDISA_TEST_MODE", False)
        ):
            raise CommandError(
                "Refusing database comparison unless isolated test settings "
                "target local PostgreSQL test_medisa_db. "
                "Use --settings=config.isolated_test_settings."
            )

        source_path = Path(options["source"])
        try:
            source = parse_geographic_source(source_path)
        except GeographicSourceValidationError as error:
            raise CommandError(
                "Source validation failed; database comparison was not attempted.\n"
                f"{error}"
            ) from None

        try:
            with transaction.atomic(using="default"):
                # Must be the first SQL statement in this transaction.
                with connections["default"].cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")

                comparison = compare_source_to_database(
                    source,
                    using="default",
                )
        except Exception as error:
            # Do not echo backend credentials, SQL, or database error details.
            raise CommandError(
                f"Read-only database comparison failed "
                f"({type(error).__name__}); no writes were attempted."
            ) from None

        report = {
            "mode": "read-only dry-run; no records were written",
            "approved_source_url": APPROVED_SOURCE_URL,
            "source_file": str(source_path),
            "release_year": source.release_year,
            "sha256": source.sha256,
            "total_data_rows": source.total_rows,
            "division_type_counts": {
                str(key): source.division_counts.get(key, 0)
                for key in sorted(EXPECTED_DIVISION_COUNTS)
            },
            "extracted_provinces": len(source.provinces),
            "extracted_independent_cities": len(source.cities),
            "comparison": comparison,
        }
        self.stdout.write(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
