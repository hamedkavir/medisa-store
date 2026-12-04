# MEDISA — Task 10: Customer Addresses and Geographic Reference Data
## Original Technical Design and As-built Record

**Status:** Implemented and merged (2026-12-04); see the as-built status section below
**Phase:** Phase 3
**Implementation:** Complete in code and tests
**Data import:** Approved 1404 release imported and verified

---

## 1. Objectives and current project facts

Task 10 will provide a customer address book and reference data for Iranian provinces and independent cities. It must preserve MEDISA's current Django, Django REST Framework, PostgreSQL, same-origin API architecture, SessionAuthentication-only policy, and CSRF protection. The existing `accounts.User` model and phone helper remain in use; no User model change is planned.

Task 10 uses two independent Django apps. The `locations` app owns Province, City, geographic release/source records, geographic validation and import logic, and public location APIs. The `addresses` app owns CustomerAddress, address validation, customer address APIs, and default-address management. `CustomerAddress.user` references `accounts.User`; `CustomerAddress.city` references `locations.City`. Authentication and phone-number normalization remain in `accounts`.

The repository currently has no order model. The local `backend/data/geo_1404.xlsx` source artifact has not been imported; its presence does not mean that it has been validated or applied. No geographic data import has been performed. The approved initial import input is the processed CSV named in §2.1, and its import still requires separate implementation and review under the release lifecycle.

Order address data must be copied into an independent immutable order snapshot in future order/checkout work. Address-book or geographic-reference changes must not alter historical snapshots.

## 2. Geographic data source and release architecture

### 2.1 Approved initial source

- Source repository: <https://github.com/Hameds/IranCountryDivisions>
- Initial year: `1404`
- Initial source file: `data/1404/iran.csv`
- Include `DivisionType=1` (provinces) and `DivisionType=5` (independent cities).
- Exclude `DivisionType=7` (urban areas) from the Province/City reference set.
- Expected initial counts: 31 provinces and 1,481 independent cities.
- Preserve source codes as strings, including leading zeroes.
- Source IDs are source metadata only and must never be used as MEDISA primary keys.
- Derive city-to-province relationships by traversing the source parent hierarchy. Never infer the relationship from names.
- Preserve different spellings as separate source records unless their identity is explicitly verified.
- Keep source files versioned locally. The running application must never fetch source data at runtime.

For each release, record the source URL, year, retrieval date, SHA-256, source counts, transformation details, attribution, and validation state. Source records must retain source identifiers, source codes, source names, release year, and relationships to their internal Province or City records.

The source README reports 191 urban-area records across 39 cities; the reviewed processed data produced 38 distinct parent-city identifiers. This 38-versus-39 discrepancy is informational only and does not block the approved import scope of 31 provinces and 1,481 independent cities. Urban-area records remain excluded from the City reference set.

The repository identifies the data as based on Iran Statistical Center material and publishes the processed repository under MIT. Preserve source attribution and provenance with the release. The existence of the source file in MEDISA does not constitute import approval.

### 2.2 Required release and source-record models

The geographic data foundation must include these models, without using source IDs as their primary keys:

- `GeographicDataRelease`: one record per source release, including the provenance, counts, transformations, attribution, validation state, and lifecycle state.
- `ProvinceSourceRecord`: source identity and source attributes mapped to an internal Province record for a release.
- `CitySourceRecord`: source identity and source attributes mapped to an internal City record for a release.

Source IDs, source codes, source names, release year, and internal record relationships must be traceable from these records. Source codes remain strings. Confirmed identity across releases must preserve the internal record and its internal primary key. Ambiguous identity must not be resolved by guessing names.

### 2.3 Release lifecycle and update behavior

Release lifecycle:

`draft → validated → approved → applied`

Updates must provide:

- A dry-run report with additions, changes, removals/deactivations, and validation results.
- Human review and explicit approval before application.
- Atomic application and idempotent re-application behavior.
- Rollback on failure, with no partially applied release.
- Preservation of internal IDs when identity is confirmed.
- Deactivation, not physical deletion, of records removed from a later source release.
- Human review for ambiguous identity, renaming, recoding, or province transfers.

The initial import has not been performed. Applying a release is a future implementation operation governed by this approved lifecycle.

## 3. Geographic models and API

### 3.1 Province and City models

Both `Province` and `City` use `BigAutoField` internal primary keys.

**Province**

- `name` is unique.
- Keep inactive Province records; do not physically delete them.
- Province source codes are preserved as strings in source records.

**City**

- Each City belongs to one Province through a ForeignKey.
- `City.name` is not globally unique; `(province, name)` is unique at database level.
- `City.province` uses `PROTECT`.
- Keep inactive City records; do not physically delete them.
- City source codes are preserved as strings in source records.

### 3.2 Public location endpoints

These are public, read-only endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/locations/provinces/` | List active provinces |
| GET | `/api/v1/locations/provinces/{province_id}/cities/` | List active cities for an active province |

Rules:

- No authentication is required.
- Return active provinces only and active cities whose Province is active.
- An invalid or inactive Province ID returns 404.
- Order results by `name`, then internal ID.
- Use the existing DRF pagination: 20 items by default, maximum 100.
- Each result contains only `id` and `name`, in the standard DRF paginated response.

## 4. CustomerAddress model

`CustomerAddress` belongs to the `addresses` app and uses `BigAutoField`. It stores only a City foreign key; Province is derived through `city.province`. `CustomerAddress.city` references `locations.City` and uses `PROTECT`.

| Field | Required | Limit / behavior |
|---|---|---|
| `id` | System | `BigAutoField` |
| `user` | System | Server-assigned FK to `accounts.User`; `on_delete=models.CASCADE` |
| `title` | No | Maximum 50 characters |
| `recipient_first_name` | Yes | Maximum 100 characters |
| `recipient_last_name` | Yes | Maximum 100 characters |
| `recipient_phone` | No | Maximum 16 characters; normalized to E.164 when supplied |
| `city` | Yes | FK to City; `PROTECT` |
| `postal_code` | Yes | Exactly 10 digits; stored as string |
| `address_line` | Yes | Maximum 500 characters |
| `plaque` | Yes | String, maximum 20 characters |
| `unit` | No | Maximum 20 characters |
| `alley` | No | Maximum 100 characters |
| `additional_info` | No | Maximum 500 characters |
| `is_default` | System | Server-controlled |
| `created_at`, `updated_at` | System | Timestamps |

Required text must not be blank after normalization. Duplicate or similar address text is allowed; do not add uniqueness constraints to address text fields. Do not impose an address-count limit.

Deleting a User deletes that user's address-book rows through `CASCADE`. Future order snapshots are independent of `CustomerAddress` and must not depend on live User or Address data that could disappear when the User or an Address is deleted.

## 5. Text, postal code, and phone normalization

### 5.1 Persian text and numeric normalization

Apply on the backend to relevant address text, including recipient names, title, `address_line`, plaque, unit, alley, and additional information:

- Apply Unicode NFC normalization.
- Arabic `ي` and `ى` become Persian `ی`.
- Arabic `ك` becomes Persian `ک`.
- Preserve the zero-width non-joiner U+200C.
- Trim outer whitespace and collapse repeated whitespace.
- Preserve punctuation.
- Reject Unicode category `Cc` characters.
- Reject Unicode category `Cf` characters except U+200C.

These text rules do not apply to phone numbers or postal codes, which have their own normalization rules below. Do not use the phone helper to normalize postal codes, plaque, or unit.

### 5.2 Postal code and plaque

- Postal code must contain exactly 10 digits. Convert Persian and Arabic-Indic digits to ASCII, trim outer whitespace, reject internal spaces and hyphens, and preserve leading zeroes by storing it as a string.
- Plaque is a string, never an integer. Preserve leading zeroes, letters, and slash, up to 20 characters.

### 5.3 Recipient phone

- `recipient_phone` is optional. Missing, null, or empty input means no alternative number is stored; use the customer's account phone as the effective number.
- Store the absent alternative as `NULL`.
- A valid supplied number is normalized with the existing `accounts.phone_numbers.normalize_iranian_mobile()` helper to canonical E.164. Invalid numbers return 400.
- If no explicit recipient phone exists, account phone changes dynamically affect the effective phone. An explicit alternative remains unchanged.
- Responses always return the effective recipient phone in `recipient_phone` as E.164.
- At the future order snapshot boundary, copy the effective phone into the snapshot. Later account/address changes must not alter that snapshot.

### 5.4 Optional fields and PATCH behavior

Optional fields are `title`, `recipient_phone`, `unit`, `alley`, and `additional_info`.

- A missing field in PATCH means unchanged.
- `null` or an empty string clears an optional field; store `NULL` and return `null` for cleared values.
- Trim outer whitespace from optional text values.

## 6. Province/City assignment validation

The API accepts `province_id` and `city_id` as described below, but `CustomerAddress` persists only the City FK.

**POST**

- `city_id` is required.
- `province_id` is optional and is used only for consistency validation.
- If both are supplied, both records must be active and the City must belong to that Province.
- If only `city_id` is supplied, the City and its Province must both be active.

**PATCH**

- `city_id` is optional.
- Supplying `province_id` without `city_id` returns a field-level validation error.
- If both are supplied, validate their active state and relationship.
- If only `city_id` is supplied, the City and its Province must both be active.
- If neither is supplied, preserve the existing City.

Existing addresses referencing inactive geographic records remain visible and may be edited in other fields. If `city_id` is omitted, do not require the existing City to remain active. Explicitly resubmitting an inactive City ID is rejected. Changing City requires an active City in an active Province.

## 7. Address API, permissions, and ownership

| Method | Endpoint |
|---|---|
| GET, POST | `/api/v1/account/addresses/` |
| GET, PATCH, DELETE | `/api/v1/account/addresses/{id}/` |
| POST | `/api/v1/account/addresses/{id}/set-default/` |

Rules:

- Authenticated active customers only. Explicitly reject staff, superusers, and inactive users.
- Use existing SessionAuthentication and CSRF behavior; do not add JWT or token authentication.
- Derive ownership only from the authenticated session. Never trust a client-supplied owner.
- Scope every address lookup to the authenticated owner. Missing or foreign-owned IDs return 404.
- Reject client-supplied `id`, `user`, `is_default`, `created_at`, and `updated_at` with 400.
- Use Persian-translatable validation messages.
- State-changing requests remain CSRF-protected.

## 8. Address API representation and ordering

List, retrieve, create, and update use the same address representation:

```json
{
  "id": 123,
  "title": "خانه",
  "recipient_first_name": "علی",
  "recipient_last_name": "احمدی",
  "recipient_phone": "+989123456789",
  "province": {"id": 8, "name": "تهران"},
  "city": {"id": 245, "name": "تهران"},
  "postal_code": "0123456789",
  "address_line": "بلوار دریا",
  "plaque": "012",
  "unit": null,
  "alley": "کوچه سوم",
  "additional_info": null,
  "is_default": true,
  "created_at": "2026-12-03T18:00:00+03:30",
  "updated_at": "2026-12-03T18:00:00+03:30"
}
```

The ID values above are illustrative. Province is derived through City. `recipient_phone` is always the effective phone in E.164. Cleared optional values are returned as null.

Address lists use the existing DRF paginator (20 by default, 100 maximum) and deterministic ordering:

`-is_default`, `-created_at`, `-id`

There is no maximum number of addresses per customer. Duplicate or similar addresses are allowed.

## 9. Default address lifecycle and API responses

- The first address is automatically default.
- At most one address per customer is default, enforced by a conditional unique database constraint on the user where `is_default=True`.
- Editing the current default preserves its default status.
- Setting the existing default again succeeds and is idempotent.
- Deleting a non-default address does not change the default.
- Deleting the default promotes the oldest remaining address, ordered by `created_at` then smallest `id`. If no address remains, there is no default.
- Address deletion is hard delete. Confirm that no mandatory order FK prevents physical deletion; future order snapshots must not depend on a live address FK.

For default deletion, return HTTP 200 JSON with `message`, `deleted_address_id`, and `replacement_default_address`. The replacement value is null when no replacement exists or when a non-default address was deleted. If present, it includes at least `id`, `title`, and `is_default`.

Set-default returns HTTP 200 with the full address representation. Selecting the current default again succeeds. Missing or foreign-owned addresses return 404.

## 10. Transaction, locking, and integrity

For every address create, set-default, and delete operation:

1. Enter `transaction.atomic()`.
2. Lock the authenticated customer's User row with `select_for_update()`.
3. Only then lock/read address rows, consistently ordering address locks.
4. Perform first-address default selection, default change, deletion, or replacement promotion.
5. Preserve the conditional unique constraint as a database safeguard.
6. Commit only after all related changes succeed.

Evaluate whether the address book is empty only after the User lock is acquired. Set-default and deletion use the same User-first, Address-second lock order. Failure must roll back all changes. PostgreSQL-backed `TransactionTestCase` coverage is required for row-locking and concurrency; SQLite alone is insufficient.

## 11. Orders and immutable snapshots

No order model currently exists in the project. Order snapshot implementation belongs to future checkout/order work and is not part of Task 10.

Create the snapshot when the customer submits the final order, not when viewing Checkout or adding a product to the cart. At final submission, re-read the selected address and its effective information from the database, then validate them again. Create the order and its immutable address snapshot in the same atomic transaction; if order creation fails, no snapshot may remain. Create the snapshot before payment begins. The snapshot remains fixed while the order is awaiting payment.

The snapshot must not have a mandatory FK or live dependency on `CustomerAddress`. It must not depend on live User, Address, or geographic-reference data after creation. Editing or deleting an address, deleting the User, changing the account phone, or updating/deactivating geographic reference data must never change a historical order snapshot.

## 12. Proposed test plan

### Geographic release and source data

- Validate release provenance fields, SHA-256, counts, transformations, attribution, and state transitions.
- Dry-run does not apply data; approval is explicit; application is atomic, idempotent, and rolls back on failure.
- Source IDs never become internal primary keys; source codes retain leading zeroes as strings.
- Province/city counts and DivisionType filtering are validated; type 7 records are excluded.
- Parent hierarchy produces correct City-to-Province relations without name guessing.
- Confirmed identities retain internal IDs; ambiguous identity, renaming, recoding, or province transfers require human review.
- Removed source records are deactivated, not physically deleted.

### Geographic API

- Endpoints are public and read-only; results contain only `id` and `name`.
- Only active provinces and active cities under active provinces are returned.
- Invalid/inactive province IDs return 404.
- Ordering is by name then internal ID; pagination is 20 by default and capped at 100.

### Address API, validation, and permissions

- Active customer can perform CRUD; anonymous, staff, superuser, and inactive users are rejected.
- CSRF is enforced for state-changing requests.
- Foreign/missing address IDs return 404; another customer's data is never exposed.
- Server-controlled fields are rejected with 400.
- POST/PATCH city/province rules and inactive-reference handling match §6.
- Text normalization, punctuation preservation, field limits, optional null/clear behavior, postal-code validation, plaque string preservation, and Iranian phone normalization are tested.
- Dynamic account-phone fallback is reflected in the response; explicit recipient phones remain unchanged.
- List/retrieve/create/update share the same response shape, derived Province, and effective E.164 phone.

### Defaults, concurrency, and pagination

- First address is default; edits preserve current default; repeating set-default is idempotent.
- Non-default deletion leaves the default unchanged; default deletion selects oldest `created_at`, then smallest ID; no replacement returns null.
- HTTP 200 delete and set-default response shapes match §9.
- Concurrent create, set-default, and delete preserve the single-default invariant under PostgreSQL locks.
- Address list order is `-is_default`, `-created_at`, `-id`; pagination uses 20/100 and allows more than 100 stored addresses.
- Duplicate/similar addresses are accepted.

### Order snapshot compatibility

When order implementation is introduced:

- Editing/deleting an address, changing default, changing account phone, or updating geographic data does not alter an existing snapshot.
- Snapshot contains the effective recipient phone and copied address fields at the approved checkout boundary.

## 13. Implementation boundaries and decision status

Task 10 may introduce the approved `locations` and `addresses` apps, geographic release/source-record models, Province and City reference models, CustomerAddress, a new migration, import/validation tooling, API serializers/permissions/views/routes, and focused tests. The initial import has not been performed. Keep the existing User model and migrations intact, retain the current session/CSRF architecture and phone helper, and do not implement order management as part of Task 10.

All Task 10 design decisions are approved and recorded in this document. No design decisions remain open. Implementation has not started, and geographic data has not been imported.

---

**Historical note:** The design text above records the approved pre-implementation specification. The as-built section at the beginning of this document records delivered behavior and supersedes stale status statements in the historical design.


---

# As-built implementation status — 2026-12-04

> **This status section supersedes the pre-implementation status statements in the original design record below.** The sections that follow preserve the approved design history. Where an old proposed endpoint, field, response, or implementation detail differs from the current code, the current code and its tests are authoritative.

## Delivery status

Task 10A–10D implementation is complete and merged into `main` in commit `d52dae0` (`feat: add customer address API`). The recorded full backend test run completed 323 tests successfully using the isolated test runner.

- Geographic reference models, source/release records, import tooling, and the approved 1404 dataset are implemented.
- The approved geographic release is imported: 31 provinces and 1,481 cities.
- Public read-only Province and City APIs are implemented.
- The CustomerAddress model and customer address APIs are implemented.
- The real primary database `medisa_db` must be preserved. The guarded migration `addresses.0002_replace_address_line_with_district_and_street` has **not** been applied to that database; do not bypass its guard or apply it without separate review and explicit approval.

## Actual public geographic API

| Method | Endpoint | Behavior |
|---|---|---|
| GET | `/api/v1/locations/provinces/` | Public list of active provinces |
| GET | `/api/v1/locations/cities/` | Public list of active cities; optional `province_id` query parameter |

Both endpoints are read-only and paginated. Cities are limited to active cities belonging to active provinces. The city response includes `id`, `name`, and `province_id`.

## Actual customer address API

| Method | Endpoint | Behavior |
|---|---|---|
| GET, POST | `/api/v1/account/addresses/` | List or create the authenticated customer's addresses |
| GET, PATCH, DELETE | `/api/v1/account/addresses/{id}/` | Retrieve, partially update, or delete an owned address |
| POST | `/api/v1/account/addresses/{id}/set-default/` | Set an owned address as default |

These endpoints require an active customer session. Address lookups are scoped to the authenticated customer; foreign or missing IDs are not disclosed. State-changing requests retain session/CSRF protections.

## Actual address data contract

- `CustomerAddress` stores a City foreign key; Province is derived from `city.province`.
- Current address text fields include `district` and `street` (not the former `address_line` field).
- The API accepts `city_id`; `province_id` is optional on create/update only for city/province consistency validation. A province without a city is rejected.
- The response contains nested `city` and `province` objects, the effective recipient phone, and address/default/timestamp fields.
- Customer ownership and `is_default` are server-controlled.
- Optional fields support explicit clearing; a missing PATCH field remains unchanged.
- Default-address operations use transactional customer-first locking and a conditional unique database constraint. When the default is deleted, the oldest remaining address (then lowest primary key) is promoted.

## Verification and source of truth

The current implementation is defined by:
- `backend/locations/views.py` and `backend/locations/serializers.py`
- `backend/addresses/models.py`
- `backend/addresses/serializers.py`
- `backend/addresses/services.py` and `backend/addresses/views.py`
- `backend/config/api_urls.py`
- Corresponding tests in the `locations` and `addresses` apps

For current behavior, consult those files and their tests rather than treating the original pre-implementation proposal below as an API reference.
