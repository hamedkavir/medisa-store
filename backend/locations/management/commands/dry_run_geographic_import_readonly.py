
"""Explicit PostgreSQL read-only comparison against the configured MEDISA database."""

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


LOCAL_DATABASE_HOSTS = {"127.0.0.1", "localhost"}
TEST_DATABASE_NAME = "test_medisa_db"
PRODUCTION_DATABASE_NAME = "medisa_db"


def validate_readonly_target(database):
    """Allow only the expected local database for each settings mode."""
    if database.get("ENGINE") != "django.db.backends.postgresql":
        raise CommandError("Read-only comparison requires PostgreSQL.")

    if database.get("HOST") not in LOCAL_DATABASE_HOSTS:
        raise CommandError("Comparison is restricted to local PostgreSQL.")

    is_test_mode = bool(getattr(settings, "MEDISA_TEST_MODE", False))
    expected_name = (
        TEST_DATABASE_NAME if is_test_mode else PRODUCTION_DATABASE_NAME
    )

    if database.get("NAME") != expected_name:
        mode = "test" if is_test_mode else "production"
        raise CommandError(
            f"Refusing comparison: {mode} settings must target "
            f"{expected_name!r}."
        )


class Command(BaseCommand):
    help = (
        "Validate the geographic CSV and compare it inside a PostgreSQL "
        "READ ONLY transaction. Never imports or changes records."
    )

    def add_arguments(self, parser):
        default_source = Path(settings.BASE_DIR) / "data" / "1404" / "iran.csv"
        parser.add_argument(
            "--source",
            default=str(default_source),
            help="Path to the approved geographic CSV.",
        )

    def handle(self, *args, **options):
        database = settings.DATABASES.get("default", {})
        validate_readonly_target(database)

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
            diagnostic = getattr(error, "diag", None)
            detail = (
                getattr(diagnostic, "message_primary", None)
                or str(error)
            )
            sqlstate = getattr(error, "sqlstate", None) or getattr(
                error, "pgcode", None
            )

            raise CommandError(
                f"Read-only comparison failed ({type(error).__name__}); "
                f"SQLSTATE={sqlstate}; detail={detail}; "
                "no import was attempted."
            ) from None
        report = {
            "mode": "read-only PostgreSQL transaction; no records were written",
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

        self.stdout.write(
            json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)
        )
