# MEDISA — Project Plan

Last updated: 2026-12-10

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
- Production import status: evidence reconciliation required. The recorded read-only dry-run reported 31 provinces and 1,481 independent cities but wrote no records. A separate record claims the release was imported; verify this against repository and database evidence before marking the import complete.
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

## Phase 5 — Store Core and Frontend Commerce

**Status: Phase 5.1–5.3 implementation is merged into `main`. Phase 5.4 administration is in progress; Admin Foundation is complete and Operational Modules are next.**

### Phase 5.1 — Product Catalog

- [x] Product and category domain, brands, collections, configurable attributes, variants, pricing, and product/variant media.
- [x] Catalog integrity constraints and PostgreSQL enforcement for cross-table primary product media.

### Phase 5.2A — Inventory

- [x] Multi-warehouse inventory balances, immutable stock movement ledger, stock adjustments, and condition tracking.
- [x] Inventory reservations, warehouse transfers, partial receipts, and shortage reconciliation.
- [x] Database integrity safeguards and isolated concurrency/integrity tests.

### Phase 5.2B — Cart, Checkout, Orders, and Payments

**Status: Completed — merged into `main`, implemented and verified.**

- [x] Customer and guest carts, cart merging, server-side price calculation, and idempotent checkout.
- [x] Order creation with immutable product, variant, and delivery-address snapshots.
- [x] Single-warehouse order allocation and concurrency-safe inventory reservations with expiry and release handling.
- [x] Online payment adapter/callback workflow, card-to-card receipt submission and review, and COD confirmation/collection workflows.
- [x] Payment/order event history, PostgreSQL integrity guards, staff administration, and isolated service/API tests.

**Current boundary:** Shipping charges, taxes, discounts/promotions, fulfillment/delivery workflows, and a production-selected/configured online payment provider remain outside this completed scope. Frontend commerce API integration was subsequently implemented under Phase 5.3; complete real-browser customer-journey verification remains outstanding.

### Phase 5.3 — React Storefront Commerce Integration

**Status: Implemented and merged into `main` through PR #5. Frontend lint and production build passed; complete browser-based customer-journey verification remains outstanding.**

Implemented scope:
- [x] Public catalog APIs for categories, brands, collections, product listing/detail, search, filtering, and sorting.
- [x] Storefront integration for Home, Catalog, Search, and Product routes.
- [x] Wishlist APIs and frontend integration, including guest/customer behavior and merge support.
- [x] Guest and authenticated carts, cart item operations, and guest-to-customer cart merge.
- [x] Checkout using server-side pricing and the existing order/payment workflows.
- [x] Customer order list/detail and supported customer order/payment actions.
- [x] Customer address, geographic selection, account, authentication, and order-related storefront routes.
- [x] Staff-facing API actions for selected order cancellation, card-transfer review/receipt, COD collection, and ambiguous payment reconciliation.

**Current boundary and verification:**
- The PR #5 merge added the storefront/commerce integration to `main`. Its reported frontend lint and production build checks passed.
- The repository inspection confirms the relevant catalog, wishlist, cart, checkout, order, payment, address, and geographic routes are present.
- A complete real-browser end-to-end run covering guest-to-customer conversion through a successful order/payment lifecycle has not been established by the available evidence.
- The online gateway is not yet production-selected/configured; shipping charges, taxes, discounts/promotions, and full fulfillment/delivery workflows remain outside this phase.
- Selected staff actions exist, but they do not constitute a complete staff administration API or a React admin panel.

Preserve the existing session/CSRF authentication foundation; do not introduce JWT or redesign customer authentication as part of storefront work.

### Phase 5.4 — Dedicated React Administration Panel

**Status: In progress.** Phase 5.4A staff identity/authentication/authorization and Phase 5.4B administration APIs are complete and merged into `main` through PR #8 (merge commit `c0bd3a0`). Phase 5.4C — Admin Foundation — is complete and merged through PR #9 (merge commit `9cbf2c9`). The next implementation stage is Phase 5.4D — Admin Operational Modules. Phase 5.4E — Admin Verification — remains planned.

#### Phase 5.4A — Staff Architecture
- [x] Staff authentication, session-based access, exact Django permissions, sensitive-data audit, and independent staff sign-in throttling.
- [x] PostgreSQL-backed staff sign-in quotas and trusted-proxy handling through `MEDISA_TRUSTED_PROXY_IPS`.

#### Phase 5.4B — Administration APIs
- [x] Parts 1–6: staff authentication/permissions, audit/throttling, taxonomy/catalog, inventory/warehouses, collections/attributes, customer/address/order/payment read APIs, variants/media, and card-transfer review queue.
- [x] Merged into `main` through PR #8 (`c0bd3a0`).
- [x] Post-merge isolated backend suite: **605 tests passed**; Django checks passed; `makemigrations --check --dry-run` reported no changes.

Part 6 security and domain boundaries:
- A staff account cannot approve or reject a card-transfer receipt for an order it placed or a submission it created, including when the customer account was later promoted to staff. The guard runs before payment/order/reservation mutation.
- Every endpoint requires an authenticated active staff user and the exact Django permission for the operation.
- Variant SKU and product ownership are immutable after creation; variant deactivation must not deactivate the product's last active variant.
- Image uploads use the existing catalog image validation. Media deletion is not exposed.
- Primary-image selection is atomic and preserves the approved global rule: at most one primary image across all `ProductMedia` and `VariantMedia` records belonging to one Product. The `ProductPrimaryMedia` registry remains synchronized.
- The card-transfer queue returns only operational queue metadata. Receipt files and private card-transfer evidence remain accessible only through the existing private, permission-gated receipt endpoint.
- SessionAuthentication and CSRF remain unchanged. No JWT, model changes, migration, or primary-database operation was part of Part 6.

#### Phase 5.4C — Admin Foundation
**Status: Completed — merged through PR #9 (`9cbf2c9`).**
- [x] Staff login route at `/admin/login` using the existing session + CSRF authentication flow.
- [x] Protected `/admin` route with session-aware staff checks, loading/error handling, and customer/anonymous redirection.
- [x] Separate Persian RTL administration layout, independent of the storefront layout.
- [x] Initial admin dashboard showing the signed-in staff account's phone, role indicator, and permission count.
- [x] Keep storefront cart state scoped to the storefront; staff authentication does not merge or overwrite guest cart identity.
- [x] Manual browser verification: staff login/dashboard/logout, protected-route behavior after logout, customer denial from `/admin`, storefront/catalog/cart operation, and customer session persistence after refresh.
- [x] Operator-reported frontend lint, production build, and diff checks passed.
- [x] No backend, model, migration, database, or authentication-architecture changes in PR #9.

#### Phase 5.4D — Admin Operational Modules
**Status: Merged into `main` through PR #10 (merge commit `1fc96ed`). Runtime verification remains outstanding and is tracked in Phase 5.4E.**
- [x] Product/catalog administration page: product list, create/edit/deactivate, variants, product/variant media upload and primary-image selection, using existing APIs.
- [x] Categories, brands, collections and collection membership/ordering screens.
- [x] Attribute and option administration screens. Attribute-value assignment to products/variants is not included because no staff write API exists.
- [x] Warehouse list, inventory balances and movements, stock recording and stock-condition operations.
- [x] Warehouse-transfer lifecycle: draft, lines, dispatch, partial/full receipts and shortage closure.
- [x] Order list/detail, item and event history, staff cancellation and COD confirmation.
- [x] Payment list/detail/event history, ambiguous-payment reconciliation and COD collection.
- [x] Card-transfer review queue with permission-gated private receipt viewing and approve/reject actions.
- [x] Customer list/detail, audited sensitive-phone reveal, audited address lookup and customer order history.
- [x] Sidebar navigation, responsive administration layout and pagination for the operational modules.
- [x] Preserve the separate staff/storefront route and session boundaries; use existing staff permissions and APIs without introducing new roles or business rules.
- [ ] Runtime/build/test verification is tracked separately in Phase 5.4E.

**Known scope boundaries:** media deletion and product/variant attribute-value writes are not supported by the current staff APIs. Customer profile editing, order fulfillment/shipping/tracking, dashboard analytics, refunds/returns, discounts and review moderation are not part of these screens.

#### Phase 5.4E — Admin Verification
**Status: Next — required before declaring Phase 5.4 complete.**
- [ ] Run frontend `npm run build` (includes TypeScript project build) and `npm run lint`.
- [ ] Run backend `python manage_isolated_tests.py check`, `python manage_isolated_tests.py makemigrations --check --dry-run`, and the full isolated suite using `manage_isolated_tests.py` against `test_medisa_db`.
- [ ] Verify staff authentication, exact permission boundaries, CSRF behavior, and sensitive-data audit.
- [ ] Verify image validation, primary-image uniqueness across product and variant media, and private receipt access.
- [ ] Verify inventory, order, payment, and customer operational workflows against existing services.
- [ ] Perform real-browser integration checks against the actual backend for every admin module, including permission-denied, loading, empty and error states.
- [ ] Record exact commands, test counts, CI run links and manual scenarios before marking this phase complete.

Django Admin may remain available as a technical/support tool, not as a substitute for the React administration interface.

## Phase 6 — Commerce and Operations

**Status: Partially Approved — Selected design decisions only. Implementation remains unauthorized except for separately authorized, bounded work.**

- [ ] Payment gateway integration.
- [ ] Shipping and delivery workflows.
- [ ] Discounts and promotional codes.
- [ ] Additional content-management and operational workflows not covered by the Phase 5.4 React administration panel.
- [ ] Production deployment, monitoring, backups, and operational hardening.

## Verification and Repository State

- Phase 5.2B full backend suite: **520 tests passed** on 2026-12-07 using `manage_isolated_tests.py test --keepdb` against the isolated `test_medisa_db`; runtime 96.787 seconds. The focused Orders suite also passed (**12 tests**).
- The 50-product demo seed command was validated with `git diff --check`, Python compilation, and **232 catalog/inventory tests passed**. It was then applied successfully: 50 existing demo products reused, no new products/images/stock movements created by that run, and unrelated products left untouched.
- Read-only seed verification found 50 MED opening stock movements across 50 SKUs, 27 primary images, and no missing/mismatched ProductPrimaryMedia registry entries. The database contained 51 products in total, including one unrelated product.
- The seed command was committed and pushed in `bf2c609` (`feat: expand demo product seed to 50 products`). The latest confirmed `main` head is `9cbf2c9` (merge PR #9: Phase 5.4C Admin Foundation), pushed to `origin/main`.
- PR #5, which integrates the storefront/commerce work, is merged into `main` (merge commit observed before the seed commit: `995b015`). Its reported frontend lint and production build checks passed. The available evidence does not establish a complete real-browser end-to-end checkout/payment run.
- The current merged `main` includes Phase 5.4B staff administration APIs (PR #8), the Phase 5.4C Admin Foundation (PR #9), and Phase 5.4D Admin Operational Modules (PR #10, merge commit `1fc96ed`). Phase 5.4D implementation is merged; Phase 5.4E build, test, security, and real-browser verification is the next required gate.
- The real frontend/backend authentication integration test (2026-12-05) verified new-customer OTP registration, session persistence after reload, and logout through the actual Django backend and Vite frontend.
- Existing guarded migration `addresses.0002_replace_address_line_with_district_and_street` remains unapplied to the primary database pending separate data review and explicit approval.
- Geographic 1404 dataset import status requires evidence reconciliation. Do not rerun the import during routine development.
- Post-merge backend verification on `main` after PR #8 (2026-12-10): Django system check passed; all **605 isolated backend tests** passed using `manage_isolated_tests.py test -v 2 --keepdb`; `makemigrations --check --dry-run` reported `No changes detected`. The isolated test settings enforce the exact database name `test_medisa_db`. PR #9 added the frontend Admin Foundation only; the operator reported frontend lint, production build, diff checks, and the manual browser scenarios recorded under Phase 5.4C as passing. No production migration or test run against the primary database `medisa_db` is recorded here. Preserve `medisa_db` and the private `backend/.env`.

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

### OTP rate limits and failed-attempt controls — reconciled against the user's consolidated Word record

The final OTP reconciliation in the supplied Word document explicitly rejects a proposed limit of 10 failed verifications per phone per rolling hour. It is **not an approved rule** and must not be described as approved or implemented.

Approved rate limits recorded in the Word document:

| Scope | Rolling hour | Rolling 24 hours |
|---|---:|---:|
| OTP requests per phone number | 5 | 10 |
| OTP requests per IP address | 20 | 50 |
| OTP verification requests per IP address | 30 | 100 |

- The phone request quota, IP request quota, and IP verification quota are separate scopes and must not be conflated.
- Resend cooldown remains 60 seconds per phone number.
- Each OTP challenge allows at most five incorrect attempts; the fifth incorrect attempt invalidates that code. Issuing a new code does not erase the separate relevant request quotas.
- The Word record does not approve a separate rolling failed-verification quota per phone number. Do not add one without a new explicit decision.
- The Word record explicitly corrects a mistaken proposal that treated 20 IP attempts/hour as a verification-failure quota: it is the OTP-request quota. The verification IP quota is 30/hour and 100/day.
**Status:** These are recorded as approved design values and are reported in the Word record as already implemented. Preserve the existing implementation unless a code/test inspection identifies a discrepancy; do not infer implementation from this documentation alone.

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

- Product holds common product information: name, description, and optional brand.
- A product must belong to at least one category and may belong to multiple categories through the explicit ProductCategory relationship.
- Category hierarchy is independent of product assignment; ancestor categories are not automatically assigned to products.
- Collections are independent of categories and use the explicit ProductCollection relationship.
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

- ProductMedia stores product-level images.
- VariantMedia stores images associated with a specific product variant.
- Both media types support image ordering and primary-image designation.
- At most one primary image is allowed across all ProductMedia and VariantMedia records belonging to a product.
- PostgreSQL enforces this cross-table rule through the ProductPrimaryMedia registry and synchronization triggers.
- If a product has no designated primary image, the storefront may use the first image by position as a display fallback without modifying database state.
- Image uploading, ordering, and deletion are managed through the administration interface.
- Version one stores media on the application server. The design should permit migration to cloud/object storage later without redesigning the product domain.
- Version-one media uploads are image-only; video uploads are outside the approved Phase 5.1 scope.

#### Pricing, discounts, and inventory

- Base price is defined at product level.
- A variant may override the product base price; absent an override, the product price is used.
- Discounted pricing is managed separately and may have start and end dates.
- Inventory is tracked per variant.
- Adding an item to a cart does not change inventory.
- Inventory is reserved when an order is created and enters the relevant payment/confirmation flow; adding an item to the cart does not reserve or deduct stock.
- Reservation defaults depend on payment method: online gateway 15 minutes, card-to-card transfer 2 hours, and cash on delivery (COD) 30 minutes. The Store Manager may configure each method independently.
- Changing a configured duration does not alter existing active reservations; each reservation retains its original expiry.
- On expiry, cancellation, or unsuccessful payment, the order is canceled as applicable and the reservation is safely released. After successful payment or the defined COD confirmation milestone, the reservation no longer expires.
- Stock must never become negative. Reservation is atomic/concurrency-safe; only one customer can reserve the last available unit. Reservation release is idempotent.
- Track physical, reserved, and available stock per variant/warehouse. Every stock change (including automated reservation/release) records quantity, reason, timestamp, and actor (staff member or System).
- Product-level discounts apply by default to all variants; variant-specific discounts may also be configured. The precise precedence when a variant has its own price and both product-level and variant-level discounts apply remains an explicit open detail.
- Discount validity may have start/end dates; backend calculations are authoritative, and a discount must not produce a negative price or exceed the applicable base price.

**Discount implementation reminder (not yet implemented or fully specified):** Keep customer-facing product/variant discounts separate from promotional codes/coupons. Product-level discounts should apply to variants by default, with optional variant-specific discounts and optional validity windows. Plan product/variant discount rules as part of catalog pricing and their administration; treat promotional codes/campaigns as a separate later work package. Before implementation, resolve the open precedence rule for a variant with its own base-price override when both product-level and variant-level discounts apply. All effective prices and discount validation must remain server-authoritative. Phase 5.2B did not implement discounts or coupons; this note records future work and does not authorize implementation.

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

- Each cart item references a specific sellable variant; selected color, size, and other variant options are retained.
- Wishlist entries reference the parent product, not a specific variant. The customer chooses the desired variant when moving the product into the cart.
- Guest cart and wishlist data are stored server-side under secure random guest identifiers, not trusted as authoritative browser-side price/stock data.
- After login or registration, the guest cart and wishlist are merged into the authenticated customer's records.
- A product may appear only once in a given customer's or guest's wishlist.
- The server revalidates current price and stock during checkout; client-displayed values are not authoritative.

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

#### Data model and implementation boundary

The detailed Store Core data model has been approved for implementation in the Phase 5.1 catalog foundation package.

The catalog implementation includes Brand, Category, Collection, Product, ProductVariant, ProductCategory, ProductCollection, Attribute, AttributeOption, ProductAttributeValue, VariantAttributeValue, ProductMedia, VariantMedia, and ProductPrimaryMedia.

The implementation uses UUID identifiers for catalog entities, integer toman monetary values, image-only media uploads, and PostgreSQL constraints and triggers for critical integrity rules.

Every product must have at least one sellable variant and at least one category. Product-level and variant-level media are stored separately. A product can have multiple categories, and at most one primary image across its product-level and variant-level media.

**Implementation status:** Phase 5.1 code has been implemented and tested. Catalog migration definitions through 0005 are present and remain unapplied to the primary `medisa_db` database. Implementation and test results do not authorize production migration execution.

### B. Store Core — explicitly unresolved decisions

Do not silently choose defaults or reopen already-approved architecture. The following details remain open:

1. Exact precedence between a variant-specific price and product-level/variant-level discounts when more than one discount could apply.
2. Detailed validation and administration UX for allowed variant combinations (only administrator-defined combinations are sellable; the system must not auto-create every possible combination).
3. Production media storage and delivery details beyond version-one server storage and future cloud portability.
4. Related-product selection and management rules.
5. Detailed technical transition guards and exceptional cases across the order/payment/fulfillment state machines.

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
- The user authorized only exact `YYYY-MM-DD` date validation and database-protection tests in the referenced limited change; Import logic and models were not to be changed under that authorization.- The focused Import-command test run reported 12 passing tests. Subsequent recorded full-suite counts varied during the work (including 266 and 272); use the latest verified test output rather than treating an intermediate count as current.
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
7. Implement and verify administration APIs required by the dedicated React administration panel.
8. Design and implement cart and wishlist.
9. Design and implement orders, inventory reservation, and immutable snapshots.
10. Implement ratings and reviews.
11. Connect the existing React storefront pages to real APIs and perform end-to-end integration tests (Phase 5.3).
12. Build and verify the dedicated React administration panel against the approved APIs and permission rules (Phase 5.4).

The existing account, OTP, address, and geographic foundations are not to be rewritten as part of Store Core. Store Core is the next domain expansion, not a rewrite of completed foundations.

### H. Commerce, fulfillment, warehouse, procurement, and accounting decisions from the consolidated Word record

These decisions were explicitly marked approved/confirmed in the supplied Word document. They are **Approved — Design Only** unless a specific implementation is separately verified. They do not authorize code, database changes, or production operations.

#### Product categories, variants, price, and stock clarifications

- Each product must have at least one directly assigned category and may belong to multiple categories. Ancestor categories are derived from the hierarchical category tree; Collections remain independent and may combine products from different categories.
- Only administrator-defined sellable variant combinations exist. The system must not assume all possible color/size combinations are valid or create them automatically.
- Product-level discount is the default for all variants; variant-level discount can be configured where required. The exact precedence for overlapping product and variant pricing/discount rules remains open.
- Discount calculations and validity checks occur on the backend. A discount cannot produce a negative price or exceed the applicable base price.
- Store prices in the canonical monetary unit selected for the database; Rial/Toman conversion is presentation-only and must not mutate stored amounts.
- Stock is managed per variant and warehouse with physical, reserved, and available quantities. Every manual and automated stock movement is auditable, including actor, quantity, reason, and timestamp.
- Reservation is atomic and concurrency-safe; stock cannot become negative, and repeated release must not release the same reservation twice.

#### Payment methods and reservation windows

- Version-one payment methods include online bank gateway, card-to-card transfer with manual review, and Cash on Delivery (COD). The architecture should permit additional methods later without rewriting core order logic.
- Online gateway payment is confirmed only after server-side validation and a valid gateway inquiry. Record transaction identifier, amount, gateway, and verification result. Repeated callbacks/returns must be idempotent and must not create duplicate payments or process an order twice.
- Card-to-card: the customer can upload a receipt image and provide the last four digits of the source card, transfer amount, and transfer time. Do not collect or store full bank-card details. The order remains awaiting payment approval until an authorized operator reviews it. The operator can approve or reject with a reason; the customer may submit a replacement receipt. The stock reservation remains subject to its configured expiry even if a receipt was submitted.
- COD can be enabled/disabled by the Store Manager and limited to selected cities/regions. The Store Manager can configure a maximum COD order amount and disable that cap. COD payment remains pending until delivery and receipt of money are confirmed.
- For COD, an authorized delivery agent or order operator records the amount received, time, order, and recorder. An incomplete amount must not mark the order fully paid. Only an authorized manager may correct/cancel a receipt record; the original record remains in the audit history.
- Default reservation windows: online gateway 15 minutes; card-to-card 2 hours; COD 30 minutes. The Store Manager may configure each independently. Existing reservations retain their original expiry after settings change. After successful payment or the defined COD confirmation milestone, the reservation no longer expires.
- Payment state is independent of order/fulfillment state. Preserve the transaction and payment history; never overwrite an earlier payment or refund record.

#### Order cancellation, failed delivery, returns, exchanges, and refunds

- A customer may directly cancel before preparation begins. Once preparation has started, the customer submits a cancellation request for operator/manager review rather than canceling directly.
- An approved cancellation releases the applicable reserved stock; if money has been received, the refund workflow is initiated. Record reason, time, and approving person.
- Delivery attempts and their outcomes are recorded by an operator; the permitted number of attempts is configurable. After the allowed attempts fail, the order returns to a warehouse. Stock becomes sellable only after physical return and inspection/confirmation. Any prepaid amount is handled under the refund policy.
- Customers may request a return within a manager-configurable period measured from delivery, providing a reason and supporting images. Staff review and record approval/rejection with a reason. Stock is restored only after the item is physically received and its condition is checked. Refunds follow the refund policy, and order, return, stock, and payment histories remain linked.
- Return conditions may later be configurable by product group; this is an extensibility requirement, not a separate approved version-one rule unless explicitly scoped.
- Exchange is a version-one capability and is managed separately from return/refund. A customer submits an exchange request with reason and images; an operator performs initial review and the Store Manager makes the final approve/reject decision. The old item must be received and inspected before the replacement item is finally issued/reserved. Replacement stock is checked at finalization. Price difference is collected when the replacement costs more or refunded under the refund policy when it costs less. All stock and payment changes are recorded.
- Full and partial refunds are supported. An operator may create a refund request, but final approval belongs to the Store Manager. Record amount, reason, time, order, method, requester, and approver. This also applies to money collected through COD. Original payment/refund records are immutable and retained.

#### Fulfillment, packaging, and warehouses

- MEDISA is designed for multiple warehouses, even if the initial operation uses one. Administrators can define warehouses and a default warehouse; inventory is tracked per variant per warehouse. Support transfers, stock-in/out records, and per-warehouse inventory/value reports.
- In version one, each customer order is fulfilled from one warehouse only. The system checks the default warehouse first, then other warehouses; the Store Manager may override the automatic assignment. Do not split a single order across multiple warehouses in version one.
- Warehouse transfer is a two-stage process: record the transfer request (source, destination, variant, quantity), then confirm physical receipt at the destination. In-transit goods are not sellable at either location. Partial receipt is allowed; shortage, damage, or discrepancy is recorded. Destination stock increases only for quantities received in acceptable condition and confirmed.
- Damaged goods are held out of sale until a manager decides whether they can be repaired, returned to sellable inventory, or scrapped. The decision and all stock movements are auditable.
- Packaging records the packer and completion time. An order is not ready for courier handoff until packaging is complete.
- During packing, the responsible person checks each order line's variant, quantity, and physical condition. Packing is complete only after all lines have been checked and approved.

#### Procurement, suppliers, and cost accounting

- Supplier management is included in the approved first-version operations scope: supplier identity/contact details, purchase invoices and line items, association of each purchase line with a specific variant, quantity, purchase price, purchase discount and ancillary costs, full/partial supplier payments, supplier balances/debt, and purchase history.
- Purchase workflow has four stages: Draft (supplier/items/quantity/prices); Purchase Order (approval and supplier financial commitment); Goods Receipt (actual quantity received, including partial/incomplete receipts); Settlement (full/partial payment and remaining balance).
- Inventory increases only for goods physically received and confirmed, not merely when a purchase order is created.
- Supplier returns are supported: select the original purchase and lines, record quantity/reason/evidence, reduce inventory only after physical dispatch is confirmed, record supplier refund/credit, adjust supplier balance, and preserve cost/inventory history.
- Record cost of goods per variant and preserve cost history. At order time, snapshot the applicable cost so later purchase-cost changes do not rewrite historical order profitability.
- Moving Weighted Average is the approved cost method: each new confirmed receipt recalculates the weighted-average cost for that variant using remaining stock and the new receipt.
- Gross profit is actual selling revenue after discounts minus the cost of goods. Shipping, advertising, and operating expenses are excluded from gross-profit calculation and can be reported separately.
- Operating expenses are included in version one. Each expense records amount, category, date, description, and recorder. Categories include advertising/marketing, packaging, payroll, rent/warehouse, software/infrastructure, and other expenses. Reports distinguish gross profit from operating profit.

#### Financial reporting

- Version-one reports include sales, payments awaiting approval, amounts collected through COD, canceled orders and returns, and gross profit using cost of goods.
- Reports are filterable by date range, payment method, and order status, with Excel export.
- Financial reports and Excel/PDF exports are available to the Store Manager and authorized finance roles according to permissions. Order operators may access only invoices needed for operational duties.
- Financial and accounting records must reconcile with invoice details, including separately displayed shipping and tax.

### I. Invoice numbering, access, correction, and reporting clarifications

The invoice design in section C is expanded by the following decisions from the Word record:

- Invoice/order numbers are unique, sequentially allocated according to the approved numbering format, and never reused, including numbers assigned to canceled or voided orders/invoices.
- Invoice language is Persian. Rial/Toman conversion is performed only for display; stored monetary values remain in the canonical unit.
- Customers can view, print, and download the invoice as PDF. Access is restricted to the customer who owns the order and authorized staff.
- Issued invoices are immutable. Only the Store Manager may issue a formal corrective document; a reason is mandatory, and the original invoice remains unchanged.
- Invoice handling for canceled orders, invoice export/report formats, and exact accounting report filters must follow the detailed approved rules in the source decision record; do not delete or reuse an issued number.
- Invoice reports must show shipping and tax separately to support reconciliation with financial/accounting reports.
- Access to financial reports/exports follows role permissions: Store Manager full access; finance staff only within granted finance permissions; order operators only the invoices needed for their operational work.

### J. System operations, audit, backups, and security controls from the Word record
All controls in this section are **Approved — Design Only** unless independently implemented and verified. Preserve separation of duties and do not weaken an existing control when adding a more specific rule.

#### System logs and alerts

- System log levels: INFO, WARNING, ERROR, CRITICAL. ERROR and CRITICAL generate alerts to the Technical Administrator; CRITICAL has higher priority.
- Only the Technical Administrator may view technical system logs; other staff do not have access. Search/filter by date, severity, service, and Request ID. Log export is restricted to the Technical Administrator.
- Logs are immutable after creation. Staff and the Technical Administrator cannot manually edit/delete them. Only automated retention may delete ordinary logs after their retention period.
- Do not store passwords, OTP values, security keys, or confidential customer information in logs.
- Retention: INFO at least 90 days; WARNING and ERROR at least 12 months; CRITICAL at least 12 months; important security events at least 24 months.
- Immediate security alerts to the Technical Administrator include repeated failed login attempts, unauthorized-access attempts, user-permission changes, and suspicious administrative activity. These events are retained as important security events for at least 24 months.
- Login restrictions are temporary and progressive rather than permanent account locks: first offense 2 minutes, second 10 minutes, third 30 minutes, fourth and later 2 hours. After 24 hours without a new offense, the restriction level resets. Customers receive a clear Persian message with the general reason and estimated retry time, without disclosure of sensitive detection rules.
- When suspicious login activity is identified, send an SMS notification to the customer's registered number after access is restored; do not include OTP codes or sensitive information.
- Customer session policy: expire after 30 days of inactivity; manual logout revokes immediately; all sessions may be revoked after phone-number change or a significant security event. Session revocation is audited and SMS notification is sent after phone-number change, customer logout-all, or Technical Administrator revocation.
- Phone-number changes require OTP verification of the new number. Until verification succeeds, the old number remains primary and existing sessions remain valid. On success, replace the number, detach/release the old number for reuse, revoke all prior sessions, send notification, and record the event.
- A customer may change the primary phone number at most once every 30 days. The Store Manager may grant a documented exception; the reason and manager identity are audited.

#### Account recovery and phone-number history

- If a customer can no longer access the current number, they submit an account-recovery request; the Store Manager reviews and approves it before a number change is permitted.
- A customer's assertion alone is insufficient. The Store Manager must review sufficient evidence; evidence is used only for that request.
- Recovery evidence is retained for at most 30 days after the request is finally resolved.
- The Store Manager should review a complete recovery request within 3 business days. The customer has 7 calendar days to provide requested additional evidence; the request is automatically closed/rejected if the required evidence is not supplied within that period.
- A customer may submit at most 2 recovery requests in a rolling 30-day period; the Store Manager may grant a documented exception.
- After approval, the new number must still be verified by OTP. Manual number changes require sufficient evidence, reason, manager identity, and timestamp in immutable audit history.
- Notify the previous number about the change when it is available; SMS to an unavailable previous number is not mandatory.
- Phone-number history preserves old/new numbers, change date, and reason. Only the Store Manager and Technical Administrator may view it. Every view is audited. Excel/PDF exports are restricted to those same roles and require requester identity, time, and reason.

#### Sensitive customer information and bulk exports

- Full phone numbers, addresses, and identity details are visible only to staff whose job requires them; other staff see masked values. Access follows least privilege.
- Full customer details may be displayed only in the relevant task page/action, not in broad search or list results. Each full-detail view requires a reason and audit record.
- Bulk access/export of sensitive customer data is restricted to the Store Manager and Technical Administrator. Each operation records requester, reason, data scope, record count, and timestamp; fresh identity verification (for example OTP) is required for every separate operation.
- Default maximum is 1,000 customers per export file; the Technical Administrator may raise the limit for a documented necessity.
- Sensitive export files are private and downloadable only by the requester through a one-time link valid for at most 15 minutes. After successful download or link expiry, the file is automatically and irrecoverably deleted within at most 15 minutes. Audit retains only creation, download, and deletion events, not the exported sensitive contents.
- Unauthorized attempts to access/download sensitive export files are security events. Repeated attempts trigger immediate alert to the Technical Administrator. Continued suspicious behavior may temporarily restrict creation of sensitive exports for the account, without disabling ordinary store access. The user receives a Persian notice that sensitive exports are disabled and is directed to the Technical Administrator, without disclosure of detection rules.
- The Store Manager is also notified when a restriction affects the Store Manager account; such restriction must not remain unobserved by the Technical Administrator and the designated higher oversight role.
- Access logs for sensitive customer information are retained for at least 24 months, then only removed according to data-retention policy and legal requirements.

#### Security-alert governance and independent review

- Security alerts use the lifecycle: New, Under Investigation, Reviewed, Requires Corrective Action, Closed. Every status transition/follow-up records responsible person, timestamp, and notes in the audit history.
- Closing an alert requires a recorded investigation result and approval by the Technical Administrator. If the alert concerns the Technical Administrator's own conduct, final approval belongs to the Store Manager. No person may investigate and finally approve an alert concerning their own conduct, even if they hold a senior role.
- If the Technical Administrator is the subject and the Store Manager cannot review, the alert remains open and is referred for an independent reviewer. It must never close automatically. The Store Manager appoints a reviewer who was not involved and has no conflict of interest; identity, reason, and referral time are recorded.
- If no eligible independent reviewer is available, the alert remains in “Awaiting Independent Review”; no one may bypass separation of duties and related restrictions are not lifted merely to close the alert.
- After 3 business days awaiting an independent reviewer, remind the Store Manager; repeat every 3 business days until an independent reviewer is appointed. After more than 7 business days, include the alert in a special overdue report for the Store Manager. After more than 14 business days, escalate it as Critical to the predefined higher oversight authority while keeping the Store Manager informed.
- The higher oversight authority acknowledges a Critical escalation within 3 business days and appoints an owner. If it does not respond within 3 business days after reminder, escalate to the highest oversight level configured in MEDISA; the alert remains Critical and no security restriction is lifted merely because of escalation delay.
- An independent final report records incident cause, actions taken, responsible persons/roles, final findings, corrective/preventive actions, and recurrence-prevention measures. A higher authority than the investigator approves the report; incomplete reports are returned and the alert remains open until approved.
- Final reports for Critical alerts are retained at least 5 years. Deletion is permitted only under formal retention policy/legal requirements, with an auditable deletion record.
- Full final-report access is limited to the Store Manager, Technical Administrator, and responsible/higher oversight authority. Other staff may see only a non-sensitive summary when job-required and explicitly authorized. Views are audited.
- PDF/Excel exports of final Critical reports are limited to those same authorized roles and record requester identity, time, reason, and file type. Files are stored privately, available only to the requester via a one-time link valid at most 15 minutes, and irrecoverably deleted within at most 15 minutes after successful download or expiry. Creation/download/deletion are audited.
- Unauthorized attempts to view or download final Critical reports are logged and repeated attempts trigger immediate alerts to the Technical Administrator and Store Manager.
- Monthly reporting alerts the Store Manager and Technical Administrator when restrictions on access to final Critical reports or unauthorized-access attempts rise by at least 50% compared with the prior month and at least 5 events occur in the current month. Report the two event categories separately.
- These monthly alerts follow the same security-alert lifecycle and audit requirements above.
- Existing approved sensitive-export restriction review rules remain in force: one pending review request per affected user per active restriction; after a decision another request may be submitted; the restriction is lifted only after the Technical Administrator confirms the suspicious cause has been addressed. It never expires solely due to elapsed time.

#### Backup and recovery

- Backups are protected and periodically recovery-tested in an isolated, non-production environment.
- Daily incremental backups are required.
- Retention: daily backups at least 30 days; weekly backups at least 12 weeks; each release backup at least 12 months after that release has been superseded.
- Backup access, protection, verification, and recovery must not expose production secrets or use the primary database for destructive tests.

### K. Reconciliation notes and source precedence

- The supplied Word document is the detailed source for the recent approved decisions consolidated in sections H–J and the OTP correction above. The current Plan's earlier compact Store Core summary contained stale or incomplete statements; this update supersedes those statements where explicitly amended here.
- Where the Word document contains an initial summary that conflicts with a later, more specific decision in the same document, the later specific decision is recorded as the operative rule and the discrepancy is noted (not silently erased). Examples: wishlist attaches to Product, not Variant; reservation windows differ by payment method; the proposed 10 failed OTP attempts per phone/hour is rejected in the final OTP reconciliation.
- Geography is retained as its own evidence-controlled workstream. The Word file does not replace the existing geographic source-data decision register; preserve its data-source rules, dry-run evidence, and migration/production approval gates.
- The entire contents of sections H–J are design approvals only. They must not be reported as implemented without code/test evidence.


### G. Anti-duplication and evidence rule for these decisions

- Treat the Store Core, invoice, and Phase 5 security decisions above as already approved at the design level. Do not ask the user to decide them again.
- Ask only about items explicitly listed as unresolved, and only when they become necessary for the next design/implementation step.
- Before implementation, inspect existing models, APIs, migrations, tests, and frontend pages. Identify what already exists and what is still only a design.
- Never infer implementation authorization from design approval.
- Record later clarifications as amendments and mark superseded decisions explicitly; do not erase decision history.


## Master Phase Roadmap and Approval Status

Last reviewed: 2026-12-07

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

Existing OTP parameters and the distinction between request quotas and failed-code attempts are recorded in the OTP decision register. OTP request quotas and verification IP quotas are separate scopes, as specified in the OTP decision register. The proposed limit of 10 failed verifications per phone number per rolling hour was explicitly rejected and is not an approved rule. Do not introduce a separate per-phone failed-verification quota. Inspect implementation and tests before claiming it is implemented.

Do not ask again about already-approved OTP parameters or change the authentication architecture without separately authorized scope.

### Phase 3 — Geographic Reference Data and Customer Addresses

**Status: Implemented in code/tests, with guarded migration and data-state items requiring separate review.**

Scope: Province/City reference models and versioned source provenance; provinces (source DivisionType 1) and independent cities (type 5), excluding urban areas (type 7); source identifiers retained as strings and MEDISA primary keys independent; legitimate duplicate city names preserved; read-only dry-run, validation and atomic/idempotent import design; public province/city APIs; customer address CRUD and set-default APIs; ownership and permission checks; normalization; province/city consistency; concurrency safeguards; province derived through City.

**Guarded database action — pending:** review existing address data for compatibility with the district/street fields, then apply `addresses.0002_replace_address_line_with_district_and_street` to the primary database only after that review and explicit approval. This migration is a required schema-alignment gate before the updated address model is used against the primary database in production; it is not a prerequisite for isolated frontend development/tests. Do not apply it as part of routine development. Any other production migration or repeat geographic import also requires explicit approval. Do not rerun imports during routine development.

**Requires Evidence Reconciliation:** the earlier Phase 3 checklist says the 1404 dataset was imported and verified (31 provinces / 1,481 cities), while a later discussion records a read-only dry-run with no writes. Reconcile this against repository and database evidence before making an operational claim. Neither statement authorizes an import. Preserve medisa_db.

### Phase 4 — Frontend Foundation

**Status: Completed — Frontend foundation and authentication integration verified; some page-level work remains.**

Scope: React + TypeScript + Vite; MEDISA design tokens and responsive foundation; Persian RTL and typography; routing and shared layouts; login/OTP screens; shared authentication state; same-origin Django session/CSRF integration; Vite development proxy; real frontend/backend OTP registration, session persistence after reload and logout test.

Brand decisions: tagline «استایل تو، امضای تو»; women’s audience; palette #272727, #F4EFE8, #D6A6A6, #A9B7A1, #FFFFFF; Persian/RTL; modern, scalable catalog and cost-conscious implementation.

**Remaining/unverified:** A dedicated customer account address-management page and production same-origin deployment are not recorded as complete. Home, Catalog, Search, Product, Cart, Wishlist, Checkout, order, and related storefront integrations are recorded under Phase 5.3. Complete real-browser end-to-end acceptance remains outstanding.

### Phase 5 — Store Core

**Status: Backend Store Core (Phase 5.1–5.2B) and React Storefront Commerce Integration (Phase 5.3) are implemented and merged into `main`. Phase 5.4 administration is in progress; Admin Foundation is complete and Operational Modules are next.**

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

#### Phase 5.1 — Catalog foundation

**Status: Implemented and tested; production database migrations remain unapplied pending their separate review/approval gates.**

Implemented scope includes catalog models, multi-category product relationships, collections, dynamic attributes, product and variant media separation, global primary-media integrity, admin integration, and database migration definitions.

Verification reported:
- 323 backend tests passed.
- Catalog-specific tests passed.
- Migration forward and reverse SQL inspected.
- Django system check and migration consistency check passed.

**Database status:** This execution did not apply catalog migrations; the primary `medisa_db` database was not queried. Catalog migration definitions through 0005 are present.

**Database boundary:** Catalog migration definitions exist and were reviewed/tested in the development workflow; this does not mean they have been applied to the primary `medisa_db`. Any production migration still requires a separate review and explicit approval.

**Open / not approved:** variant-specific pricing precedence if future promotion rules are introduced; detailed variant-combination administration behavior; production media delivery details; related-product selection rules; fulfillment state transitions. Order and payment transition guards are implemented in Phase 5.2B. Discounts/coupons are excluded from v1. Guest cart and wishlist policies, product-to-category cardinality, and method-specific reservation windows have been decided in the Word record and are no longer open. See sections A, B and H.

#### Phase 5.2B — Orders, reservations, payments, and checkout

**Status: Completed — merged into `main`, implemented and verified.**

Implemented backend scope: customer and guest variant carts; server-priced checkout from the cart; address, product, variant, attribute, brand, and image snapshots; one-warehouse fulfillment selection; order and payment-attempt history; per-order-item inventory reservations; expiry worker command; online gateway adapter contract and idempotent verified callback handling; card-to-card receipt submission and permissioned review; COD confirmation and partial collection; cancellation and audit events. Checkout does not reserve stock until order creation. Discounts and coupons are excluded from v1. Session authentication and CSRF remain the customer API contract; the signed provider callback is the only unauthenticated payment endpoint.

The approved reservation windows remain online 15 minutes, card-to-card 2 hours, and COD 30 minutes. Each reservation stores its expiry; the manager-editable policy rows are seeded at those defaults. PostgreSQL migrations add an order-number sequence, deferred order/item/payment integrity checks, and immutable snapshot and ledger guards. The implementation was merged through PR #4 into `main` (merge commit `f393c8f29a38860ad7aec2baec81e3f10edeeb0d`). The full isolated backend suite passed: 520 tests on 2026-12-07 (96.787 seconds), with the focused Orders suite also passing 12 tests. Tests used `manage_isolated_tests.py` and isolated `test_medisa_db`; primary `medisa_db` was not used and no production migration was applied.

**Open integration limit:** a gateway adapter interface is present, but no provider is selected or configured. Online checkout therefore creates the order and reservation but returns a service-unavailable response until an adapter is configured; the reservation then expires normally. Shipping/tax pricing and delivery/fulfillment transitions remain outside this package; v1 order totals currently use the server-calculated item subtotal with zero shipping and tax. The protected `addresses.0002_replace_address_line_with_district_and_street` migration is a separate guarded database-maintenance item recorded under Phase 3; it is not a Phase 5.2B migration and remains unapplied pending data review and explicit approval.

#### Phase 5.3 — React Storefront Commerce Integration

**Status: Implemented — corrective fixes and automated verification passed; manual browser testing and final acceptance remain pending.**

The current work adds public catalog endpoints, guest/customer wishlist persistence and merge, stock-aware cart mutations, and real API integrations for home/catalog/search/product/cart/wishlist/addresses/checkout/order history and order details. Customer authentication remains session + CSRF. Follow-up fixes make payment retry/re-initiation reuse and persist the idempotency key for the existing attempt, expose a retry action only when the server marks it recoverable, wrap wishlist guest merge-on-read in a transaction, exclude inactive variants from public stock availability, and use prefetched attribute caches for catalog serialization. Query-count and concurrency regression tests cover those paths. The catalog uses current base/variant prices only. Product/variant discount precedence remains unresolved and no discount behavior has been introduced. Online payment gateway provider remains unconfigured.

Added wishlist schema migration: `wishlists.0001_initial` (reversible create-table/constraint operations; SQL inspected; no deployment migration was run). Corrective verification: 17 targeted tests passed, all 529 backend tests passed through `manage_isolated_tests.py` on `test_medisa_db`, frontend `npm run build` and `npm run lint` passed, and isolated `makemigrations --check --dry-run` reported no changes. The repository does not define a frontend test script. Manual browser journey and responsive-device checks remain pending. Product/variant discount precedence and online gateway provider remain open; neither was invented or simulated.

Payment initiation safety hardening adds `initiating` and `initiation_unknown` states. The database claim is committed before adapter I/O, a usable redirect and provider transaction ID are persisted together, and ambiguous outcomes cannot be automatically retried. Abandoned claims become ambiguous after the initiation window. Verified success may resolve an ambiguous payment only while its order remains active; verified success after cancellation/expiry records `refund_required` without reviving the order. Staff reconciliation can reopen retry only after an authorized operator records independent confirmation that the provider has no transaction. No Zibal adapter or provider idempotency capability is claimed; provider request semantics, inquiry support, callback mapping, and amount-unit contract remain to be verified from authoritative Zibal documentation before integration.

Migration `payments.0005_payment_initiation_safety` adds the initiation timestamp and status choices/check constraint, updates the PostgreSQL transition trigger reversibly, and adds the audited reconciliation permission. Verification for this hardening: 23 focused order/payment/inventory tests passed, all 536 backend tests passed through `manage_isolated_tests.py` against `test_medisa_db`, migration drift check reported no changes, generated SQL was inspected, Python compilation and `git diff --check` passed. The test runner applied the new migration only on `test_medisa_db`; no deployment migration was run.

#### Phase 5.4 — Dedicated React Administration Panel

**Status: In progress — Phase 5.4A and 5.4B are complete; Phase 5.4C Admin Foundation is complete; Phase 5.4D is merged (PR #10) with CI-verified frontend build and lint; Phase 5.4E runtime verification is pending.**

##### Phase 5.4A — Staff Architecture
- **Completed:** staff authentication, exact permissions, sensitive-data audit, and independent staff sign-in throttling.
- Staff sign-in quotas use PostgreSQL rows and transaction-scoped locks. Forwarded client IPs are trusted only when the immediate peer is explicitly listed in `MEDISA_TRUSTED_PROXY_IPS`, which defaults to empty.

##### Phase 5.4B — Administration APIs
- **Completed and merged through PR #8 (`c0bd3a0`):** Parts 1–6 covering staff authentication/permissions, audit/throttling, catalog/taxonomy, inventory/warehouses, collections/attributes, customer/address/order/payment read APIs, variants/media, and card-transfer review queue.
- **Verification:** 605 isolated backend tests passed after merge; Django checks passed; migration drift check reported no changes.
- Preserve the Part 6 security boundaries and the approved global one-primary-image-per-product rule documented in the implementation section above.

##### Phase 5.4C — Admin Foundation
- **Completed and merged through PR #9 (`9cbf2c9`):** staff login, protected admin route, separate Persian RTL admin layout, and initial dashboard.
- **Verification:** operator-reported frontend lint/build/diff checks and manual browser checks passed. PR #9 made no backend, model, migration, database, or authentication-architecture changes.

##### Phase 5.4D — Admin Operational Modules
- **Merged through PR #10 (`1fc96ed`):** product/catalog, taxonomy, variants/media, warehouse/inventory and transfers, order/payment/card-transfer, and customer/address screens, using the existing APIs and permissions.
- **Verified in CI (PR #11, commit `94a856b`):** `npm run lint` and `npm run build` passed. Backend CI also passed on that commit.
- Do not invent roles, permissions, dashboard metrics, or business workflows.

##### Phase 5.4E — Admin Verification
- **Partially complete:** static review of permission codenames, the sensitive-reveal audit path and API paths found no mismatch.
- **Not complete:** real-browser and runtime checks against a live backend. Blocked because no live backend or seeded staff account was available. Not claimed as done.
- Prerequisites for the browser run (disposable database, staff accounts, exact permissions, test data, checks, owner decisions): `docs/PHASE_5_4E_BROWSER_VERIFICATION_PREREQUISITES.md`. Checklist only; nothing in it has been run.

Django Admin remains a technical/support tool and does not replace the dedicated React administration interface.

### Phase 6 — Commerce and Operations

**Status: Approved — Design Only for the operational decisions recorded in sections H–J; implementation is not authorized. Remaining provider-specific and deployment details are Planned — Not Yet Approved.**

The supplied Word record approves first-version design scope for:
- Online gateway, card-to-card, and COD payment workflows, including payment verification, manual review, and method-specific stock reservations.
- Order cancellation, failed delivery, returns, exchanges, full/partial refunds, packaging, and fulfillment.
- Multi-warehouse inventory, one-warehouse-per-order fulfillment in version one, warehouse transfers, damaged-stock handling, supplier management, procurement, supplier returns, and weighted-average cost accounting.
- Financial reports, operating expenses, supplier balances, and role-scoped exports.
- System logs, backups, recovery testing, customer account-security workflows, sensitive-data access/export restrictions, and security-alert governance.

These are approved design requirements, not implementation evidence or permission to modify code/data.

Technical design (design only, not implementation): `docs/PHASE_6_ORDER_SHIPPING_LIFECYCLE_DESIGN.md`. It covers the order, payment, shipment, refund and return state machines, roles, shipping-method and cost proposals, delivery attempts, APIs and database models. Business decisions that the owner must make are listed in its section 12 and are not decided there. Specific gateway/shipping providers, third-party integrations, hosting topology, production deployment and remaining technical acceptance criteria are still open and require separate review/approval.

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