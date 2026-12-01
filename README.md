# MEDISA (مدیسا)

> استایل تو، امضای تو

MEDISA is a Persian-language, right-to-left (RTL) women's fashion e-commerce store for customers in Iran.

**Status:** early development. The backend skeleton (Django project and a custom phone-number-based `User` model) exists. The storefront, API endpoints and frontend application are not built yet.

## Architecture

| Layer | Technology |
|---|---|
| Frontend (planned) | React, TypeScript, Vite, React Router, TanStack Query, React Hook Form, Zod |
| Backend | Python 3.14, Django 6.1, Django REST Framework |
| Database | PostgreSQL 18 |

All user-facing UI is Persian and RTL. Code and technical documentation are in English.

```text
medisa-store/
├── backend/
│   ├── .venv/              # local virtual environment (not committed)
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example        # template; copy to .env (never commit .env)
│   ├── config/             # Django project settings and URLs
│   └── accounts/           # custom User model (login by phone number)
├── frontend/               # exists but is empty; not yet initialized as a Vite/React app
└── README.md
```

## Windows prerequisites

- **Python 3.14** (the `py` launcher is recommended)
- **PostgreSQL 18** with `psql` available (see the note in the database section)
- **Git**
- **Node.js** (current LTS) is only needed once the frontend is initialized

The commands below are for PowerShell. Run them from the repository root unless a `cd` says otherwise.

## Backend setup

### 1. Create and activate the virtual environment

The virtual environment lives in `backend\.venv`.

If `backend\.venv` already exists, skip the creation command and only activate it.

```powershell
# Only if backend\.venv does not exist yet:
py -3.14 -m venv backend\.venv

# Always:
& .\backend\.venv\Scripts\Activate.ps1
```

If PowerShell blocks the activation script, allow local scripts for your user and retry:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 2. Install backend requirements

Run this on a fresh environment. If your environment already has the pinned versions installed, there is nothing to do.

```powershell
python -m pip install -r backend\requirements.txt
```

### 3. Configure environment variables

If `backend\.env` already exists, keep it and skip the copy command.

```powershell
Copy-Item backend\.env.example backend\.env
```

Edit `backend\.env` and replace every `REPLACE_WITH_*` placeholder. The settings refuse to start while placeholders or required values are missing.

| Variable | Purpose |
|---|---|
| `DJANGO_SECRET_KEY` | Django secret key. Generate a new one (see below). |
| `DJANGO_DEBUG` | `True` for local development only. Must be `False` in production. |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts. Required when `DJANGO_DEBUG` is `False`. |
| `DJANGO_EMAIL_BACKEND` | Optional in debug mode (console backend). Required when `DJANGO_DEBUG` is `False`. |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD` | PostgreSQL credentials. |
| `DB_HOST`, `DB_PORT` | Default `127.0.0.1` and `5432`. |

Generate a secret key and paste it into `DJANGO_SECRET_KEY` (keep it in double quotes):

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Never commit `backend\.env` or share its contents.

### 4. PostgreSQL database and user (fresh installation only)

> **Skip this step if `medisa_db` and `medisa_user` already exist.** The commands below are only for a fresh installation on a machine that has no MEDISA database yet. Never drop or recreate an existing database that holds data.

Open `psql` as a PostgreSQL administrator. The `psql` executable is typically in the `bin` folder of your PostgreSQL installation. Add that folder to `PATH` or use the SQL Shell shortcut from the installer.

```powershell
psql -h 127.0.0.1 -U postgres
```

Then run the following SQL. Choose your own strong password and use the same one in `DB_PASSWORD`:

```sql
CREATE ROLE medisa_user WITH LOGIN PASSWORD 'CHOOSE_A_STRONG_PASSWORD';
CREATE DATABASE medisa_db OWNER medisa_user ENCODING 'UTF8';
```

To run `python manage.py test`, Django has to create a temporary test database, so the role needs permission to do so. This is for development machines only:

```sql
ALTER ROLE medisa_user CREATEDB;
```

### 5. Run migrations and start the backend

```powershell
cd backend
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- `migrate` applies only unapplied migrations. Do not delete or reset the database to "start clean".
- Skip `createsuperuser` if you already have an admin account.
- Users are identified by phone number in E.164 format, for example `+989121234567`.
- The development server runs at `http://127.0.0.1:8000/`. The admin site is at `/admin/`.

### Useful commands

Run these from the `backend` directory:

```powershell
python manage.py check                              # configuration check
python manage.py makemigrations --check --dry-run   # detect model/migration drift without writing
python manage.py test                               # run the test suite (currently empty)
```

## Frontend setup (future)

The `frontend/` directory exists but is empty. It has not been initialized as a Vite/React application yet. A later milestone will add:

- a Vite + React + TypeScript app with Persian RTL layout and the MEDISA brand theme
- React Router, TanStack Query, React Hook Form and Zod
- a Vite dev-server proxy to the Django backend

Setup commands will be documented here when the frontend is initialized.

## Security notes

- Keep `backend\.env` out of version control. `.gitignore` already excludes `.env` files and keeps only `.env.example`.
- Do not use development settings (`DJANGO_DEBUG=True`) in production.
- Never commit real passwords, secret keys or database dumps.