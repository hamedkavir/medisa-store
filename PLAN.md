# MEDISA — Project Plan

Last updated: 2026-12-04

## Project Overview

MEDISA (مدیسا) is a Persian-language, right-to-left (RTL) women's fashion e-commerce store for customers in Iran.

- Backend: Python 3.14, Django 6.1, Django REST Framework
- Database: PostgreSQL 18
- Frontend: React, TypeScript, Vite (not initialized yet)
- Authentication: Iranian phone number + OTP, Django sessions and CSRF
- Localization: Persian (Farsi), RTL; timezone: Asia/Tehran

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

**Status: Tasks 8 and 9 completed**

### Task 8 — Accounts API

- [x] CSRF bootstrap endpoint: `GET /api/v1/auth/csrf/`.
- [x] Current-user endpoint: `GET /api/v1/auth/me/`.
- [x] Session logout endpoint: `POST /api/v1/auth/logout/`.
- [x] SessionAuthentication and CSRF protection; no JWT or token authentication.

### Task 9 — OTP Authentication

- [x] OTP challenge and throttle persistence, keyed HMAC digests, key validation, and history cleanup.
- [x] SMS provider abstraction, development console provider, and Kavenegar provider integration.
- [x] OTP request and verification endpoints:
  - `POST /api/v1/auth/otp/request/`
  - `POST /api/v1/auth/otp/verify/`
- [x] Expiration, attempt limits, resend cooldown, phone/IP rate limits, and atomic one-time verification.
- [x] Customer creation/reuse after successful verification and Django session login.
- [x] Staff, superusers, and inactive users are excluded from customer OTP login.
- [x] Same-origin SPA/API architecture with session cookies and CSRF; JWT is not used.

## Phase 3 — Customer Addresses and Geographic Data

**Status: In progress**

### Task 10A — Geographic reference data foundation

**Status: Completed and imported**

- [x] Separate `locations` app with Province, City, versioned GeographicDataRelease, and source-record models.
- [x] Versioned source dataset for 1404 stored in `backend/data/1404/iran.csv`; the accompanying Excel source workbook is retained in `backend/data/geo_1404.xlsx`.
- [x] Import scope is provinces (source DivisionType 1) and independent cities (source DivisionType 5); urban areas (type 7) are excluded.
- [x] Source identifiers are preserved as strings in source-record tables; MEDISA uses independent primary keys.
- [x] Duplicate city names within the same province are supported where the source distinguishes separate records.
- [x] Read-only dry-run and validated, atomic, idempotent import commands are implemented.
- [x] The approved 1404 dataset was imported on 2026-12-04.
- [x] Verified production data: 31 provinces, 1,481 cities, 31 province source records, and 1,481 city source records.
- [x] Release is recorded as applied with SHA-256 `e91f31a9f0882e4e212efe138d2bd0c2518c1d63b51abd27399bf344e5db6269`.
- [x] Migration removing the province/name uniqueness restriction on City was applied after identifying legitimate duplicate source records.

### Task 10B — Customer address model foundation

**Status: Model and migration completed; API pending**

- [x] Separate `addresses` app and `CustomerAddress` model linked to the customer User and City.
- [x] Default-address uniqueness constraint and address field normalization/validation foundation.
- [x] Address and geographic schema migrations have been applied to the existing database.
- [ ] Implement and test customer address list/create/retrieve/update/delete APIs.
- [ ] Implement and test set-default behavior, ownership enforcement, customer-only access, and concurrency guarantees.
- [ ] Implement and test public read-only province/city APIs.
- [ ] Verify the complete Task 10 API contract end to end.

Approved address/API design must be preserved while implementing the remaining work:

- Province is derived through City and is not stored separately on CustomerAddress.
- Customer ownership is assigned from the authenticated session, never from request data.
- Customer addresses are customer-only; staff, superusers, and inactive users are not customer API principals.
- Address API contract, normalization, nullable-field PATCH semantics, effective recipient phone behavior, active/inactive city handling, default-address rules, row-lock ordering, and response schemas are defined in the project decisions.
- Future orders must store an immutable address snapshot at final order submission; there is no order model yet.

## Phase 4 — Frontend Foundation

**Status: Not started**

- [ ] Initialize React + TypeScript + Vite.
- [ ] Implement Persian RTL layout and MEDISA design system.
- [ ] Add routing, application layout, and authentication screens.
- [ ] Integrate session handling, CSRF, and protected routes with the Django API.

## Phase 5 — Store Core

**Status: Planned**

- [ ] Product catalog, categories, product variants, and inventory.
- [ ] Search and filtering.
- [ ] Shopping cart.
- [ ] Checkout and order creation/history.
- [ ] Immutable delivery-address snapshots on order submission.

## Phase 6 — Commerce and Operations

**Status: Planned**

- [ ] Payment gateway integration.
- [ ] Shipping and delivery workflows.
- [ ] Discounts and promotional codes.
- [ ] Content management and administration workflows.
- [ ] Production deployment, monitoring, and operational hardening.

## Verification and Current Repository State

- Latest full backend test run: **284 tests passed** using the isolated test settings and the existing `test_medisa_db` database.
- Migration consistency check: `makemigrations --check --dry-run` reported no changes.
- The production database `medisa_db` was preserved; tests were run against the separate test database.
- The approved geographic import was performed once and verified; do not rerun it as part of routine testing.
- Latest pushed commit: `1d20144` — `feat: import approved Iranian geographic data`.
- Branch: `main`, pushed to `origin/main`.
- Frontend directory exists but has not been initialized as a React/Vite application.

## Project Safety Rules

1. Preserve the existing PostgreSQL database `medisa_db`; never reset, drop, or recreate it.
2. Keep the real `backend/.env` private and never commit its contents.
3. Run automated tests only with `config.isolated_test_settings` against `test_medisa_db`; never run tests against the production database.
4. Never run production migrations or data imports without explicit approval.
5. Review code and migration changes before applying them.
6. Do not change the custom User model, existing migrations, or authentication architecture outside an explicitly approved task.
7. Keep authentication session-based with CSRF; do not introduce JWT or token authentication.
8. Do not commit or push without explicit instruction.
9. Keep source datasets and import provenance versioned; do not fetch geographic source data at runtime.
10. Do not mark an API or workflow complete until implementation and tests verify it.
