# Changelog

Notable project changes are recorded here in reverse chronological order.

## Unreleased

### Added
- Phase 5.4B Part 1 (uncommitted, unverified at runtime): staff password sign-in at `POST /api/v1/auth/staff/login/` (CSRF-protected, session-based, generic failures); `is_staff`, `is_superuser` and effective `permissions` in `GET /api/v1/auth/me/`; the `accounts.view_sensitive_customer_data` permission; an append-only sensitive-data access audit; and PostgreSQL-backed staff sign-in quotas (5 failed attempts per phone per 15 minutes, 20 per client IP per hour), independent of OTP throttling.
- `MEDISA_TRUSTED_PROXY_IPS` (default empty). Forwarded client addresses are used only when the immediate peer is listed; otherwise `REMOTE_ADDR` is used.

### Changed
- Seven existing staff order/payment endpoints now require active staff status plus their exact Django permission instead of the broad `is_staff` gate.
- Frontend `AuthenticatedUser` now carries `is_staff`, `is_superuser` and `permissions`, defaulting to non-staff values where the OTP response does not supply them.

### Production configuration
- Staff sign-in quotas are kept in PostgreSQL rows (`accounts_staffloginthrottle`) with transaction-scoped locks, not in a cache and not in a new external service. This is the approved replacement for the earlier shared-cache wording in the Phase 5.4B Part 1 plan.
- Set `MEDISA_TRUSTED_PROXY_IPS` to the reverse proxy that connects to Django, and only that proxy. Leave it empty when no proxy sits in front of Django. Staff sign-in quotas otherwise see one shared address behind a proxy.

## 2026-12-09

### Added
- Phase 5.3 storefront/commerce integration merged through PR #5: public catalog, wishlist, guest/customer cart, checkout, customer orders, and related account/address/payment frontend integration.
- Expanded demo product seed command to support 50 products with dry-run-by-default behavior and explicit `--apply`.

### Changed
- Updated `PLAN.md` and `README.md` to reflect the merged Phase 5.3 implementation and distinguish the remaining Phase 5.4 React administration work.
- Clarified that selected staff order/payment endpoints are not a complete administration API or admin panel.

### Verification
- PR #5 reported frontend lint and production build checks as passing. A complete real-browser end-to-end checkout/payment journey is not claimed as verified.
- Demo seed command validation: Python compilation and `git diff --check` passed; **232 catalog/inventory tests passed**.
- Seed execution reused all 50 existing demo products without creating products, images, or stock movements in that run; unrelated products were left untouched.
- Read-only verification found 50 MED opening movements across 50 SKUs and 27 primary images, with no missing/mismatched primary-media registry entries.
- Seed command commit `bf2c609` was pushed to `origin/main`.

## 2026-12-05

### Added
- React + TypeScript + Vite frontend foundation, Persian RTL design system, application routing, store layout, page UIs, shared `AuthProvider`, and Vite development proxy.
- Real same-origin authentication flow through the Vite proxy: CSRF bootstrap, OTP request, OTP verification, session login, `/api/v1/auth/me/` session persistence, and logout.

### Changed
- README and PLAN now reflect the implemented frontend foundation and real authentication integration.
- Frontend page UIs exist for Home, Catalog, Search, Product, Cart, Wishlist, Checkout, and Account, but store-domain product/cart/wishlist/checkout/order backend APIs are not yet integrated.
- The frontend customer-address management page and production same-origin deployment are not yet implemented or verified.

### Verification
- Real browser integration test against the actual Django backend and actual Vite frontend; no mock or fetch stub was used.
- A previously unregistered test number returned `USER_NOT_FOUND` before testing.
- OTP request returned HTTP 200; the development console provider was used to obtain the OTP privately.
- OTP verification returned HTTP 200 and automatically created a normal customer account.
- The login success screen appeared, and `/account` loaded the account information.
- A full page reload followed by `GET /api/v1/auth/me/` returned HTTP 200, confirming the session persisted.
- `GET /api/v1/auth/csrf/` returned HTTP 200. `POST /api/v1/auth/logout/` returned HTTP 200. After reload, `GET /api/v1/auth/me/` returned HTTP 403, confirming session invalidation.
- An earlier failed test used a staff/superuser number. Current policy intentionally denies OTP customer login to staff, superuser, and inactive accounts. The challenge was consumed but login was rejected; this matches backend tests and is not an OTP defect.
- No phone number, OTP value, cookie, CSRF token, or personal data is recorded.

## 2026-12-04

### Added
- Public read-only province and city APIs under `/api/v1/locations/`.
- Customer address CRUD endpoints, set-default endpoint, ownership enforcement, and address validation.
- PostgreSQL transaction/row-locking safeguards and concurrency coverage for default-address operations.
- Documentation for the completed Task 10 implementation and the next frontend phase.

### Changed
- Completed Task 10 geographic and customer-address work is now reflected in `README.md` and `PLAN.md`.
- Address representation uses `district` and `street`; Province is derived through City.
- The project plan now identifies the React + TypeScript + Vite foundation as the next phase.

### Verification
- Latest recorded full backend suite: 323 tests passed using the isolated test runner and separate test database.
- Task 10D was merged into `main` in commit `d52dae0`.

### Database note
- The guarded migration `addresses.0002_replace_address_line_with_district_and_street` has not been applied to the existing primary database. Review and explicit approval are required before applying it.
- The existing `medisa_db` database and real `backend/.env` must be preserved.
