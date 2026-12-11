# MEDISA (مدیسا)

> استایل تو، امضای تو

MEDISA is a Persian-language, right-to-left (RTL) women's fashion e-commerce project for customers in Iran.

**Current status (2026-12-12):** The backend foundation, customer accounts, geographic/address capabilities, store core, and Phase 5.3 storefront commerce integration are in `main`. Phase 5.4B administration APIs (PR #8) and the Phase 5.4C Admin Foundation (PR #9, merge commit `9cbf2c9`) are also merged. Phase 5.4D operational administration screens are implemented on `integration/lovable-v3`: product/catalog, taxonomy, inventory/warehouse transfers, orders, payments/card transfers, and customer operations are wired to existing staff APIs. The integration branch is four commits ahead of `main` and has no behind commits; the Phase 5.4D work is awaiting pull-request integration. Build, lint, backend regression tests for the latest UI integration, and complete real-browser verification have not yet been established. Phase 5.4E is the next required gate. See `PLAN.md` and `CHANGELOG.md`.

The Phase 5.4B administration APIs require active staff status and exact Django permissions. Sensitive customer/address responses require durable successful audit and fail closed if auditing fails. See `PLAN.md` and `CHANGELOG.md` for scope and integration status.

## Architecture

| Layer | Technology / status |
|---|---|
| Backend | Python 3.14, Django 6.1, Django REST Framework |
| Database | PostgreSQL 18 |
| Authentication | Iranian phone number + OTP, Django sessions, CSRF |
| Frontend | React, TypeScript, Vite — implemented; shared auth state and Vite development proxy |
| Localization | Persian (Farsi), RTL |
| Timezone | Asia/Tehran |

Authentication is session-based. The project does not use JWT or bearer-token authentication. The intended frontend/API deployment is same-origin, using Django session cookies and CSRF protection.

## Implemented backend capabilities

- Custom Django User model using a normalized Iranian phone number as the login identifier.
- Secure phone-based Django admin and staff/customer password handling.
- DRF foundation with SessionAuthentication, global authenticated permissions, JSON-only rendering, pagination, and anonymous/authenticated throttling.
- Public health endpoint: `GET /api/v1/health/`.
- CSRF bootstrap: `GET /api/v1/auth/csrf/`.
- Current user: `GET /api/v1/auth/me/`.
- Session logout: `POST /api/v1/auth/logout/`.
- OTP request and verification:
  - `POST /api/v1/auth/otp/request/`
  - `POST /api/v1/auth/otp/verify/`
- Console development SMS provider and Kavenegar provider integration.
- Versioned geographic source/release records and import validation tooling.
- Approved 1404 geographic release imported and verified: 31 provinces and 1,481 cities.
- Public, read-only province and city APIs.
- Customer address CRUD, ownership enforcement, validation, default-address management, and PostgreSQL transaction/locking safeguards.
- Public catalog APIs for categories, brands, collections, product listing/detail, search, filters, and sorting.
- Wishlist APIs, guest/authenticated cart operations and merge, checkout, customer order history/detail/actions, and payment workflows.
- Selected staff order/payment actions, including card-transfer review/receipt and COD collection; these are limited operational endpoints, not a complete administration API.

## Frontend and authentication status

- React + TypeScript + Vite storefront, Persian RTL design system, routing, shared authentication state, and Vite development proxy are implemented.
- Storefront routes cover Home, Catalog, Search, Product, Cart, Checkout, Login, Account, Addresses, Orders, Order Detail, and Wishlist.
- Customer authentication uses Iranian phone number + OTP, Django sessions, cookies, and CSRF. JWT/bearer-token authentication is not used.
- PR #5 merged the storefront/commerce integration into `main`, connecting the frontend to catalog, wishlist, cart, checkout, order, address, and payment APIs. Its reported frontend lint and production build checks passed.
- PR #9 merged the Phase 5.4C Admin Foundation into `main` (`9cbf2c9`): `/admin/login`, protected `/admin`, a separate Persian RTL administration layout, and an initial dashboard.
- Staff authentication uses the existing session + CSRF flow. The administration layout is separate from the storefront layout; staff authentication does not merge or overwrite guest cart identity.
- Manual browser verification reported by the operator covered staff login/dashboard/logout, protected-route behavior after logout, customer denial from `/admin`, continued storefront/catalog/cart operation, and customer session persistence after refresh.
- Frontend lint, production build, and diff checks for PR #9 were reported as passing by the operator.

Not yet complete or not established by current verification:

- Phase 5.4D admin operational screens are implemented and committed on `integration/lovable-v3`, pending integration into `main`. Static API-contract, permission, and UI-state review is recorded in `CHANGELOG.md`; build, lint, runtime permission checks, and API-backed browser checks remain outstanding. They are not yet test-verified.
- Product/variant media deletion is not available through the current staff API; no delete route is registered. The admin UI therefore offers no deletion action.
- Variant/product attribute-value writes have no admin endpoint. The color/size write proposal remains internal and pending approval; no such UI or write API is implemented.
- Phase 5.4E security and workflow verification, including real-browser checks against the actual backend.
- Full real-browser end-to-end verification of the customer journey through checkout and payment outcomes.
- Production-selected/configured online payment gateway and live SMS delivery.
- Production same-origin deployment, shipping charges, taxes, discounts/promotions, and full fulfillment/delivery workflows.
## API overview

The versioned API is under `/api/v1/`. The following endpoint groups are implemented; individual methods and permissions are enforced by the corresponding views.

| API group | Representative routes |
|---|---|
| Health and authentication | `/health/`, `/auth/csrf/`, `/auth/me/`, `/auth/logout/`, `/auth/otp/request/`, `/auth/otp/verify/`, `/auth/staff/login/` (staff password sign-in; session and CSRF, no JWT) |
| Geographic data | `/locations/provinces/`, `/locations/cities/` |
| Customer addresses | `/account/addresses/`, `/account/addresses/{id}/`, `/account/addresses/{id}/set-default/` |
| Public catalog | `/catalog/categories/`, `/catalog/brands/`, `/catalog/collections/`, `/catalog/products/`, `/catalog/products/{slug}/` |
| Wishlist | `/wishlist/` and its item/merge operations |
| Guest and customer cart | `/cart/guest/`, `/cart/`, cart item operations, and merge |
| Checkout and customer orders | `/checkout/`, `/orders/`, `/orders/{id}/`, and supported order actions |
| Payments | Payment callback, retry, and card-transfer submission workflows |
| Selected staff operations | Authorized order cancellation, card-transfer review/receipt, COD collection, and ambiguous-payment reconciliation |
| Staff administration APIs (merged PR #8) | Product variants/media, collections/attributes, inventory/transfers, customers/addresses, orders/payments, and card-transfer review queue |
| Admin operational UI (implemented on `integration/lovable-v3`; verification and merge pending) | Product/catalog, taxonomy, inventory/transfers, orders/payments/card transfers, and customer screens on `integration/lovable-v3` |

Customer address ownership is derived from the authenticated session, never from request data. The address model stores a City foreign key; Province is derived through City. Address fields include district and street.

**Administration boundary:** Phase 5.4B staff APIs are merged into `main` through PR #8, and the Phase 5.4C Admin Foundation is merged through PR #9. The Phase 5.4D pages on `integration/lovable-v3` are implemented and committed, pending integration and runtime verification; they do not change the existing session/CSRF architecture or business rules. Product/variant media removal and attribute-value writes are not supported by the staff API; the latter remains a proposal pending approval. Review moderation remains blocked on missing domain foundations; do not invent its workflow. Phase 5.4E verification remains planned.

## Repository layout

```text
medisa-store/
├── backend/
│   ├── accounts/             # User model, phone normalization, OTP and auth APIs
│   ├── addresses/            # CustomerAddress model, serializers, services and APIs
│   ├── config/               # Django settings and versioned API configuration
│   ├── data/
│   │   ├── 1404/iran.csv      # Approved geographic source dataset
│   │   └── geo_1404.xlsx     # Source workbook retained for reference
│   ├── locations/            # Province/city models, import tooling and public APIs
│   ├── .env.example          # Environment template
│   ├── manage.py
│   ├── manage_isolated_tests.py
│   └── requirements.txt
├── frontend/                 # React + TypeScript + Vite application
├── docs/
│   ├── TASK10_CUSTOMER_ADDRESSES_DESIGN.md
│   └── PHASE_5_4D_VARIANT_ATTRIBUTE_WRITE_PROPOSAL.md  # internal proposal, pending approval
├── PLAN.md
├── CHANGELOG.md
└── README.md
```

## Windows prerequisites

- Python 3.14
- PostgreSQL 18
- Git
- Node.js (current LTS) and npm for frontend development

The commands below use PowerShell.

## Backend setup

### 1. Create or activate the virtual environment

The backend virtual environment is expected at `backend\.venv`.

If it does not exist yet:

```powershell
py -3.14 -m venv backend\.venv
```

Activate it from the repository root:

```powershell
& .\backend\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install -r backend\requirements.txt
```

### 3. Configure environment variables

If `backend\.env` already exists, preserve it. Otherwise copy the example:

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` and provide real local values. Never commit or share the real file.

Important settings include:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- `DB_HOST`, `DB_PORT`
- OTP HMAC keys and selected SMS provider settings

### 4. Database safety

The existing MEDISA database is named `medisa_db`. If it already exists, preserve it. Never drop, recreate, or reset it to get a clean development environment.

For a fresh installation only, create a PostgreSQL role and database according to your local security requirements, then configure the connection in `backend\.env`.

Review every migration before applying it to the existing database. In particular, `addresses.0002_replace_address_line_with_district_and_street` contains a data-preservation guard and has **not** been applied to the existing primary database. Do not bypass its guard or apply it without a separate review and explicit approval.

The approved geographic 1404 release has already been imported. Do not rerun the import as part of routine setup or testing.

### 5. Run the backend

From the repository root:

```powershell
Set-Location backend
python manage.py check
python manage.py runserver
```

The development server is normally available at `http://127.0.0.1:8000/`. Django admin is at `/admin/`.

## Tests and migration checks

**Important:** never run tests against `medisa_db`. Use the isolated test runner and the separate, pre-provisioned `test_medisa_db` database.

From the `backend` directory, run the full suite with:

```powershell
.\.venv\Scripts\python.exe manage_isolated_tests.py test --keepdb
```

The Part 6 feature branch's latest local full-suite verification completed **605 tests successfully** using `manage_isolated_tests.py test -v 2 --keepdb`; the focused regression test for preventing staff from reviewing their own card-transfer receipts also passed. GitHub Actions independently passed both `push` and `pull_request` runs for PR head `5a9eef7`: Django system checks passed, the migration check reported `No changes detected`, and all **605 isolated backend tests passed** in 58.315 seconds.

Check model/migration consistency without creating a migration:

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.isolated_test_settings
```

The isolated settings target the test database. Do not replace them with production settings when running tests.

## Geographic data

The approved source dataset is stored under `backend/data/1404/iran.csv`; the accompanying workbook is `backend/data/geo_1404.xlsx`. Geographic source data is versioned in the repository and is not fetched at runtime.

The imported 1404 release contains:

- 31 provinces
- 1,481 independent cities
- Source provenance and SHA-256 recorded in the database

Future geographic updates must follow the dry-run, review, explicit approval, and atomic import workflow. Do not run an import without explicit approval.

## Project documentation

- [PLAN.md](PLAN.md) — phases, completed work, next milestones, and safety rules.
- [CHANGELOG.md](CHANGELOG.md) — user-facing record of notable project changes.
- [Task 10 design and as-built status](docs/TASK10_CUSTOMER_ADDRESSES_DESIGN.md) — approved design decisions and implementation status.
- [Phase 5.4D variant attribute write proposal](docs/PHASE_5_4D_VARIANT_ATTRIBUTE_WRITE_PROPOSAL.md) — proposal only, pending approval; nothing is implemented.

## Security notes

- Never commit `backend\.env`, real credentials, secret keys, database dumps, or private customer data.
- Keep production and test databases separate.
- Preserve session authentication and CSRF protections.
- Do not introduce JWT/token authentication without a deliberate architecture review.
- Behind a reverse proxy, set `MEDISA_TRUSTED_PROXY_IPS` to that proxy only. Forwarded client addresses are otherwise ignored, and staff sign-in quotas use `REMOTE_ADDR`.
- Review migrations and data operations before execution.
- Do not mark an API or workflow complete until implementation and tests verify it.
