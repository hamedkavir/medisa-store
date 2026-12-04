"""Read-only validation and comparison helpers for geographic source CSVs."""

import csv
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
import hashlib
from io import StringIO
from pathlib import Path


APPROVED_SOURCE_URL = (
    "https://github.com/Hameds/IranCountryDivisions/blob/main/data/1404/iran.csv"
)
SOURCE_RELEASE_YEAR = 1404
APPROVED_SOURCE_SHA256 = (
    "e91f31a9f0882e4e212efe138d2bd0c2518c1d63b51abd27399bf344e5db6269"
)
REQUIRED_COLUMNS = (
    "Id",
    "ParentCountryDivisionId",
    "Name",
    "Code",
    "DivisionType",
)
EXPECTED_DIVISION_COUNTS = {
    0: 1,
    1: 31,
    2: 484,
    3: 1193,
    4: 2777,
    5: 1481,
    6: 99317,
    7: 191,
}
EXPECTED_PROVINCES = 31
EXPECTED_INDEPENDENT_CITIES = 1481
MAX_REPORTED_ERRORS = 50


class GeographicSourceValidationError(ValueError):
    """The source file is malformed or does not match the approved dataset."""

    def __init__(self, errors):
        self.errors = tuple(errors)
        shown = self.errors[:MAX_REPORTED_ERRORS]
        message = "\n".join(shown)
        if len(self.errors) > len(shown):
            message += f"\n... {len(self.errors) - len(shown)} more error(s) omitted"
        super().__init__(message)


@dataclass(frozen=True)
class SourceDivision:
    """A source record; IDs and codes remain the exact source strings."""

    source_id: str
    parent_source_id: str | None
    name: str
    code: str
    division_type: int
    province_source_id: str | None = None

    def as_dict(self):
        result = {
            "source_id": self.source_id,
            "source_code": self.code,
            "source_name": self.name,
        }
        if self.province_source_id is not None:
            result["province_source_id"] = self.province_source_id
        return result


@dataclass(frozen=True)
class ParsedGeographicSource:
    path: str
    release_year: int
    sha256: str
    total_rows: int
    division_counts: dict
    provinces: tuple[SourceDivision, ...]
    cities: tuple[SourceDivision, ...]


def parse_geographic_source(
    source_path,
    *,
    expected_sha256=APPROVED_SOURCE_SHA256,
    expected_counts=EXPECTED_DIVISION_COUNTS,
    expected_provinces=EXPECTED_PROVINCES,
    expected_cities=EXPECTED_INDEPENDENT_CITIES,
):
    """Parse and validate a source CSV without importing or writing records.

    ``expected_sha256=None`` disables the approved-file digest check. This is
    intended for small synthetic parser fixtures in automated tests only.
    """
    path = Path(source_path)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise GeographicSourceValidationError(
            [f"Cannot read source file {path}: {error.strerror or type(error).__name__}."]
        ) from None

    sha256 = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and sha256.lower() != expected_sha256.lower():
        raise GeographicSourceValidationError(
            [
                "Source SHA-256 does not match the approved dataset: "
                f"expected {expected_sha256.lower()}, found {sha256}."
            ]
        )

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise GeographicSourceValidationError(
            [f"Source file is not valid UTF-8 near byte {error.start}."]
        ) from None

    errors = []
    rows_by_id = {}
    source_rows = []
    counts = Counter()

    try:
        reader = csv.DictReader(StringIO(text, newline=""))
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)):
            errors.append("CSV header contains duplicate column names.")
        missing_columns = [column for column in REQUIRED_COLUMNS if column not in headers]
        if missing_columns:
            errors.append(
                "CSV is missing required columns: " + ", ".join(missing_columns) + "."
            )
        if errors:
            raise GeographicSourceValidationError(errors)

        for line_number, row in enumerate(reader, start=2):
            if None in row:
                errors.append(f"Line {line_number}: row has more values than the header.")
                continue

            source_id = row.get("Id")
            parent_id = row.get("ParentCountryDivisionId")
            name = row.get("Name")
            code = row.get("Code")
            raw_type = row.get("DivisionType")
            missing = [
                column
                for column, value in (
                    ("Id", source_id),
                    ("Name", name),
                    ("Code", code),
                    ("DivisionType", raw_type),
                )
                if value is None or not value.strip()
            ]
            if missing:
                errors.append(
                    f"Line {line_number}: required value(s) are empty: "
                    + ", ".join(missing)
                    + "."
                )
                continue

            try:
                division_type = int(raw_type.strip())
            except ValueError:
                errors.append(
                    f"Line {line_number}: DivisionType must be an integer."
                )
                continue

            counts[division_type] += 1
            if source_id in rows_by_id:
                errors.append(
                    f"Line {line_number}: duplicate source Id {source_id!r}."
                )
                continue

            normalized_parent = None if parent_id is None or not parent_id.strip() else parent_id
            if division_type != 0 and normalized_parent is None:
                errors.append(
                    f"Line {line_number}: ParentCountryDivisionId is required "
                    f"for DivisionType {division_type}."
                )

            division = SourceDivision(
                source_id=source_id,
                parent_source_id=normalized_parent,
                name=name,
                code=code,
                division_type=division_type,
            )
            rows_by_id[source_id] = division
            source_rows.append((line_number, division))
    except csv.Error as error:
        errors.append(f"CSV parsing failed: {error}.")

    for line_number, division in source_rows:
        parent_id = division.parent_source_id
        if parent_id is not None and parent_id not in rows_by_id:
            errors.append(
                f"Line {line_number}: parent Id {parent_id!r} does not exist."
            )

    # A province (type 1) must be a direct child of the country/root record
    # (type 0); merely having an existing parent is not sufficient.
    for line_number, division in source_rows:
        if division.division_type != 1 or division.parent_source_id is None:
            continue
        parent = rows_by_id.get(division.parent_source_id)
        if parent is None:
            continue
        if parent.division_type != 0:
            errors.append(
                f"Line {line_number}: a DivisionType 1 Province must have "
                f"a DivisionType 0 parent (found {parent.division_type})."
            )

    cities = []
    for line_number, division in source_rows:
        if division.division_type != 5 or division.parent_source_id is None:
            continue
        parent = rows_by_id.get(division.parent_source_id)
        if parent is None:
            continue
        if parent.division_type != 3:
            errors.append(
                f"Line {line_number}: a DivisionType 5 City must have a "
                f"DivisionType 3 parent (found {parent.division_type})."
            )
            continue
        district = rows_by_id.get(parent.parent_source_id)
        if district is None:
            continue
        if district.division_type != 2:
            errors.append(
                f"Line {line_number}: the City's DivisionType 3 parent must "
                f"have a DivisionType 2 parent (found {district.division_type})."
            )
            continue
        province = rows_by_id.get(district.parent_source_id)
        if province is None:
            continue
        if province.division_type != 1:
            errors.append(
                f"Line {line_number}: the City's DivisionType 2 ancestor must "
                f"have a DivisionType 1 Province parent (found {province.division_type})."
            )
            continue
        cities.append(replace(division, province_source_id=province.source_id))

    for division_type in (1, 5):
        codes = {}
        for line_number, division in source_rows:
            if division.division_type != division_type:
                continue
            if division.code in codes:
                errors.append(
                    f"Line {line_number}: duplicate source Code {division.code!r} "
                    f"for DivisionType {division_type}."
                )
            else:
                codes[division.code] = line_number

    observed_counts = dict(sorted(counts.items()))
    all_types = sorted(set(expected_counts) | set(counts))
    for division_type in all_types:
        expected = expected_counts.get(division_type, 0)
        actual = counts.get(division_type, 0)
        if actual != expected:
            errors.append(
                f"DivisionType {division_type} count mismatch: expected {expected}, "
                f"found {actual}."
            )

    province_rows = tuple(
        division for _, division in source_rows if division.division_type == 1
    )
    if len(province_rows) != expected_provinces:
        errors.append(
            f"Extracted Province count mismatch: expected {expected_provinces}, "
            f"found {len(province_rows)}."
        )
    if len(cities) != expected_cities:
        errors.append(
            f"Extracted independent City count mismatch: expected {expected_cities}, "
            f"found {len(cities)}."
        )

    if errors:
        raise GeographicSourceValidationError(errors)

    return ParsedGeographicSource(
        path=str(path),
        release_year=SOURCE_RELEASE_YEAR,
        sha256=sha256,
        total_rows=sum(counts.values()),
        division_counts=observed_counts,
        provinces=province_rows,
        cities=tuple(cities),
    )


def compare_source_to_database(source, *, using="default"):
    """Return a deterministic comparison report using database reads only."""
    from locations.models import (
        City,
        CitySourceRecord,
        GeographicDataRelease,
        Province,
        ProvinceSourceRecord,
    )

    year = source.release_year
    applied_releases = GeographicDataRelease.objects.using(using).filter(
        release_year=year,
        lifecycle_state=GeographicDataRelease.LifecycleState.APPLIED,
    )
    baseline_release = applied_releases.order_by(
        "retrieval_date", "created_at", "pk"
    ).last()

    # Only mappings from successfully applied releases are authoritative.
    # Draft/validated/approved releases must not affect identity matching.
    province_history = list(
        ProvinceSourceRecord.objects.using(using)
        .filter(
            release__release_year=year,
            release__lifecycle_state=GeographicDataRelease.LifecycleState.APPLIED,
        )
        .select_related("release", "province")
        .order_by("release__retrieval_date", "release__created_at", "pk")
    )
    city_history = list(
        CitySourceRecord.objects.using(using)
        .filter(
            release__release_year=year,
            release__lifecycle_state=GeographicDataRelease.LifecycleState.APPLIED,
        )
        .select_related("release", "city", "city__province")
        .order_by("release__retrieval_date", "release__created_at", "pk")
    )

    province_by_id = defaultdict(list)
    province_by_code = defaultdict(list)
    city_by_id = defaultdict(list)
    city_by_code = defaultdict(list)
    for record in province_history:
        province_by_id[record.source_id].append(record)
        province_by_code[record.source_code].append(record)
    for record in city_history:
        city_by_id[record.source_id].append(record)
        city_by_code[record.source_code].append(record)

    def internal_ids(records, relation_name):
        id_name = f"{relation_name}_id"
        return sorted({getattr(record, id_name) for record in records})

    def latest(records):
        return records[-1] if records else None

    additions = {"provinces": [], "cities": []}
    unchanged = {"provinces": [], "cities": []}
    changed = {"provinces": [], "cities": []}
    ambiguous = {"provinces": [], "cities": []}

    for source_record in source.provinces:
        history = province_by_id.get(source_record.source_id, [])
        mapped_ids = internal_ids(history, "province")
        code_matches = province_by_code.get(source_record.code, [])
        code_ids = internal_ids(code_matches, "province")
        if len(mapped_ids) > 1:
            ambiguous["provinces"].append(
                {
                    **source_record.as_dict(),
                    "reason": "source_id_maps_to_multiple_internal_provinces",
                    "internal_ids": mapped_ids,
                }
            )
            continue
        if not history:
            if code_matches:
                ambiguous["provinces"].append(
                    {
                        **source_record.as_dict(),
                        "reason": "source_code_matches_existing_mapping_but_id_does_not",
                        "internal_ids": code_ids,
                    }
                )
            else:
                additions["provinces"].append(source_record.as_dict())
            continue
        if code_ids and code_ids != mapped_ids:
            ambiguous["provinces"].append(
                {
                    **source_record.as_dict(),
                    "reason": "source_id_and_source_code_point_to_different_internal_records",
                    "internal_ids": sorted(set(mapped_ids + code_ids)),
                }
            )
            continue

        record = latest(history)
        changes = []
        if record.source_name != source_record.name or record.province.name != source_record.name:
            changes.append("name")
        if record.source_code != source_record.code:
            changes.append("code")
        item = {
            **source_record.as_dict(),
            "internal_id": record.province_id,
        }
        if changes:
            changed["provinces"].append(
                {**item, "changes": changes, "requires_human_review": True}
            )
        else:
            unchanged["provinces"].append(item)

    for source_record in source.cities:
        history = city_by_id.get(source_record.source_id, [])
        mapped_ids = internal_ids(history, "city")
        code_matches = city_by_code.get(source_record.code, [])
        code_ids = internal_ids(code_matches, "city")
        if len(mapped_ids) > 1:
            ambiguous["cities"].append(
                {
                    **source_record.as_dict(),
                    "reason": "source_id_maps_to_multiple_internal_cities",
                    "internal_ids": mapped_ids,
                }
            )
            continue
        if not history:
            if code_matches:
                ambiguous["cities"].append(
                    {
                        **source_record.as_dict(),
                        "reason": "source_code_matches_existing_mapping_but_id_does_not",
                        "internal_ids": code_ids,
                    }
                )
            else:
                additions["cities"].append(source_record.as_dict())
            continue
        if code_ids and code_ids != mapped_ids:
            ambiguous["cities"].append(
                {
                    **source_record.as_dict(),
                    "reason": "source_id_and_source_code_point_to_different_internal_records",
                    "internal_ids": sorted(set(mapped_ids + code_ids)),
                }
            )
            continue

        province_history_for_source = province_by_id.get(
            source_record.province_source_id, []
        )
        province_ids = internal_ids(province_history_for_source, "province")
        if len(province_ids) != 1:
            ambiguous["cities"].append(
                {
                    **source_record.as_dict(),
                    "reason": "city_province_identity_is_unmapped_or_ambiguous",
                    "internal_ids": mapped_ids,
                    "province_internal_ids": province_ids,
                }
            )
            continue

        record = latest(history)
        changes = []
        if record.source_name != source_record.name or record.city.name != source_record.name:
            changes.append("name")
        if record.source_code != source_record.code:
            changes.append("code")
        if record.city.province_id != province_ids[0]:
            changes.append("province_relationship")
        item = {
            **source_record.as_dict(),
            "internal_id": record.city_id,
            "current_province_internal_id": record.city.province_id,
            "source_province_internal_id": province_ids[0],
        }
        if changes:
            changed["cities"].append(
                {**item, "changes": changes, "requires_human_review": True}
            )
        else:
            unchanged["cities"].append(item)

    current_province_ids = {record.source_id for record in source.provinces}
    current_city_ids = {record.source_id for record in source.cities}
    removed = {"provinces": [], "cities": []}
    if baseline_release is not None:
        baseline_provinces = ProvinceSourceRecord.objects.using(using).filter(
            release=baseline_release
        ).select_related("province")
        baseline_cities = CitySourceRecord.objects.using(using).filter(
            release=baseline_release
        ).select_related("city")
        removed["provinces"] = [
            {
                "source_id": record.source_id,
                "source_code": record.source_code,
                "source_name": record.source_name,
                "internal_id": record.province_id,
            }
            for record in baseline_provinces
            if record.source_id not in current_province_ids
        ]
        removed["cities"] = [
            {
                "source_id": record.source_id,
                "source_code": record.source_code,
                "source_name": record.source_name,
                "internal_id": record.city_id,
                "province_internal_id": record.city.province_id,
            }
            for record in baseline_cities
            if record.source_id not in current_city_ids
        ]

    mapped_province_ids = {record.province_id for record in province_history}
    mapped_city_ids = {record.city_id for record in city_history}
    unmapped_existing = {
        "provinces": [
            {"internal_id": record.pk, "name": record.name}
            for record in Province.objects.using(using).order_by("pk")
            if record.pk not in mapped_province_ids
        ],
        "cities": [
            {
                "internal_id": record.pk,
                "name": record.name,
                "province_internal_id": record.province_id,
                "province_name": record.province.name,
            }
            for record in City.objects.using(using)
            .select_related("province")
            .order_by("pk")
            if record.pk not in mapped_city_ids
        ],
    }

    for category in (additions, unchanged, changed, removed, ambiguous):
        for records in category.values():
            records.sort(key=lambda item: (item.get("source_id", ""), item.get("internal_id", 0)))
    for records in unmapped_existing.values():
        records.sort(key=lambda item: item["internal_id"])

    baseline = None
    if baseline_release is not None:
        baseline = {
            "internal_id": baseline_release.pk,
            "release_year": baseline_release.release_year,
            "sha256": baseline_release.sha256,
            "retrieval_date": baseline_release.retrieval_date.isoformat(),
            "validation_state": baseline_release.validation_state,
            "lifecycle_state": baseline_release.lifecycle_state,
        }

    return {
        "mode": "read-only dry-run; no records were written",
        "source_release_year": year,
        "baseline_release": baseline,
        "additions": additions,
        "unchanged": unchanged,
        "changed_requires_human_review": changed,
        "removed_source_records_requires_review": removed,
        "ambiguous_identity_requires_human_review": ambiguous,
        "unmapped_existing_requires_human_review": unmapped_existing,
    }
