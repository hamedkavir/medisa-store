# MEDISA (مدیسا)

> استایل تو، امضای تو

MEDISA is a Persian-language, right-to-left (RTL) women's fashion e-commerce project for customers in Iran.

**Current status (2026-12-04):** the Django backend foundation and phone/OTP session authentication are implemented. The geographic reference-data foundation is implemented and the approved 1404 dataset has been imported. The customer address model exists; address and public location APIs are still pending. The React frontend has not been initialized.

## Architecture

| Layer | Technology / status |
|---|---|
| Backend | Python 3.14, Django 6.1, Django REST Framework |
| Database | PostgreSQL 18 |
| Authentication | Phone number + OTP, Django sessions, CSRF |
| Frontend | React, TypeScript, Vite — planned, not initialized |
| Localization | Persian (Farsi), RTL |
| Timezone | Asia/Tehran |

Authentication is session-based. The project does not use JWT or bearer-token authentication. The intended frontend/API deployment is same-origin, using Django session cookies and CSRF protection.

## Implemented backend capabilities

- Custom Django User model using a normalized Iranian phone number as the login identifier.
- Secure phone-based Django admin and staff/customer password handling.
- DRF API foundation with JSON-only responses, session authentication, global authenticated permissions, pagination, and throttling.
- Public health endpoint: `GET /api/v1/health/`.
- CSRF bootstrap: `GET /api/v1/auth/csrf/`.
- Current user: `GET /api/v1/auth/me/`.
- Session logout: `POST /api/v1/auth/logout/`.
- OTP request and verification:
  - `POST /api/v1/auth/otp/request/`
  - `POST /api/v1/auth/otp/verify/`
- Console development SMS provider and Kavenegar provider integration.
- Geographic models and auditable, versioned source-release/import tooling.
- Approved 1404 geographic data imported and verified: 31 provinces and 1,481 cities.
- CustomerAddress model foundation and database constraint for one default address per customer.

**Not implemented yet:** customer address CRUD/set-default APIs, public province/city APIs, and the React storefront.

## Repository layout

```text
medisa-store/
├── backend/
│   ├── accounts/             # User model, phone normalization, OTP and auth APIs
│   ├── addresses/            # CustomerAddress model; APIs pending
│   ├── config/               # Django settings and versioned API configuration
│   ├── data/
│   │   ├── 1404/iran.csv      # Approved geographic source dataset
│   │   └── geo_1404.xlsx     # Source workbook retained for reference
│   ├── locations/            # Province/city and geographic release/import tooling
│   ├── .env.example          # Environment template
│   ├── manage.py
│   └── requirements.txt
├── frontend/                 # Not initialized yet
├── PLAN.md                   # Current project plan and task status
└── README.md
```

## Windows prerequisites

- Python 3.14
- PostgreSQL 18
- Git
- Node.js (current LTS) when frontend development begins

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
- OTP HMAC keys and the selected SMS provider settings

### 4. Database safety

The existing MEDISA database is named `medisa_db`. If it already exists, preserve it. Never drop, recreate, or reset it to get a clean development environment.

For a fresh installation only, create a PostgreSQL role and database according to your local security requirements, then configure the connection in `backend\.env`.

Production/local application migrations must be reviewed and explicitly approved before they are applied. Do not run geographic imports again as part of routine setup; the approved 1404 release has already been imported into the project database.

### 5. Run the backend

From the repository root:

```powershell
Set-Location backend
python manage.py check
python manage.py runserver
```

The development server is normally available at `http://127.0.0.1:8000/`. Django admin is at `/admin/`.

## Tests and migration checks

**Important:** never run the test suite against `medisa_db`. Use the isolated test settings and the separate, pre-provisioned `test_medisa_db` database.

Set the test database credentials in the current PowerShell process (the password is requested securely):

```powershell
$env:MEDISA_TEST_DB_USER = "your_test_database_user"
$securePassword = Read-Host "Test database password" -AsSecureString
$env:MEDISA_TEST_DB_PASSWORD = [System.Net.NetworkCredential]::new("", $securePassword).Password
```

Run the full suite from the `backend` directory:

```powershell
.\.venv\Scripts\python.exe manage.py test --keepdb --settings=config.isolated_test_settings
```

The latest verified full run completed **284 tests successfully**.

Check model/migration consistency without creating a migration:

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.isolated_test_settings
```

The isolated settings do not load the real `.env` file and target only `test_medisa_db`. Do not replace these settings with production settings when running tests.

## Geographic data

The approved source dataset is stored locally under `backend/data/1404/iran.csv`; the accompanying workbook is `backend/data/geo_1404.xlsx`. Geographic source data is versioned in the repository and is not fetched at runtime.

The imported 1404 release contains:

- 31 provinces
- 1,481 independent cities
- Source provenance and SHA-256 recorded in the database

Future geographic updates must follow the dry-run, review, explicit approval, and atomic import workflow documented in the backend implementation. Do not run an import without explicit approval.

## Project documentation

See [PLAN.md](PLAN.md) for completed work, current Task 10 status, remaining milestones, verification results, and project safety rules.

## Security notes

- Never commit `backend\.env`, real credentials, secret keys, database dumps, or private customer data.
- Keep production and test databases separate.
- Preserve session authentication and CSRF protections.
- Do not introduce JWT/token authentication without a deliberate architecture review.
- Review migrations and data operations before execution.
