# MEDISA — Project Plan

Last updated: 2026-12-05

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
