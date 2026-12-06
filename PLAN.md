# MEDISA — Project Plan

Last updated: 2026-12-06

## Project Overview

MEDISA (مدیسا) is a Persian-language, right-to-left (RTL) women's fashion e-commerce store for customers in Iran.

- Backend: Python 3.14, Django 6.1, Django REST Framework
- Database: PostgreSQL 18
- Frontend: React, TypeScript, Vite (implemented; shared auth state and Vite development proxy)
- Authentication: Iranian phone number + OTP, Django sessions and CSRF
- Localization: Persian (Farsi), RTL; timezone: Asia/Tehran
- Deployment architecture: same-origin frontend/API; no JWT or bearer-token authentication

## Phase 1 — Backend Foundation

**Status: Completed**

- [x] Task 1 — Django project, PostgreSQL configuration, and custom phone-based User model.
- [x] Task 2 — Environment-variable loading and validation; environment-driven allowed hosts and database/email settings.
- [x] Task 3 — Pinned backend dependencies and project documentation.
- [x] Task 4 — Iranian phone normalization, Persian/Arabic-Indic digit support, and canonical E.164 storage.
- [x] Task 5 — Secure phone-based Django admin and staff/customer password handling.
- [x] Task 6 — DRF foundation: SessionAuthentication, global IsAuthenticated default, JSON-only rendering, pagination, throttling, versioned `/api/v1/` routes, and public health endpoint.
- [x] Task 7 — Persian localization and Asia/Tehran timezone.

## Phase 2 — Authentication and Customer Accounts

**Status: Completed**

### Task 8 — Accounts API

- [x] CSRF bootstrap: `GET /api/v1/auth/csrf/`.
- [x] Current-user endpoint: `GET /api/v1/auth/me/`.
- [x] Session logout: `POST /api/v1/auth/logout/`.
- [x] SessionAuthentication and CSRF protection; no JWT or token authentication.

### Task 9 — OTP Authentication

- [x] OTP challenge and throttle persistence, keyed HMAC digests, key validation, and history cleanup.
- [x] SMS provider abstraction, development console provider, and Kavenegar provider integration.
- [x] OTP request and verification endpoints: `POST /api/v1/auth/otp/request/` and `POST /api/v1/auth/otp/verify/`.
- [x] Six-digit codes, 120-second expiry, maximum five incorrect attempts, and 60-second resend cooldown.
- [x] Phone and IP rolling-window limits, enforced together.
- [x] Customer creation/reuse after successful verification and Django session login.
- [x] Staff, superusers, and inactive users are excluded from customer OTP login.
- [x] Same-origin SPA/API architecture with session cookies and CSRF; JWT is not used.

## Phase 3 — Geographic Data and Customer Addresses

**Status: Completed in code and tests; one guarded database migration remains unapplied**

### Task 10A — Geographic reference data

- [x] Separate `locations` app with Province, City, versioned GeographicDataRelease, and source-record models.
- [x] Versioned 1404 source data stored in `backend/data/1404/iran.csv`; source workbook retained at `backend/data/geo_1404.xlsx`.
- [x] Import scope: provinces (source DivisionType 1) and independent cities (source DivisionType 5); urban areas (type 7) excluded.
- [x] Source identifiers retained as strings in source-record tables; MEDISA uses independent primary keys.
- [x] Read-only dry-run and validated, atomic, idempotent import commands.
- [x] Approved 1404 release imported and verified: 31 provinces and 1,481 cities.
- [x] Release provenance and SHA-256 recorded; legitimate duplicate city names are supported.

### Task 10B — Customer address model

- [x] Separate `addresses` app and `CustomerAddress` model linked to the customer User and City.
- [x] Province is derived through City and is not stored separately on CustomerAddress.
- [x] Default-address uniqueness constraint and address normalization/validation.
- [x] Current model fields include district and street.
- [ ] Apply the guarded migration `addresses.0002_replace_address_line_with_district_and_street` to the existing primary database only after a separate data review and explicit approval. It is intentionally not treated as applied.

### Task 10C — Public geographic APIs

- [x] Public read-only province list: `GET /api/v1/locations/provinces/`.
- [x] Public read-only city list: `GET /api/v1/locations/cities/`, optionally filtered by `province_id`.
- [x] Active-record filtering, deterministic ordering, pagination, and input validation.

### Task 10D — Customer address API

- [x] Customer address list/create: `GET, POST /api/v1/account/addresses/`.
- [x] Address retrieve/update/delete: `GET, PATCH, DELETE /api/v1/account/addresses/{id}/`.
- [x] Set default address: `POST /api/v1/account/addresses/{id}/set-default/`.
- [x] Active-customer permissions, ownership scoping, server-controlled fields, validation, and Persian-compatible text normalization.
- [x] Province/city consistency validation; province is derived from the selected city.
- [x] Default-address lifecycle, transactional customer-first row locking, and PostgreSQL concurrency tests.
- [x] Task 10 implementation merged into `main` in commit `d52dae0`.

## Phase 4 — Frontend Foundation

**Status: Completed — Frontend foundation, page UIs, and authentication integration**

- [x] Initialize React + TypeScript + Vite in `frontend/`.
- [x] Establish the MEDISA design tokens and responsive component foundation.
- [x] Implement Persian RTL document/layout behavior and typography.
- [x] Add application routing and shared layouts.
- [x] Build login/OTP screens and authenticated application flow.
- [x] Integrate same-origin Django session cookies and CSRF bootstrap.
- [x] Add frontend environment/configuration and development workflow without introducing unnecessary CORS or token auth.
- [x] Real Django + Vite integration test verified on 2026-12-05: new-customer OTP registration, session persistence after reload, and logout through the Vite development proxy; no mock/fetch stub.

Brand direction:
- Tagline: «استایل تو، امضای تو»
- Audience: women
- Palette: `#272727`, `#F4EFE8`, `#D6A6A6`, `#A9B7A1`, `#FFFFFF`
- Language and layout: Persian, RTL
- Visual direction: modern, scalable catalog, cost-conscious implementation

## Phase 5 — Store Core

**Status: Planned — store-domain backend APIs. Frontend page UIs exist for Home, Catalog, Search, Product, Cart, Wishlist, Checkout, and Account, but they are not yet connected to real product/cart/wishlist/checkout/order data.**

- [ ] Product catalog and categories.
- [ ] Product attributes, variants, and inventory.
- [ ] Search, filtering, and sorting.
- [ ] Shopping cart.
- [ ] Checkout and order creation/history.
- [ ] Immutable delivery-address snapshot at final order submission.

## Phase 6 — Commerce and Operations

**Status: Planned**

- [ ] Payment gateway integration.
- [ ] Shipping and delivery workflows.
- [ ] Discounts and promotional codes.
- [ ] Content management and administration workflows.
- [ ] Production deployment, monitoring, backups, and operational hardening.

## Verification and Repository State

- Latest recorded full backend test run: **323 tests passed** using the isolated test runner and the separate `test_medisa_db` database.
- Latest recorded real frontend/backend auth integration test (2026-12-05): successful new-customer OTP registration, session persistence after reload, and logout using the real Django backend and real Vite frontend; no mock or fetch stub was used.
- Staff/superuser OTP customer login remains intentionally denied. An earlier failed test was caused by using a staff/superuser number; the challenge was consumed and login was rejected by design, not by an OTP defect.
- Migration consistency check: `makemigrations --check --dry-run` reported no changes at the latest recorded verification.
- Existing primary database `medisa_db` must be preserved; tests run against the separate test database.
- Geographic 1404 data was imported and verified; do not rerun the import during routine development.
- Latest `main` commit: `492bedd` — `docs: clarify Task 10 design history versus as-built contract`.
- Frontend is implemented; product/catalog/search/cart/wishlist/checkout/order backend integration remains pending. The frontend customer-address page and production same-origin deployment are not yet implemented or verified.
- Frontend/auth implementation and these documentation updates are currently uncommitted in the active worktree.
- Current project worktree may contain local, untracked user files; do not delete or stage them as part of unrelated tasks.

## Project Safety Rules

1. Preserve the existing PostgreSQL database `medisa_db`; never reset, drop, or recreate it.
2. Keep the real `backend/.env` private and never commit its contents.
3. Run automated tests only with `manage_isolated_tests.py` against `test_medisa_db`; never run tests against the primary database.
4. Never run production migrations or geographic data imports without explicit approval.
5. Review code and migration changes before applying them.
6. Do not change the custom User model, existing migrations, or authentication architecture outside an explicitly approved task.
7. Keep authentication session-based with CSRF; do not introduce JWT or token authentication.
8. Do not commit or push without explicit instruction.
9. Keep source datasets and import provenance versioned; do not fetch geographic source data at runtime.
10. Do not mark an API or workflow complete until implementation and tests verify it.
11. Preserve user-created untracked files; do not clean the working tree indiscriminately.


## Decision Register and Anti-Duplication Rules

### Source of truth

- This file is the project-level source of truth for approved MEDISA plans, constraints, and decisions.
- Before proposing a new decision, review this plan and relevant prior decisions. Check the current implementation and tests whenever the topic concerns an existing feature.
- Do not ask the user to approve a decision that is already recorded.
- If a proposal overlaps with an existing decision, identify the overlap instead of presenting it as new.
- If the approved design, this plan, and the implementation appear inconsistent, report the discrepancy and request clarification before proposing code changes.

### Decision status

Every significant decision must be clearly classified as one of:

- **Approved — Design Only:** the approach is approved, but implementation is not authorized.
- **Approved — Implementation Authorized:** the user explicitly authorized implementation.
- **Implemented — Not Yet Verified:** code exists, but required verification is incomplete.
- **Implemented — Tested and Verified:** implementation and relevant tests have been verified.
- **Superseded:** replaced by a later, explicitly approved decision.

Design approval must never be interpreted as permission to modify code, migrations, configuration, or data.

### OTP — approved design and existing implementation

The following are part of the approved Task 9 contract and are already recorded as implemented in the Task 9 checklist above. Do not reopen them as new questions:

- Six-digit OTP codes.
- Code validity is 120 seconds, measured from code generation.
- Resend cooldown is 60 seconds.
- Maximum five incorrect attempts per challenge; the challenge becomes invalid after the fifth incorrect attempt.
- Each code can be used only once.
- Only one active challenge exists per phone number; issuing a new code invalidates the previous challenge.
- Successful verification consumes the challenge.
- New customer accounts are created only after successful OTP verification, with minimal customer information and customer-level privileges.
- Existing eligible customers can authenticate through the OTP flow; staff, superusers, and inactive users cannot use customer OTP login.
- Successful verification establishes a Django session. Session cookies and CSRF protection remain in use; JWT/bearer-token authentication is not part of this architecture.
- Responses for registered and unregistered phone numbers must not disclose account existence. Their response message and structure must be the same, and response timing should be sufficiently similar to reduce account enumeration.
- Phone and IP rolling-window quotas are enforced together for OTP requests and the verification flow, according to their separately defined scopes.

### Additional verification-abuse control — approved design, implementation status to verify

A later design discussion approved an additional failed-verification limit:

- Maximum 10 incorrect OTP verification attempts per phone number in a rolling one-hour window.
- Once the limit is reached, OTP verification for that phone is temporarily blocked.
- Verification becomes available again when the number of failed attempts remaining in the rolling one-hour window falls below the limit.
- This restriction applies only to OTP verification. It must not disable the customer account or ordinary access to the store.
- The failed-attempt history must not be reset merely by issuing a new OTP code.

**Status:** Approved — Design Only, unless and until the implementation is inspected and verified. Do not claim this additional per-phone failed-attempt limit is implemented merely because it was approved.

Do not confuse request quotas with failed-code-attempt limits. In particular, an IP request quota is not automatically an OTP verification-failure quota. Preserve the distinct scopes and windows of all existing phone and IP throttles. If their exact numeric values are needed, inspect the current throttling implementation and its tests rather than inferring or copying values from a different quota.

### Phase 5 security decision history

The security design decisions approved during Phase 5 discussions remain design decisions unless implementation was separately authorized and verified. They include sensitive customer-data access and export controls; audit logging and retention; temporary access restrictions and independent reviews; monthly security reporting and escalation; and the lifecycle, oversight, access, export, retention, and corrective-action requirements for Critical security-alert reports.

Do not re-propose individual controls from these approved areas as new decisions. Consult the detailed approved decision history before extending or changing any of them. Where the full detail is not present in this plan, add it to a dedicated linked decision register rather than relying on conversational recollection.

### Recording future decisions

For each newly approved material decision, record:

1. The exact decision and its scope.
2. Its status (design approval versus implementation authorization).
3. Related existing decisions and any superseded rule.
4. Any implementation and verification evidence, only after it exists.

Do not mark a feature implemented, tested, or verified without repository evidence.


## Consolidated Decision Register — Recent MEDISA Design Discussions

Last consolidated: 2026-12-06

This section records decisions consolidated from the recent project discussions and the Store Core architecture summary supplied by the user. Unless a subsection explicitly says otherwise, these are **Approved — Design Only**. They do not authorize implementation, migrations, database writes, or changes to existing code. Existing implementation status must be checked separately.

### A. Store Core — approved architecture (design only)

#### Business and catalog structure

- MEDISA is the retailer/store brand, not the manufacturer. The store sells products from multiple brands.
- Scarves are the core product category. Hats, bags, and accessories are also in scope.
- The category system must allow future categories to be added through administration without code changes.
- Categories are hierarchical and support subcategories. Category management (create, edit, manage) is through the React administration interface.
- Brand association is optional for a product. Each brand has its own storefront page; brands are managed through the React administration interface.
- Collections are independent of the category hierarchy. Examples include newest products, summer selections, and special offers. Administrators can create and manage collections.
- Material, color, pattern, and season are primarily product attributes, not categories.

#### Products and variants

- Product holds the common product information: name, description, category, and optional brand.
- A product can have multiple independently sellable variants.
- Every sellable variant has its own identifier and SKU, and its own inventory.
- A product with no meaningful color/size variation still has one variant.
- Cart and wishlist lines refer to a specific variant, not only to the parent product.
- Variant selection (such as color, size, and other selected specifications) must be preserved through cart and purchase flows.

#### Dynamic attributes

- Product attributes are configurable through administration; adding an attribute must not require a code change.
- Attributes can be assigned to one or more categories.
- Each attribute can independently be configured as displayable and/or filterable.
- Examples: scarf — material, dimensions/cut, stitching type; hat — material, size, shape; bag — material, dimensions, strap type.

#### Product media

- Each product has its own image gallery, with a designated primary image and secondary images.
- An image may be associated with a specific variant.
- Image ordering is configurable.
- Uploading, ordering, and deleting images are managed through the React administration interface.
- Version one stores media on the application server. The design should permit migration to cloud/object storage later without redesigning the product domain.

#### Pricing, discounts, and inventory

- Base price is defined at product level.
- A variant may override the product base price; absent an override, the product price is used.
- Discounted pricing is managed separately and may have start and end dates.
- Inventory is tracked per variant.
- Adding an item to a cart does not change inventory.
- Inventory is reserved for a limited period when an order is created and enters the payment stage.
- Inventory is released after failed payment, order cancellation, or reservation expiry.
- **The exact reservation duration is unresolved.**
- **The precedence/interaction between a variant-specific price and a product-level discount is unresolved.**

#### Publication and out-of-stock behavior

- Product publication states are Draft, Published, and Archived.
- Draft products are not shown in the storefront; Published products are shown; Archived products are not shown.
- Archiving is non-destructive: the product and its historical records are retained.
- Out-of-stock products remain visible in storefront listings and search, carry an out-of-stock label, and cannot be added to cart.
- When inventory is replenished, the product becomes purchasable automatically, subject to its publication state.
- The optional “in-stock only” filter is available to customers and is off by default.

#### Search, filtering, and sorting

- PostgreSQL is the version-one search/filter foundation; a separate search service such as Elasticsearch is not required for the first version.
- Search covers product name, brand, and category.
- Filters include category, brand, price, color, material, configured filterable attributes, and optionally in-stock-only.
- Sorting includes newest, lowest price, and highest price.
- Persian search quality can be enhanced in a later iteration.

#### Storefront and administration access

- Public storefront browsing does not require login: customers can view products, categories, brands, and use search/filter.
- A dedicated React administration interface is the primary store-management UI.
- The administration interface manages products and variants, inventory and prices, images, categories and attributes, brands and collections, publication state, and customer reviews.
- Django REST Framework provides the administrative APIs.
- Django Admin may remain available as a technical/support tool; it is not a replacement for the planned React administration interface.

#### Cart and wishlist

- Each cart item and wishlist item references a specific variant.
- Selected variant options must be retained.
- The server revalidates current price and stock during purchase; client-displayed values are not authoritative.
- **Guest versus authenticated cart persistence/merging policy is unresolved.**
- **Guest wishlist policy and persistence are unresolved.**
- Other exact cart/wishlist retention and access rules remain to be specified; do not infer them.

#### Orders and immutable snapshots

At order submission, the order must preserve purchase-time data independently of later catalog/customer edits.

- Product snapshot: product name and brand, product image, SKU and variant specifications, quantity, unit price at purchase time, discount, and final amounts.
- Delivery-address snapshot: recipient name and details, phone number, province, city, full address, and postal code.
- Later changes to a product, price, image, variant, or customer address must not alter historical orders.
- **The full order lifecycle, payment and delivery state machine, and exact reservation/checkout boundaries remain to be designed.**

#### Ratings and reviews

- Ratings use a 1–5 star scale.
- The storefront displays average rating and rating count.
- Only actual purchasers may submit a review, and the associated order must have reached Delivered. Successful payment alone is insufficient.
- A customer has one active review per product and may edit that review.
- Reviews are attached to the parent product, not to a specific variant.
- Staff approval is required before publication. Staff may reject or hide inappropriate reviews.
- Published eligible reviews display a “verified purchaser” indicator.

#### Conceptual data model and implementation boundary

The agreed conceptual entities include Category, Brand, Collection/CollectionItem, Product, ProductVariant, ProductImage, Attribute, ProductAttributeValue, Inventory, CartItem, WishlistItem, CustomerOrder, OrderItem, order address snapshot, ProductReview, and Customer. The supplied diagram is conceptual only: Django model definitions, relationship cardinalities, deletion behavior, uniqueness constraints, and exact snapshot schema still require detailed database design.

**Status:** Approved — Design Only. No Store Core Django models or APIs are implied to exist merely by recording this architecture.

### B. Store Core — explicitly unresolved decisions

Do not silently choose defaults or reopen already-approved architecture. The following details remain open:

1. Inventory reservation duration.
2. Whether one product may belong to multiple categories.
3. Exact precedence between variant-specific price and product-level discount.
4. Allowed/valid combinations of variant dimensions such as color and size.
5. Guest and authenticated cart persistence, access, and merge behavior.
6. Guest wishlist support and persistence.
7. Production media storage and delivery details beyond the version-one server-storage decision and future cloud portability.
8. Complete order/payment/shipping/delivery lifecycle.
9. Related-product selection and management rules.

### C. Order invoices — approved design (design only)

- Every order must have an invoice that the customer can view and print.
- The invoice includes order number, customer information, purchased line items and quantities, prices, discounts, shipping cost, tax, and final payable total.
- The invoice is issued after order creation.
- The issued invoice record/version is immutable; subsequent changes must not rewrite an already-issued invoice.
- This is an approved design requirement, not evidence that invoice models, rendering, or APIs have been implemented.

### D. Phase 5 security — additional precise decisions

These controls remain **Approved — Design Only** unless separately implemented and verified.

#### Restrictions on sensitive-data exports and review

- For each active restriction on creating sensitive-data exports, the affected user may have only one pending review request at a time.
- A new review request may be submitted after the previous request has received a decision.
- A restriction on creating sensitive-data exports is lifted only after the Technical Administrator confirms that the suspicious-behavior cause has been addressed.
- Such a restriction must not expire or be removed automatically merely because time has passed.

#### Critical security-alert reporting and escalation

- Alert the Store Manager when there is a monthly increase in restrictions on access to final Critical security-alert reports, or an increase in unauthorized access attempts.
- These alerts follow the same lifecycle as other security alerts: New, Under Investigation, Reviewed, Requires Corrective Action, and Closed.
- Every status transition and follow-up must record the responsible person, timestamp, and notes.
- Existing approved requirements concerning independent review, separation of duties, final-report access/export controls, retention, and corrective action remain in force; they must not be proposed again as if new decisions.

### E. Geographic reference-data/import work — recent discussion constraints and evidence

This subsection records the recent geographic-data discussion separately from the Store Core design. It does not authorize a production import or migration.

- The 1404 source CSV dry-run reported 105,475 rows, 31 provinces, and 1,481 independent cities.
- The reported source SHA-256 is `e91f31a9f0882e4e212efe138d2bd0c2518c1d63b51abd27399bf344e5db6269`.
- The dry-run was read-only and wrote no records.
- Duplicate city names can represent distinct source records; they must not be merged or deleted merely because their names match.
- If `source_id` and `source_code` resolve to different internal records, the comparison must report the explicit reason `source_id_and_source_code_point_to_different_internal_records`, include both internal IDs, and require human review. Do not silently select, merge, or delete either record.
- The user authorized only exact `YYYY-MM-DD` date validation and database-protection tests in the referenced limited change; Import logic and models were not to be changed under that authorization.
- The focused Import-command test run reported 12 passing tests. Subsequent recorded full-suite counts varied during the work (including 266 and 272); use the latest verified test output rather than treating an intermediate count as current.
- The primary database `medisa_db` must be preserved. No production geographic import or migration is authorized by these discussions.
- The three environment variables `MEDISA_OTP_HMAC_KEY`, `MEDISA_OTP_HMAC_KEY_ID`, and `MEDISA_IP_HMAC_KEY` were reported absent at the time. Do not create temporary/fake keys, expose or modify the real `.env`, or run a production comparison that depends on those keys without a separately approved safe configuration.
- A separate `geographic_readonly_settings.py` approach was proposed in discussion but was not recorded as user-approved; do not treat that proposal as an approved implementation decision.

**Important reconciliation note:** The existing Phase 3 checklist above describes geographic data as imported and verified, while the recent discussion evidence summarized here describes a read-only dry-run and explicitly says no production import had occurred at that point. Before relying on either statement for an operational action, reconcile it against current repository/database evidence. Do not rerun imports or migrations as part of this documentation update.

### F. Implementation sequence — Store Core

The agreed high-level sequence is:

1. Finalize catalog models: Category, Brand, Product, and Variant.
2. Design dynamic attributes.
3. Design product images and media storage.
4. Design pricing, discounts, and inventory.
5. Design Collections, search, and filtering.
6. Implement public catalog APIs.
7. Implement administration APIs and the React store-management interface.
8. Design and implement cart and wishlist.
9. Design and implement orders, inventory reservation, and immutable snapshots.
10. Implement ratings and reviews.
11. Connect the existing React storefront pages to real APIs and perform end-to-end integration tests.

The existing account, OTP, address, and geographic foundations are not to be rewritten as part of Store Core. Store Core is the next domain expansion, not a rewrite of completed foundations.

### G. Anti-duplication and evidence rule for these decisions

- Treat the Store Core, invoice, and Phase 5 security decisions above as already approved at the design level. Do not ask the user to decide them again.
- Ask only about items explicitly listed as unresolved, and only when they become necessary for the next design/implementation step.
- Before implementation, inspect existing models, APIs, migrations, tests, and frontend pages. Identify what already exists and what is still only a design.
- Never infer implementation authorization from design approval.
- Record later clarifications as amendments and mark superseded decisions explicitly; do not erase decision history.


## Master Phase Roadmap and Approval Status

Last reviewed: 2026-12-06

This is the authoritative phase-level status summary. A phase appearing in a roadmap does not by itself mean that its full scope or implementation has been approved.

### Status vocabulary

- **Completed — Implemented and Verified:** implementation and relevant verification evidence are recorded.
- **Approved — Design Only:** the user approved the design direction; implementation is not authorized by that approval.
- **Approved — Implementation Authorized:** the user explicitly authorized implementation of the stated scope.
- **Planned — Not Yet Approved:** a proposed future phase or feature; neither its full design nor implementation is approved.
- **Open Decision — Not Approved:** a detail has deliberately been left undecided. Do not choose a default without approval.
- **Requires Evidence Reconciliation:** existing notes conflict or current repository/database state must be inspected before making an operational claim.

### Phase 1 — Backend Foundation

**Status: Completed — Implemented and Verified (per recorded project history).**

Scope: Django and PostgreSQL foundation; custom phone-number User model; Iranian phone normalization and E.164 storage; environment validation and private environment file; pinned dependencies and documentation; secure phone-based Django Admin; DRF foundation, session authentication, permissions, JSON-only API, pagination/throttling, versioned routes and public health endpoint; Persian localization and Asia/Tehran timezone.

Tasks 1–7 are recorded as completed. Do not reopen or repeat them without evidence of a defect or an explicitly scoped change.

### Phase 2 — Authentication and Customer Accounts

**Status: Completed — Implemented and Verified (per recorded project history).**

Scope: Accounts API (CSRF bootstrap, current-user/profile, logout); OTP request and verification; challenge persistence and HMAC protection; SMS provider abstraction, development console provider and Kavenegar integration; customer creation only after successful OTP verification; minimal customer profile and customer-level access; Django session cookies and CSRF; no JWT/bearer tokens; staff, superusers and inactive users excluded from customer OTP login; anti-enumeration behavior for registered/unregistered numbers.

Existing OTP parameters and the distinction between request quotas and failed-code attempts are recorded in the OTP decision register. The additional limit of 10 incorrect verifications per phone in a rolling hour is **Approved — Design Only**; inspect implementation and tests before claiming it is implemented.

Do not ask again about already-approved OTP parameters or change the authentication architecture without separately authorized scope.

### Phase 3 — Geographic Reference Data and Customer Addresses

**Status: Implemented in code/tests, with guarded migration and data-state items requiring separate review.**

Scope: Province/City reference models and versioned source provenance; provinces (source DivisionType 1) and independent cities (type 5), excluding urban areas (type 7); source identifiers retained as strings and MEDISA primary keys independent; legitimate duplicate city names preserved; read-only dry-run, validation and atomic/idempotent import design; public province/city APIs; customer address CRUD and set-default APIs; ownership and permission checks; normalization; province/city consistency; concurrency safeguards; province derived through City.

**Guarded / not authorized:** applying addresses.0002_replace_address_line_with_district_and_street to the primary database requires separate data review and explicit approval. Any production migration or repeat geographic import also requires explicit approval. Do not rerun imports during routine development.

**Requires Evidence Reconciliation:** the earlier Phase 3 checklist says the 1404 dataset was imported and verified (31 provinces / 1,481 cities), while a later discussion records a read-only dry-run with no writes. Reconcile this against repository and database evidence before making an operational claim. Neither statement authorizes an import. Preserve medisa_db.

### Phase 4 — Frontend Foundation

**Status: Completed — Frontend foundation and authentication integration verified; some page-level work remains.**

Scope: React + TypeScript + Vite; MEDISA design tokens and responsive foundation; Persian RTL and typography; routing and shared layouts; login/OTP screens; shared authentication state; same-origin Django session/CSRF integration; Vite development proxy; real frontend/backend OTP registration, session persistence after reload and logout test.

Brand decisions: tagline «استایل تو، امضای تو»; women’s audience; palette #272727, #F4EFE8, #D6A6A6, #A9B7A1, #FFFFFF; Persian/RTL; modern, scalable catalog and cost-conscious implementation.

**Remaining/unverified:** customer address page and production same-origin deployment are not recorded as complete. Existing Home, Catalog, Search, Product, Cart, Wishlist, Checkout and Account page UIs do not mean their real commerce APIs exist or are integrated.

### Phase 5 — Store Core

**Status: Approved — Design Only; implementation not authorized by design approval.**

The approved design is detailed in “Consolidated Decision Register — Recent MEDISA Design Discussions”, sections A, B and F. It includes:
- Multi-brand retail model; scarves as the core category, with hats, bags and accessories.
- Hierarchical, dynamically managed categories; optional brands; independent collections.
- Products and independently sellable variants with SKU and per-variant inventory.
- Configurable category-linked attributes with display/filter flags.
- Product galleries, primary/secondary images, optional variant association and ordering.
- Product/variant pricing, timed discounts, stock, publication states and out-of-stock behavior.
- PostgreSQL-based first-version search, filtering and sorting.
- Public storefront and React administration interface backed by DRF.
- Variant-based cart and wishlist.
- Immutable product and delivery-address snapshots in orders.
- Moderated verified-purchaser reviews with 1–5 ratings.
- Customer-viewable, printable and immutable issued order invoices.

The Store Core sequence is recorded in section F. Existing account, OTP, address and geographic foundations are not to be rewritten as part of this phase.

**Open / not approved:** inventory reservation duration; product-to-category cardinality; variant-price/discount precedence; valid variant combinations; guest/authenticated cart persistence and merge policy; guest wishlist policy; production media delivery details; complete order/payment/shipping/delivery state machine; related-product selection rules. See section B.

### Phase 6 — Commerce and Operations

**Status: Planned — Not Yet Approved.**

These are roadmap candidates, not approved scope or implementation authorization:
- Payment gateway integration.
- Shipping, fulfillment and delivery workflows.
- Discounts, coupons and promotional-code operations beyond the approved Store Core pricing concepts.
- Broader content management and operational administration.
- Production deployment, monitoring, backups and operational hardening.

Provider choices, business rules, integrations, sequence, acceptance criteria and release boundaries are not approved in the available decision history. Do not select providers or implement these items without separate design review and explicit authorization.

### Phase 7 — Post-launch Improvements and Scale

**Status: Proposed — Not Yet Approved; placeholder only, not a committed phase.**

Potential future topics mentioned as extensibility directions, not approved deliverables:
- Advanced Persian-language search relevance.
- Migration from server-local media storage to cloud/object storage.
- Additional catalog discovery and recommendation capabilities, including related-product rules.
- Further performance/scaling improvements if measured needs justify them.

No commitment, scope, architecture, budget, provider or implementation approval is recorded. Each item requires its own proposal and approval.

### Cross-cutting Security, Privacy and Governance

**Status: Approved — Design Only for recorded controls; implementation status is not established by these discussions.**

This is a cross-cutting workstream, not a newly numbered implementation phase. Its approved design is recorded in the Phase 5 security decision history and section D above, including:
- Sensitive customer-data access/export controls, least privilege, masking, audit history and retention.
- Detection of suspicious export/access behavior and temporary restrictions.
- One pending review request per affected user for an active sensitive-export restriction.
- Lifting an export restriction only after the Technical Administrator confirms the suspicious cause is addressed; no automatic time-based expiry.
- Independent review, separation of duties, escalation and corrective-action tracking.
- Monthly alerts to the Store Manager for increases in restrictions on access to final Critical security-alert reports or unauthorized access attempts.
- Alert lifecycle: New, Under Investigation, Reviewed, Requires Corrective Action, Closed.
- Every status transition and follow-up records responsible person, timestamp and notes.
- Previously approved safeguards for final Critical report access, export and retention.

Do not re-propose these controls as new decisions. Do not claim they are implemented until repository evidence and tests establish that status. Exact rollout sequencing, affected applications and implementation milestones remain unapproved unless separately recorded.

### Items Not Approved / Open Across the Roadmap

Unless a later explicit decision is recorded, treat the following as **Not Approved / Open**, not as defaults:
- All unresolved Store Core items listed in section B.
- Exact payment, shipping, delivery, refund, cancellation and order-state workflows.
- Payment gateway, shipping, cloud storage, analytics, monitoring or other third-party provider choices not already implemented and verified.
- Production rollout dates, hosting topology, infrastructure sizing and deployment provider.
- Additional post-launch features and any new phase beyond the roadmap candidates above.
- Any implementation, migration, production import, production data change or security-policy enforcement that has only received design approval.

### Phase Transition and Approval Gates

Before moving a planned phase into implementation:
1. Review this plan and relevant decision history to avoid duplicate questions.
2. Inspect current code, migrations, tests, frontend pages and operational evidence.
3. Separate approved decisions from open and unapproved items.
4. Present only unresolved decisions necessary for the next bounded work package.
5. Obtain explicit implementation authorization for the exact scope.
6. Review proposed code and migration changes before applying them.
7. Run tests only through the isolated test workflow against test_medisa_db.
8. Verify behavior and update phase status with commit/test evidence.
9. Obtain explicit permission before production migrations, geographic imports or any action affecting medisa_db.
10. Obtain explicit instruction before committing or pushing changes.

A roadmap item must never be marked approved merely because it appears in a suggested sequence. Unapproved proposals must remain visibly labeled **Planned — Not Yet Approved** or **Open Decision — Not Approved**.
