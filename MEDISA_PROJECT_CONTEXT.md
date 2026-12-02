# MEDISA — Current Project Status

Last updated: 2026-12-02

## 1. Repository and Environment

- Local path: `D:\Project\medisa-store`
- Git branch: `main`
- GitHub: https://github.com/hamedkavir/medisa-store
- Backend: `backend/`
- Virtual environment: `backend\.venv`
- Database: PostgreSQL, `medisa_db`
- The existing database must be preserved.
- The real `backend/.env` file exists and must remain private.

## 2. Architecture

- Backend: Django and Django REST Framework.
- Database: PostgreSQL.
- Custom user model: `accounts.User`.
- Authentication identifier: `phone_number`.
- Phone numbers are normalized and stored in E.164 format.
- Planned frontend: React, TypeScript, and Vite.
- Authentication direction: OTP-based login with Django sessions.
- Project language: Persian (`fa`).
- Timezone: `Asia/Tehran`.

## 3. Completed Work — Phase 1

### Initial Setup

- Django project created under `backend/config`.
- PostgreSQL connection configured.
- Custom User model created in `accounts`.
- User uses `phone_number` as `USERNAME_FIELD`.
- Username field removed.
- Phone number is unique and E.164 validated.
- `AUTH_USER_MODEL = "accounts.User"`.
- Initial migration created.

### Task 2 — Settings and Environment Validation

Completed, tested, committed, and pushed.

- Environment variables loaded from `backend/.env`.
- Environment validation added.
- `ALLOWED_HOSTS` is environment-driven.
- Email backend configuration corrected.
- Secret and database configuration validation added.

### Task 3 — Dependencies and Documentation

Completed, tested, committed, and pushed.

- `backend/requirements.txt` created with pinned dependencies.
- Root `README.md` created.
- Installed dependencies verified.

### Task 4 — Iranian Phone Normalization

Completed, tested, committed, and pushed.

- Shared phone normalization helper added.
- Supports Iranian local and international formats.
- Supports Persian and Arabic-Indic digits.
- Normalized values stored in canonical E.164 format.
- Invalid numbers are rejected.

### Task 5 — Secure Phone-Based User Admin

Completed, tested, committed, and pushed.

- Custom phone-based Django UserAdmin.
- Customer creation requires only a phone number.
- New customers receive unusable passwords.
- Customer password changes through the admin are denied.
- Staff password management uses the dedicated password-change workflow.
- Staff password remains intact during ordinary profile editing.
- Demoting staff to a customer makes the password unusable.
- A non-staff user cannot remain a superuser.

Verification:
- Django system check passed.
- Migration consistency check passed.
- 81 accounts tests passed at Task 5 completion.
- Manual admin workflows verified.
- Read-only database checks confirmed:
  - Non-staff superusers: 0
  - Non-staff users with usable passwords: 0

### Task 6 — DRF API Foundation

Completed, tested, committed, and pushed.

- SessionAuthentication only.
- `IsAuthenticated` as global default permission.
- JSON renderer only; Browsable API disabled.
- Page-number pagination:
  - Default page size: 20
  - Maximum page size: 100
- Anonymous and authenticated throttling configured.
- Versioned API namespace: `/api/v1/`.
- Public health endpoint: `GET /api/v1/health/`.
- Protected endpoint behavior and actual DRF 401/403 behavior tested.

### Task 7 — Persian Localization

Completed, tested, committed, and pushed.

- `LANGUAGE_CODE = "fa"`.
- `TIME_ZONE = "Asia/Tehran"` preserved.
- Custom phone validation messages translated.
- Relevant form and admin messages translated.
- Localization tests added.

### Phase 1 Final Verification

- `python manage.py check` — passed.
- `python manage.py makemigrations --check --dry-run` — no changes detected.
- All 96 tests passed in the locally executed test suite.
- Health endpoint manually verified.
- `git diff --check` — passed.
- No database reset or recreation performed.
- Migration `0002_alter_user_phone_number` was created and reviewed.
- Its SQL was verified as a no-op.
- Migration 0002 has not been applied to the database.

## 4. Git Status (verified locally 2026-12-02)

- Branch: `main`, synchronized with `origin/main`; working tree clean.
- Latest implementation commit: `0dd84df` (DRF API foundation and Persian localization).
- Latest repository commit: `c5b125a` (docs: add project plan and current status). Documentation only.

| Commit | Message | Task(s) (inferred from commit message) |
|---|---|---|
| `c4c369d` | chore: initialize MEDISA Django backend | 1 |
| `5395832` | fix: harden Django environment configuration | 2 |
| `aae2448` | docs: add MEDISA setup guide and backend requirements | 3 |
| `b829c03` | feat: normalize Iranian mobile phone numbers | 4 |
| `336c1e1` | feat: add secure phone-based user admin | 5 |
| `0dd84df` | feat: add DRF API foundation and Persian localization | 6 and 7 |
| `c5b125a` | docs: add project plan and current status | documentation |

## 5. Migration State (verified locally 2026-12-02)

- `accounts.0001_initial`: tracked in Git and applied to `medisa_db`.
- `accounts.0002_alter_user_phone_number`: tracked in Git (committed), NOT applied to `medisa_db`.
  Its SQL was inspected locally and is a no-op. Migration 0002 has not changed the database.
- Migration `0002` remains pending. Its application will be revisited when the next migrations are planned.
  No migration may be applied without explicit approval.
