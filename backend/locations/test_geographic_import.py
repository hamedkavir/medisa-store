"""Tests for read-only geographic source validation and comparison tooling."""

import csv
from datetime import date
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from locations.geographic_source import (
    APPROVED_SOURCE_SHA256,
    GeographicSourceValidationError,
    ParsedGeographicSource,
    SourceDivision,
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


HEADERS = (
    "Id",
    "ParentCountryDivisionId",
    "Name",
    "Code",
    "DivisionType",
)
FIXTURE_COUNTS = {0: 1, 1: 1, 2: 1, 3: 1, 5: 1, 7: 1}


def valid_rows():
    return [
        {"Id": "000", "ParentCountryDivisionId": "", "Name": "ایران", "Code": "ir", "DivisionType": "0"},
        {"Id": "001", "ParentCountryDivisionId": "000", "Name": "استان نمونه", "Code": "01", "DivisionType": "1"},
        {"Id": "002", "ParentCountryDivisionId": "001", "Name": "شهرستان نمونه", "Code": "100", "DivisionType": "2"},
        {"Id": "003", "ParentCountryDivisionId": "002", "Name": "بخش نمونه", "Code": "1001", "DivisionType": "3"},
        {"Id": "004", "ParentCountryDivisionId": "003", "Name": "شهر مستقل", "Code": "00123", "DivisionType": "5"},
        {"Id": "005", "ParentCountryDivisionId": "004", "Name": "منطقه شهری", "Code": "009", "DivisionType": "7"},
    ]


class GeographicSourceParserTests(SimpleTestCase):
    def write_source(self, rows, *, bom=False):
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=HEADERS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        content = stream.getvalue().encode("utf-8")
        if bom:
            content = b"\xef\xbb\xbf" + content
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "iran.csv"
        path.write_bytes(content)
        return path, content

    def parse_fixture(self, rows=None, **options):
        path, raw = self.write_source(valid_rows() if rows is None else rows)
        parse_options = {
            # Synthetic fixtures intentionally do not use the approved
            # production source digest.
            "expected_sha256": None,
            "expected_counts": FIXTURE_COUNTS,
            "expected_provinces": 1,
            "expected_cities": 1,
        }
        parse_options.update(options)
        source = parse_geographic_source(path, **parse_options)
        return source, raw

    def test_valid_csv_filters_types_and_resolves_city_province_hierarchy(self):
        source, _ = self.parse_fixture()

        self.assertEqual(len(source.provinces), 1)
        self.assertEqual(len(source.cities), 1)
        self.assertEqual(source.cities[0].province_source_id, "001")
        self.assertEqual(source.division_counts[7], 1)
        self.assertEqual(source.total_rows, 6)

    def test_utf8_bom_is_accepted_and_sha256_uses_exact_file_bytes(self):
        path, raw = self.write_source(valid_rows(), bom=True)
        source = parse_geographic_source(
            path,
            expected_sha256=None,
            expected_counts=FIXTURE_COUNTS,
            expected_provinces=1,
            expected_cities=1,
        )

        self.assertEqual(source.sha256, sha256(raw).hexdigest())
        self.assertEqual(source.provinces[0].source_id, "001")

    def test_approved_sha256_mismatch_is_rejected_by_default(self):
        path, raw = self.write_source(valid_rows())
        with self.assertRaises(GeographicSourceValidationError) as error:
            parse_geographic_source(
                path,
                expected_counts=FIXTURE_COUNTS,
                expected_provinces=1,
                expected_cities=1,
            )

        self.assertIn("SHA-256 does not match the approved dataset", str(error.exception))
        self.assertIn(sha256(raw).hexdigest(), str(error.exception))
        self.assertIn(APPROVED_SOURCE_SHA256, str(error.exception))

    def test_leading_zeroes_in_ids_and_codes_are_preserved_as_strings(self):
        rows = valid_rows()
        rows[1]["Id"] = "0001"
        rows[1]["Code"] = "01"
        rows[4]["Id"] = "0004"
        rows[4]["ParentCountryDivisionId"] = "003"
        rows[4]["Code"] = "00123"
        rows[2]["ParentCountryDivisionId"] = "0001"
        rows[5]["ParentCountryDivisionId"] = "0004"
        source, _ = self.parse_fixture(rows)

        self.assertEqual(source.provinces[0].source_id, "0001")
        self.assertEqual(source.provinces[0].code, "01")
        self.assertEqual(source.cities[0].source_id, "0004")
        self.assertEqual(source.cities[0].code, "00123")
        self.assertEqual(source.cities[0].province_source_id, "0001")

    def test_duplicate_source_ids_are_rejected(self):
        rows = valid_rows()
        rows[-1]["Id"] = "004"
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(rows)
        self.assertIn("duplicate source Id", str(error.exception))

    def test_missing_required_values_are_rejected(self):
        rows = valid_rows()
        rows[1]["Name"] = "  "
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(rows)
        self.assertIn("Name", str(error.exception))

    def test_missing_required_column_is_rejected(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "missing-column.csv"
        path.write_text(
            "Id,ParentCountryDivisionId,Name,DivisionType\n"
            "1,,Iran,0\n",
            encoding="utf-8",
        )
        with self.assertRaises(GeographicSourceValidationError) as error:
            parse_geographic_source(path, expected_sha256=None)
        self.assertIn("missing required columns: Code", str(error.exception))

    def test_missing_parent_references_are_rejected(self):
        rows = valid_rows()
        rows[4]["ParentCountryDivisionId"] = "does-not-exist"
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(rows)
        self.assertIn("parent Id 'does-not-exist' does not exist", str(error.exception))

        rows = valid_rows()
        rows[4]["ParentCountryDivisionId"] = ""
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(rows)
        self.assertIn("ParentCountryDivisionId is required", str(error.exception))

    def test_invalid_city_parent_type_chain_is_rejected(self):
        rows = valid_rows()
        rows[3]["ParentCountryDivisionId"] = "001"
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(rows)
        self.assertIn("DivisionType 2 parent", str(error.exception))

    def test_province_must_have_type_zero_parent(self):
        rows = valid_rows()
        # The parent exists, but it is a county (type 2), not the root country.
        rows[1]["ParentCountryDivisionId"] = "002"
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(rows)
        self.assertIn(
            "DivisionType 1 Province must have a DivisionType 0 parent",
            str(error.exception),
        )

    def test_type_7_urban_areas_are_not_extracted_as_cities(self):
        source, _ = self.parse_fixture()
        self.assertEqual([city.source_id for city in source.cities], ["004"])

    def test_expected_source_count_mismatch_fails_validation(self):
        with self.assertRaises(GeographicSourceValidationError) as error:
            self.parse_fixture(expected_cities=2)
        self.assertIn("Extracted independent City count mismatch", str(error.exception))


def make_dataset():
    province = SourceDivision(
        source_id="001",
        parent_source_id="000",
        name="استان نمونه",
        code="01",
        division_type=1,
    )
    city = SourceDivision(
        source_id="004",
        parent_source_id="003",
        name="شهر مستقل",
        code="00123",
        division_type=5,
        province_source_id="001",
    )
    return ParsedGeographicSource(
        path="test.csv",
        release_year=1404,
        sha256="a" * 64,
        total_rows=6,
        division_counts=FIXTURE_COUNTS,
        provinces=(province,),
        cities=(city,),
    )


class GeographicDatabaseComparisonTests(TestCase):
    def make_release(self, number, *, applied=True):
        release = GeographicDataRelease.objects.create(
            source_url="https://example.test/iran.csv",
            release_year=1404,
            retrieval_date=date(2026, 1, number),
            sha256=f"{number:064x}",
            source_counts={"provinces": 1, "cities": 1},
            transformation_details={"version": "test"},
            attribution="Test fixture",
        )
        if applied:
            release.validation_state = GeographicDataRelease.ValidationState.PASSED
            release.save(update_fields=("validation_state", "updated_at"))
            release.transition_to(GeographicDataRelease.LifecycleState.VALIDATED)
            release.transition_to(GeographicDataRelease.LifecycleState.APPROVED)
            release.transition_to(GeographicDataRelease.LifecycleState.APPLIED)
        return release

    def map_source(self, release, province, city, *, province_name=None, province_code="01", city_name=None, city_code="00123"):
        ProvinceSourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code=province_code,
            source_name=province_name or province.name,
            province=province,
        )
        CitySourceRecord.objects.create(
            release=release,
            source_id="004",
            source_code=city_code,
            source_name=city_name or city.name,
            city=city,
        )

    def test_name_matches_without_source_mapping_are_not_auto_matched(self):
        province = Province.objects.create(name="استان نمونه")
        City.objects.create(name="شهر مستقل", province=province)

        report = compare_source_to_database(make_dataset())

        self.assertEqual([item["source_id"] for item in report["additions"]["provinces"]], ["001"])
        self.assertEqual([item["source_id"] for item in report["additions"]["cities"]], ["004"])
        self.assertEqual(report["unmapped_existing_requires_human_review"]["provinces"][0]["name"], "استان نمونه")
        self.assertEqual(report["unmapped_existing_requires_human_review"]["cities"][0]["name"], "شهر مستقل")

    def test_source_id_mapped_to_multiple_internal_records_is_ambiguous(self):
        province_a = Province.objects.create(name="استان الف")
        province_b = Province.objects.create(name="استان ب")
        city_a = City.objects.create(name="شهر الف", province=province_a)
        city_b = City.objects.create(name="شهر ب", province=province_b)
        release_a = self.make_release(1)
        release_b = self.make_release(2)
        ProvinceSourceRecord.objects.create(
            release=release_a,
            source_id="001",
            source_code="01",
            source_name="استان الف",
            province=province_a,
        )
        ProvinceSourceRecord.objects.create(
            release=release_b,
            source_id="001",
            source_code="01",
            source_name="استان ب",
            province=province_b,
        )
        CitySourceRecord.objects.create(
            release=release_b,
            source_id="004",
            source_code="00123",
            source_name="شهر ب",
            city=city_b,
        )

        report = compare_source_to_database(make_dataset())

        self.assertEqual(
            report["ambiguous_identity_requires_human_review"]["provinces"][0]["reason"],
            "source_id_maps_to_multiple_internal_provinces",
        )
        self.assertEqual(city_a.province_id, province_a.pk)


    def test_city_source_id_and_source_code_mapping_to_different_cities_is_ambiguous(self):
        province = Province.objects.create(name="استان نمونه")
        city_a = City.objects.create(name="شهر الف", province=province)
        city_b = City.objects.create(name="شهر ب", province=province)

        release = self.make_release(1)

        ProvinceSourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code="01",
            source_name=province.name,
            province=province,
        )

        CitySourceRecord.objects.create(
            release=release,
            source_id="004",
            source_code="00999",
            source_name=city_a.name,
            city=city_a,
        )

        CitySourceRecord.objects.create(
            release=release,
            source_id="999",
            source_code="00123",
            source_name=city_b.name,
            city=city_b,
        )

        report = compare_source_to_database(make_dataset())

        ambiguous_cities = report["ambiguous_identity_requires_human_review"]["cities"]

        self.assertEqual(len(ambiguous_cities), 1)
        self.assertEqual(
            ambiguous_cities[0]["reason"],
            "source_id_and_source_code_point_to_different_internal_records",
        )
        self.assertEqual(
            set(ambiguous_cities[0]["internal_ids"]),
            {city_a.pk, city_b.pk},
        )

    def test_changed_name_code_and_province_relationship_are_reported_for_review(self):
        current_province = Province.objects.create(name="استان نمونه")
        prior_province = Province.objects.create(name="استان قبلی")
        city = City.objects.create(name="شهر مستقل", province=prior_province)
        release = self.make_release(1)
        ProvinceSourceRecord.objects.create(
            release=release,
            source_id="001",
            source_code="old-code",
            source_name="نام قدیمی",
            province=current_province,
        )
        CitySourceRecord.objects.create(
            release=release,
            source_id="004",
            source_code="old-city-code",
            source_name="نام قدیمی شهر",
            city=city,
        )

        report = compare_source_to_database(make_dataset())

        province_change = report["changed_requires_human_review"]["provinces"][0]
        city_change = report["changed_requires_human_review"]["cities"][0]
        self.assertEqual(set(province_change["changes"]), {"name", "code"})
        self.assertIn("code", city_change["changes"])
        self.assertIn("name", city_change["changes"])
        self.assertIn("province_relationship", city_change["changes"])
        self.assertTrue(city_change["requires_human_review"])

    def test_removals_are_reported_from_latest_applied_release(self):
        province = Province.objects.create(name="استان حذف‌شده")
        applied_release = self.make_release(1)
        ProvinceSourceRecord.objects.create(
            release=applied_release,
            source_id="removed-id",
            source_code="old",
            source_name="استان حذف‌شده",
            province=province,
        )
        CitySourceRecord.objects.create(
            release=applied_release,
            source_id="removed-city-id",
            source_code="old-city",
            source_name="شهر حذف‌شده",
            city=City.objects.create(name="شهر حذف‌شده", province=province),
        )
        # A newer draft must not become the comparison baseline.
        draft_release = self.make_release(2, applied=False)
        ProvinceSourceRecord.objects.create(
            release=draft_release,
            source_id="draft-only",
            source_code="draft-code",
            source_name="استان پیش‌نویس",
            province=Province.objects.create(name="استان پیش‌نویس"),
        )

        report = compare_source_to_database(make_dataset())

        self.assertEqual(report["baseline_release"]["internal_id"], applied_release.pk)
        self.assertEqual(
            [item["source_id"] for item in report["removed_source_records_requires_review"]["provinces"]],
            ["removed-id"],
        )
        self.assertNotIn(
            "draft-only",
            [item["source_id"] for item in report["removed_source_records_requires_review"]["provinces"]],
        )

    def test_unapplied_release_mappings_do_not_affect_identity_matching(self):
        province = Province.objects.create(name="استان پیش‌نویس")
        city = City.objects.create(name="شهر پیش‌نویس", province=province)
        draft = self.make_release(1, applied=False)
        self.map_source(draft, province, city)

        report = compare_source_to_database(make_dataset())

        self.assertIsNone(report["baseline_release"])
        self.assertEqual(
            [item["source_id"] for item in report["additions"]["provinces"]],
            ["001"],
        )
        self.assertEqual(
            [item["source_id"] for item in report["additions"]["cities"]],
            ["004"],
        )

    def test_management_command_dry_run_does_not_change_database_records(self):
        province = Province.objects.create(name="استان نمونه")
        city = City.objects.create(name="شهر مستقل", province=province)
        release = self.make_release(1)
        self.map_source(release, province, city)
        models = (
            GeographicDataRelease,
            Province,
            City,
            ProvinceSourceRecord,
            CitySourceRecord,
        )

        def snapshot():
            return {
                model.__name__: list(model.objects.order_by("pk").values())
                for model in models
            }

        before = snapshot()
        output = StringIO()
        with patch(
            "locations.management.commands.dry_run_geographic_import.parse_geographic_source",
            return_value=make_dataset(),
        ):
            call_command(
                "dry_run_geographic_import",
                source="unused-test-source.csv",
                stdout=output,
                skip_checks=True,
            )
        after = snapshot()

        self.assertEqual(after, before)
        report = json.loads(output.getvalue().split("\n", 1)[1])
        self.assertIn("no records were written", report["mode"])
