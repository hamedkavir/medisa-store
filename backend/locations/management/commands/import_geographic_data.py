
"""Import the approved 1404 geographic reference dataset atomically."""

from datetime import date
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction

from locations.geographic_source import (
    APPROVED_SOURCE_SHA256,
    APPROVED_SOURCE_URL,
    EXPECTED_DIVISION_COUNTS,
    EXPECTED_INDEPENDENT_CITIES,
    EXPECTED_PROVINCES,
    GeographicSourceValidationError,
    compare_source_to_database,
    parse_geographic_source,
)
from locations.models import (
    City,
    CitySourceRecord,
    GeographicDataRelease,
    Province,
    ProvinceSourceRecord,
)


LOCAL_DATABASE_HOSTS = {"127.0.0.1", "localhost"}
TEST_DATABASE_NAME = "test_medisa_db"
PRODUCTION_DATABASE_NAME = "medisa_db"

ADVISORY_LOCK_NAMESPACE = 14042026
ADVISORY_LOCK_ID = 1


def validate_import_target(database):
    if database.get("ENGINE") != "django.db.backends.postgresql":
        raise CommandError("Geographic import requires PostgreSQL.")

    if database.get("HOST") not in LOCAL_DATABASE_HOSTS:
        raise CommandError("Geographic import is restricted to local PostgreSQL.")

    is_test_mode = bool(getattr(settings, "MEDISA_TEST_MODE", False))
    expected_name = TEST_DATABASE_NAME if is_test_mode else PRODUCTION_DATABASE_NAME

    if database.get("NAME") != expected_name:
        mode = "test" if is_test_mode else "production"
        raise CommandError(
            f"Refusing import: {mode} settings must target {expected_name!r}."
        )


def validate_initial_comparison(source, comparison):
    if comparison.get("baseline_release") is not None:
        raise CommandError(
            "An applied release already exists for this source year."
        )

    expected_province_ids = {item.source_id for item in source.provinces}
    expected_city_ids = {item.source_id for item in source.cities}

    additions = comparison.get("additions") or {}

    province_additions = additions.get("provinces", [])
    city_additions = additions.get("cities", [])

    if (
        len(province_additions) != EXPECTED_PROVINCES
        or {item.get("source_id") for item in province_additions}
        != expected_province_ids
        or len(city_additions) != EXPECTED_INDEPENDENT_CITIES
        or {item.get("source_id") for item in city_additions}
        != expected_city_ids
    ):
        raise CommandError(
            "Comparison differs from the approved initial import."
        )

    review_sections = (
        "changed_requires_human_review",
        "removed_source_records_requires_review",
        "ambiguous_identity_requires_human_review",
        "unmapped_existing_requires_human_review",
    )

    for section in review_sections:
        groups = comparison.get(section) or {}
        if any(groups.get(kind) for kind in ("provinces", "cities")):
            raise CommandError(
                f"Comparison requires human review: {section}."
            )

    unchanged = comparison.get("unchanged") or {}
    if any(unchanged.get(kind) for kind in ("provinces", "cities")):
        raise CommandError("Unexpected unchanged records in initial import.")


class Command(BaseCommand):
    help = "Atomically import the approved 1404 geographic dataset."

    def add_arguments(self, parser):
        default_source = Path(settings.BASE_DIR) / "data" / "1404" / "iran.csv"

        parser.add_argument("--source", default=str(default_source))
        parser.add_argument("--retrieval-date", required=True)
        parser.add_argument("--attribution", required=True)
        parser.add_argument(
            "--confirm-import-1404",
            action="store_true",
            help="Explicitly confirm importing the approved 1404 dataset.",
        )

    def handle(self, *args, **options):
        if not options["confirm_import_1404"]:
            raise CommandError(
                "Import not confirmed. Use --confirm-import-1404."
            )

        raw_retrieval_date = options["retrieval_date"]

        try:
            retrieval_date = date.fromisoformat(raw_retrieval_date)
        except (TypeError, ValueError):
            raise CommandError(
                "--retrieval-date must be YYYY-MM-DD."
            ) from None

        if retrieval_date.isoformat() != raw_retrieval_date:
            raise CommandError(
                "--retrieval-date must be exactly YYYY-MM-DD."
            )

        attribution = (options["attribution"] or "").strip()
        if not attribution:
            raise CommandError("--attribution must not be empty.")

        database = settings.DATABASES.get("default", {})
        validate_import_target(database)

        source_path = Path(options["source"])

        try:
            source = parse_geographic_source(
                source_path,
                expected_sha256=APPROVED_SOURCE_SHA256,
            )
        except GeographicSourceValidationError as error:
            raise CommandError(
                "Source validation failed; no database changes attempted.\n"
                f"{error}"
            ) from None

        if (
            source.release_year != 1404
            or source.sha256 != APPROVED_SOURCE_SHA256
            or len(source.provinces) != EXPECTED_PROVINCES
            or len(source.cities) != EXPECTED_INDEPENDENT_CITIES
        ):
            raise CommandError("Source does not match the approved 1404 dataset.")

        using = "default"
        connection = connections[using]

        try:
            with transaction.atomic(using=using):
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_advisory_xact_lock(%s, %s)",
                        [ADVISORY_LOCK_NAMESPACE, ADVISORY_LOCK_ID],
                    )

                if GeographicDataRelease.objects.using(using).filter(
                    release_year=source.release_year
                ).exists():
                    raise CommandError(
                        "A release record for 1404 already exists. "
                        "Manual review is required."
                    )

                comparison = compare_source_to_database(source, using=using)
                validate_initial_comparison(source, comparison)

                release = GeographicDataRelease(
                    source_url=APPROVED_SOURCE_URL,
                    release_year=source.release_year,
                    retrieval_date=retrieval_date,
                    sha256=source.sha256,
                    source_counts={
                    "total_data_rows": source.total_rows,
                    **{
                        f"division_type_{key}": source.division_counts.get(key, 0)
                        for key in sorted(EXPECTED_DIVISION_COUNTS)
                    },
                    "extracted_provinces": len(source.provinces),
                    "extracted_independent_cities": len(source.cities),
                   },
                    transformation_details={
                        "included_division_types": [1, 5],
                        "excluded_division_types": [0, 2, 3, 4, 6, 7],
                        "province_rule": (
                            "DivisionType 1 records with a direct "
                            "DivisionType 0 parent."
                        ),
                        "city_rule": (
                            "DivisionType 5 records mapped to their "
                            "DivisionType 1 province through type 3 and type 2."
                        ),
                        "identifier_rule": (
                            "Source identifiers remain strings in source "
                            "mappings. MEDISA primary keys are independent."
                        ),
                        "source_sha256_verified": True,
                    },
                    attribution=attribution,
                    validation_state=GeographicDataRelease.ValidationState.PENDING,
                    lifecycle_state=GeographicDataRelease.LifecycleState.DRAFT,
                )
                release.save(using=using)

                release.validation_state = (
                    GeographicDataRelease.ValidationState.PASSED
                )
                release.save(
                    using=using,
                    update_fields=("validation_state", "updated_at"),
                )
                release.transition_to(
                    GeographicDataRelease.LifecycleState.VALIDATED
                )
                release.transition_to(
                    GeographicDataRelease.LifecycleState.APPROVED
                )

                province_objects = [
                    Province(name=item.name, is_active=True)
                    for item in source.provinces
                ]

                created_provinces = Province.objects.using(using).bulk_create(
                    province_objects,
                    batch_size=500,
                )

                if len(created_provinces) != len(source.provinces) or any(
                    item.pk is None for item in created_provinces
                ):
                    raise CommandError("Province creation failed; transaction aborted.")

                province_id_by_source_id = {
                    source_item.source_id: province.pk
                    for source_item, province in zip(
                        source.provinces, created_provinces
                    )
                }

                city_objects = [
                    City(
                        name=item.name,
                        province_id=province_id_by_source_id[
                            item.province_source_id
                        ],
                        is_active=True,
                    )
                    for item in source.cities
                ]

                created_cities = City.objects.using(using).bulk_create(
                    city_objects,
                    batch_size=500,
                )

                if len(created_cities) != len(source.cities) or any(
                    item.pk is None for item in created_cities
                ):
                    raise CommandError("City creation failed; transaction aborted.")

                province_mappings = [
                    ProvinceSourceRecord(
                        release=release,
                        source_id=item.source_id,
                        source_code=item.code,
                        source_name=item.name,
                        province=province,
                    )
                    for item, province in zip(
                        source.provinces, created_provinces
                    )
                ]

                ProvinceSourceRecord.objects.using(using).bulk_create(
                    province_mappings,
                    batch_size=500,
                )

                city_mappings = [
                    CitySourceRecord(
                        release=release,
                        source_id=item.source_id,
                        source_code=item.code,
                        source_name=item.name,
                        city=city,
                    )
                    for item, city in zip(source.cities, created_cities)
                ]

                CitySourceRecord.objects.using(using).bulk_create(
                    city_mappings,
                    batch_size=500,
                )

                release.transition_to(
                    GeographicDataRelease.LifecycleState.APPLIED
                )

                result = {
                    "status": "applied",
                    "release_id": release.pk,
                    "release_year": release.release_year,
                    "sha256": release.sha256,
                    "provinces_created": len(created_provinces),
                    "cities_created": len(created_cities),
                    "province_source_records_created": len(province_mappings),
                    "city_source_records_created": len(city_mappings),
                    "database": database.get("NAME"),
                    "transaction": "committed atomically",
                }

        except CommandError:
            raise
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
                f"Import failed ({type(error).__name__}); "
                f"SQLSTATE={sqlstate}; detail={detail}; "
                "transaction rolled back."
            ) from None

        self.stdout.write(
            json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
        )
