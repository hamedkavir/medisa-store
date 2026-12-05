# MEDISA (مدیسا)

> استایل تو، امضای تو

MEDISA is a Persian-language, right-to-left (RTL) women's fashion e-commerce project for customers in Iran.

**Current status (2026-12-05):** Backend Phase 1–3 is implemented. The React/TypeScript/Vite frontend foundation and store page UIs are implemented, and authentication is integrated end-to-end with Django SessionAuthentication and CSRF. A real Django + Vite test verified new-customer OTP registration, session persistence after reload, and logout. Store-domain product/catalog/search/cart/wishlist/checkout/order backend APIs and their frontend data integration remain pending.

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

## Frontend and authentication status

- The React + TypeScript + Vite frontend foundation, Persian RTL design system, routing, store layout, and page UIs are implemented.
- Login and Account share a single `AuthProvider` state. Authentication remains session-based with CSRF; no JWT or bearer token is used.
- The real integration test on **2026-12-05** used the actual Django backend and actual Vite frontend through the same-origin Vite development proxy. No mock or fetch stub was used.
- A previously unregistered test number returned `USER_NOT_FOUND` before the test.
- OTP request returned HTTP 200. The development console provider was used to obtain the code privately. OTP verification returned HTTP 200 and automatically created a normal customer account.
- The login success screen appeared, and `/account` loaded the account information.
- A full page reload followed by `GET /api/v1/auth/me/` returned HTTP 200, confirming the session persisted.
- `GET /api/v1/auth/csrf/` returned HTTP 200. `POST /api/v1/auth/logout/` returned HTTP 200. After reload, `GET /api/v1/auth/me/` returned HTTP 403, confirming session invalidation.
- An earlier failed test used a staff/superuser number. Current policy intentionally denies OTP customer login to staff, superuser, and inactive accounts. The challenge was consumed but login was rejected. This is expected behavior covered by backend tests, not an OTP defect.
- No phone numbers, OTP values, cookies, CSRF tokens, or other personal data are recorded here.

Not yet verified or integrated:

- Product/catalog/search/cart/wishlist/checkout/order backend APIs and real data integration.
- Frontend customer-address management page.
- Live Kavenegar SMS delivery in production.
- Production same-origin deployment; the verified test used the Vite development proxy.

## API overview

| Method | Endpoint | Access |
|---|---|---|
| GET | `/api/v1/health/` | Public |
| GET | `/api/v1/auth/csrf/` | Public |
| GET | `/api/v1/auth/me/` | Authenticated session |
| POST | `/api/v1/auth/logout/` | Authenticated session + CSRF |
| POST | `/api/v1/auth/otp/request/` | Public + CSRF |
| POST | `/api/v1/auth/otp/verify/` | Public + CSRF |
| GET | `/api/v1/locations/provinces/` | Public |
| GET | `/api/v1/locations/cities/` | Public; optional `province_id` filter |
| GET, POST | `/api/v1/account/addresses/` | Active customer session |
| GET, PATCH, DELETE | `/api/v1/account/addresses/{id}/` | Owner active customer session |
| POST | `/api/v1/account/addresses/{id}/set-default/` | Owner active customer session |

The address model stores a City foreign key; Province is derived through City. Address fields include district and street. Customer ownership is taken from the authenticated session, never from request data.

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
│   └── TASK10_CUSTOMER_ADDRESSES_DESIGN.md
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

The latest recorded full-suite verification completed **323 tests successfully**.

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

## Security notes

- Never commit `backend\.env`, real credentials, secret keys, database dumps, or private customer data.
- Keep production and test databases separate.
- Preserve session authentication and CSRF protections.
- Do not introduce JWT/token authentication without a deliberate architecture review.
- Review migrations and data operations before execution.
- Do not mark an API or workflow complete until implementation and tests verify it.
