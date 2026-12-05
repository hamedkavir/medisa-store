# MEDISA — Current Project Status

> **Historical status note (2026-12-05):** This file records the backend status through Task 9. For current frontend, shared-auth, and real OTP/session integration status, use `README.md`, `PLAN.md`, and `CHANGELOG.md`.

Last updated: 2026-12-03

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

## 4. Completed Work — Phase 2, Task 8

- Added `GET /api/v1/auth/csrf/` to issue the CSRF cookie and a usable token.
- Added `GET /api/v1/auth/me/` with minimal user fields; `phone_verified` is derived from `phone_verified_at`.
- Added `POST /api/v1/auth/logout/` using Django session logout.
- `SessionAuthentication` remains the only authentication mechanism.
- CSRF enforcement and session logout integration tests passed using a real Django session; staff access to `/auth/me/` is covered by tests.
- All 102 project tests passed using the separate `test_medisa_db` database.
- `python manage.py makemigrations --check --dry-run` reported no changes.
- Production database `medisa_db` was not modified.

## 5. Completed Work — Phase 2, Task 9: OTP Authentication

Task 9 is complete across three phases:

- **Phase A:** OTP challenge and throttle models, keyed HMAC digests, dedicated HMAC key validation, persistent database constraints, and seven-day history cleanup.
- **Phase B:** SMS provider abstraction, development Console provider, Kavenegar provider, and OTP Request API.
- **Phase C:** OTP Verify API, strict code validation, expiry and attempt limits, atomic one-time OTP consumption, customer creation/reuse, and Django session login.

Security and account behavior:

- `SessionAuthentication` remains the only authentication mechanism; JWT is not used.
- CSRF is explicitly enforced on the OTP request and verification endpoints.
- Request IP and Verify IP quotas are independent.
- Staff, superusers, and inactive users are denied OTP login.
- A new customer is created only after successful OTP verification.
- Successful login returns a fresh CSRF token.
- The User model schema was not changed.
- Kavenegar is implemented, but live SMS delivery has not been operationally verified in Production.

Verification:

- 35 focused OTP service and Verify API tests passed.
- All 207 backend tests passed.
- `makemigrations --check --dry-run --settings=config.test_settings` reported no changes.
- `git diff --check` reported no whitespace errors; only LF/CRLF warnings.
- Final Codex security review found no Critical, High, Medium, or Low findings.
- Migration `0003_phoneotp_phoneotpthrottle` exists in the repository and has not been applied to the primary `medisa_db` database.

## 6. Next Work — Phase 2, Task 10: Customer Addresses

**Status: Not started.** Planning scope only; no implementation decisions are approved yet.

Planning scope:

- Design an address model related to `User`.
- Plan create, view, edit, and delete address APIs.
- Define ownership checks that prevent access to another customer's addresses.
- Determine validation fields and rules appropriate for Iranian store addresses.
- Assess whether checkout requires a default address.

Decisions to resolve before implementation:

- Required fields and formats, including province, city, postal code, recipient details, and address lines.
- Whether multiple saved addresses and address-count limits are needed.
- Whether a default address is needed and what happens when it is changed or deleted.
- Which address fields are required by checkout and shipping workflows.

No Task 10 model, migration, API, or default-address behavior has been decided or implemented.

## 7. Git Status (verified locally 2026-12-03)

- Branch: `main`; working tree clean and `HEAD` matches `origin/main`.
- Latest commit: `b0639f3` (`feat: add OTP verification and session login`), pushed to `origin/main`.
- Previous Task 9 Phase A/B commit: `81e4ab4` (`feat: add OTP request flow and Kavenegar SMS provider`).

| Commit | Message | Task(s) (inferred from commit message) |
|---|---|---|
| `c4c369d` | chore: initialize MEDISA Django backend | 1 |
| `5395832` | fix: harden Django environment configuration | 2 |
| `aae2448` | docs: add MEDISA setup guide and backend requirements | 3 |
| `b829c03` | feat: normalize Iranian mobile phone numbers | 4 |
| `336c1e1` | feat: add secure phone-based user admin | 5 |
| `0dd84df` | feat: add DRF API foundation and Persian localization | 6 and 7 |
| `c5b125a` | docs: add project plan and current status | documentation |
| `81e4ab4` | feat: add OTP request flow and Kavenegar SMS provider | Task 9 Phase A/B |
| `b0639f3` | feat: add OTP verification and session login | Task 9 Phase C |

## 8. Migration State

- `accounts.0001_initial`: tracked in Git and applied to `medisa_db`.
- `accounts.0002_alter_user_phone_number`: tracked in Git (committed), NOT applied to `medisa_db`.
  Its SQL was inspected locally and is a no-op. Migration 0002 has not changed the database.
- Migration `0002` remains pending. Its application will be revisited when the next migrations are planned.
  No migration may be applied without explicit approval.
- Migration `0003_phoneotp_phoneotpthrottle` was created for Task 9 and has not been applied to the primary `medisa_db` database. The database has not been modified for Task 9.
