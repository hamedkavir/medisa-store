# Changelog

Notable project changes are recorded here in reverse chronological order.

## 2026-12-12 — Verification gate and Phase 6 design

### Added
- `.github/workflows/frontend-ci.yml`: runs `npm ci`, `npm run lint` and `npm run build` in `frontend/` on pull requests to `main`, on Node 22. PR #11.
- `docs/PHASE_6_ORDER_SHIPPING_LIFECYCLE_DESIGN.md`: technical design for the order, payment, shipment, refund and return state machines, roles, shipping-method and cost proposals, delivery attempts, APIs and data models. Design only; the business decisions it depends on are listed for the owner and are not decided.
- `docs/PHASE_5_4E_BROWSER_VERIFICATION_PREREQUISITES.md`: checklist for the Phase 5.4E real-browser run: a disposable database (never `medisa_db`), a dedicated staff account and a restricted second account, exact permission codenames, test data, and the checks to run. Contains no credentials. Checklist only; not run.

### Corrected
- The Phase 6 design now matches the code on customer cancellation: a customer may cancel only while `placed`; `confirmed` and `preparing` require `orders.cancel_preparing_order`. The shipment and order state mapping is stated explicitly, and new-model immutability triggers are described as new `RunSQL` migrations.

### Verification
- PR #11 (`ci/frontend-verification`, commit `94a856b`): "Backend checks and tests" passed (run `48940252511`), and "Frontend lint and build" passed. This is the first CI verification of Phase 5.4D frontend code.
- Phase 5.4E real-browser verification was not run. No live backend or seeded staff account was available. Static review of permission codenames, the sensitive-reveal audit path and frontend API paths found no mismatch.

### Not changed
- No application code, model, migration or database operation was changed by this entry.
- No order, shipping, fulfilment, refund or return rule was implemented. These remain open as recorded in `PLAN.md` section H and the Phase 6 design.

## 2026-12-12

### Phase 5.4D integration — PR #10
- Merged `integration/lovable-v3` into `main` through [PR #10](https://github.com/hamedkavir/medisa-store/pull/10); merge commit: `1fc96ed`.
- The merge includes the operational admin screens and the related homepage/storefront updates, repository hygiene changes, design references, and documentation updates present on the integration branch.
- No production database migration, reset, or primary-database operation was performed.
- Phase 5.4D is implemented but not declared verified. Phase 5.4E remains the required build, lint, isolated-backend-test, permission/security, and real-browser acceptance gate.

### Phase 5.4D — Admin Operational Modules
- Implemented React administration screens for products/variants/media, categories, brands, collections, attributes/options, warehouses/inventory, warehouse transfers, orders, payments, card-transfer review, and customers.
- Added operational navigation, pagination, loading/error/empty states, and permission-aware actions using the existing staff APIs.
- Kept staff access on the existing Django session + CSRF flow; no JWT, role redesign, model change, migration, or database operation is included.
- Reviewed the frontend/API contracts and recorded known boundaries: no media deletion endpoint, no product/variant attribute-value write endpoint, no customer profile editing, and no customer-order fulfillment/shipping/tracking workflow in this phase.
- The order/payment screens expose the existing cancellation, COD confirmation/collection, card-transfer review and ambiguous-payment reconciliation actions; they do not implement full order-state progression or delivery management.

### Documentation and verification status
- Updated `PLAN.md` to distinguish implemented Phase 5.4D UI from the still-required Phase 5.4E verification.
- Updated the roadmap to prioritize build/typecheck/lint, isolated backend checks, permission/security tests and real-browser workflows before declaring the admin panel complete.
- **Not yet verified:** no new frontend build, TypeScript check, lint, backend test suite or complete real-browser pass is claimed for this Phase 5.4D integration. Existing 605-test backend results relate to the earlier Phase 5.4B baseline and do not validate these frontend modules.
- Do not treat the presence of the UI or a successful merge as evidence that every workflow has passed runtime testing.

## Phase 5.4D — Admin Operational UI (merged; verification pending)

### Added (frontend, `integration/lovable-v3`)

The operational UI implementation was merged into `main` through PR #10 (merge commit `1fc96ed`).
- Admin pages wired to existing staff APIs: categories, brands, collections (with membership and positions), attributes and options, warehouses and inventory balances/movements, stock recording and condition changes, transfers (draft, lines, dispatch, receipts, shortage close), orders (list, detail, items, events, staff cancel, COD confirm), payments (list, detail, events, ambiguous-payment resolution, COD collection), card-transfer review queue with receipt viewer, and customers (list, detail, sensitive phone reveal, audited addresses, orders).
- Sidebar links and routes for all of the above; the admin layout and styling are unchanged.

### Backend contract reviewed (not runtime-verified)
- Product and variant media routes in `config/api_urls.py` are list/create and `set-primary`; no staff API delete route is registered. The admin UI has no removal action and states this limitation.
- Variant and product attribute-value writes have no admin endpoint. Values are read through the public API; writes remain model/test-only. The variant attribute write proposal remains internal and pending approval.
- Customer sensitive reveal requires `include_sensitive=true` and a `reason`; `admin_customer_api.py` records the audit before returning `phone_number` and fails closed if auditing fails. Address reads also require the sensitive-data permission and a reason, and are audited. The UI gates both disclosures on the required permissions and reason.
- Card-transfer receipt route requires `payments.review_cardtransfersubmission` and returns a private `FileResponse` with `Cache-Control: private, no-store`. The UI fetches it with session credentials and displays a temporary object URL; staff without review permission see an explicit denial.
- The payment admin serializer now includes the linked order's `payment_method` and `status`, so the UI only offers COD collection for eligible COD orders. A backend regression test was added but has not been run.

### Fixed (frontend)
- Customer order list shows Persian status labels instead of raw enum values.
- Receipt fetch maps 401/403 to the shared permission and session messages instead of a generic error.
- Orders events list is paginated (earlier stub removed).
- Product list errors and product/variant media loading, empty, and error states are distinguished; stale media responses are ignored.
- Collection membership reorder and removal controls follow their separate change/delete permissions; product selection is gated by product-view permission.
- COD collection form clears amount/time after success while retaining the same idempotency key for failed retries.
- Mutation API helpers no longer claim read-serializer response shapes where the write endpoints return different payloads.
- React Refresh: label constants moved out of the component module.

### Not verified
- No frontend build, TypeScript check, lint, or backend test was executed in this environment (no shell). Nothing in Phase 5.4D is verified by test yet.

### Required CI checks before this is called complete
- Frontend: `npm run build` (runs `tsc -b`) and `npm run lint` in `frontend/`.
- Backend: `python manage_isolated_tests.py check`, `python manage_isolated_tests.py makemigrations --check --dry-run`, and `python manage_isolated_tests.py test -v 2` in `backend/`.
- Manual browser checks against a running backend for each admin page, including permission-denied and empty states.

## 2026-12-10

### Phase 5.4C — Admin Foundation (PR #9)

- Merged the initial React staff administration foundation into `main` through PR #9 (merge commit `9cbf2c9`).
- Added `/admin/login`, a protected `/admin` route with session-aware staff checks, a separate Persian RTL administration layout, and an initial dashboard.
- Kept the administration layout separate from the storefront layout. Staff authentication does not merge or overwrite guest cart identity; customer session and storefront behavior remain separate.
- Operator-reported manual browser verification covered staff login/dashboard/logout, protected-route behavior after logout, customer denial from `/admin`, continued storefront/catalog/cart operation, and customer session persistence after refresh.
- Operator-reported frontend lint, production build, and diff checks passed.
- No backend, model, migration, database, or authentication-architecture changes were made in PR #9. No CI result is claimed here.


### Added
- Phase 5.4B Part 5 customer, address, order, and payment administration APIs: read-only list/detail endpoints, customer address/order views, order items/events, and payment events.
- Exact active-staff and Django model-permission enforcement across the new endpoints.
- Durable audit-before-disclosure for sensitive customer/address fields, with fail-closed behavior when audit persistence fails.

### Security and scope
- Part 5 endpoints are GET-only; no create/update/delete, status mutation, refund, or payment action was added.
- Administration serializers omit OTP/digest/key material, idempotency keys, gateway references, redirect URLs, and private payment evidence.
- No model or migration files changed in Part 5; no production migration or primary-database operation was performed.

### Verification and integration
- Full isolated backend suite: **604 tests passed** after the address-audit correction, using `manage_isolated_tests.py test -v 2 --keepdb`.
- Code review found no blocking issue.
- Part 5 was integrated into `phase-5-4b-part4-collections-attributes-admin-api` through PR #6 (squash commit `c3454b1`). The Phase 5.4B feature-branch chain remains unmerged into `main`.
- The dedicated React administration panel remains planned; this part delivers backend read-only administration APIs only.

## Unreleased

### Verification
- GitHub Actions passed for PR #7 head `5a9eef7b26937ca0954fc66a02cbea2917035131` on both `push` (run [48552637897](https://github.com/hamedkavir/medisa-store/actions/runs/48552637897)) and `pull_request` (run [48552650710](https://github.com/hamedkavir/medisa-store/actions/runs/48552650710)). Django system checks passed, `makemigrations --check --dry-run` reported `No changes detected`, and the isolated backend suite passed **605 tests in 58.315 seconds**. CI used an ephemeral PostgreSQL service container and the isolated test database; the primary `medisa_db` and real `backend/.env` were not used.
- GitHub Actions emitted a non-blocking deprecation warning because `actions/checkout@v4` and `actions/setup-python@v5` target Node.js 20; consider updating these actions to Node.js 24-compatible releases in a separate maintenance change.

### Added
- Phase 5.4B Part 6 staff APIs for product variants, product/variant media upload and listing, atomic primary-image selection, and a read-only card-transfer review queue.
- A payment-review ownership guard: a staff account cannot approve or reject a card-transfer receipt for an order it placed or a submission it created, including after the customer account is promoted to staff.

### Security and scope
- Part 6 keeps variant SKU/product ownership immutable, prevents deactivation of a product's last active variant, preserves the global one-primary-image-per-product rule across product and variant media, and does not expose private receipt evidence through the queue.
- The own-receipt review guard runs before payment, order, or reservation state changes. Its regression test covers both approval and rejection and confirms those states remain unchanged.
- No model or migration change was made; no production migration or primary-database operation was performed.

### Verification
- Focused regression test: **1 test passed**.
- Full isolated backend suite: **605 tests passed** using `manage_isolated_tests.py test -v 2 --keepdb`.
- These results were run locally and reported by the project operator. No GitHub Actions run was found for the PR head commit; CI status is unavailable and is not represented as passing.

### Added
- Phase 5.4B Part 1 staff authentication and access-control foundation is committed on the sequential Phase 5.4B feature-branch chain: CSRF-protected session sign-in at `POST /api/v1/auth/staff/login/`, staff access metadata in `GET /api/v1/auth/me/`, the sensitive-customer-data permission and append-only audit, and PostgreSQL-backed sign-in quotas independent of OTP throttling. See the dated Phase 5.4B entry below for current verification/integration status.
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
