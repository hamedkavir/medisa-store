# MEDISA — Project Plan

## Project Overview

MEDISA is an online store built with:

- **Backend:** Python, Django, Django REST Framework
- **Database:** PostgreSQL
- **Frontend:** React, TypeScript, Vite
- **Authentication:** Phone number and OTP, using Django sessions
- **Localization:** Persian (Farsi), RTL
- **Timezone:** Asia/Tehran

## Phase 1 — Backend Foundation

**Status: Completed**

- [x] Task 1 — Django project setup, PostgreSQL configuration, and custom phone-based User model.
- [x] Task 2 — Environment configuration and validation.
- [x] Task 3 — Pinned dependencies and project documentation.
- [x] Task 4 — Iranian phone number normalization and E.164 validation.
- [x] Task 5 — Secure phone-based Django admin and user management.
- [x] Task 6 — Django REST Framework foundation:
  - SessionAuthentication
  - Global IsAuthenticated permission
  - JSON-only responses
  - Pagination
  - Anonymous and authenticated throttling
  - Versioned API namespace (`/api/v1/`)
  - Public health endpoint (`/api/v1/health/`)
- [x] Task 7 — Persian localization and timezone configuration.

### Phase 1 Verification

- Django system checks passed.
- Migration consistency check passed (no model changes detected).
- All 96 tests passed in the locally executed test suite.
- Health endpoint verified.
- Migration `0002_alter_user_phone_number` is committed in Git but NOT applied to the database; its SQL is a no-op.
- No database reset, recreation, or destructive operation has been performed.

## Pre-Phase 2 Decisions

- Status note: migration `0002_alter_user_phone_number` remains pending (no-op SQL). Its application will be revisited when planning the next migrations. No migration is applied without explicit approval.
- [x] Same-Origin SPA architecture approved for the API; CSRF bootstrap and Django session cookies are used without CORS.
- [ ] Define the OTP model and storage design for Task 9.

## Phase 2 — Authentication and Customer Accounts

### Task 8 — Accounts API

**Status: Completed**

- [x] `GET /api/v1/auth/csrf/` issues the CSRF cookie and usable token.
- [x] `GET /api/v1/auth/me/` returns minimal user details, including `phone_verified` derived from `phone_verified_at`.
- [x] `POST /api/v1/auth/logout/` requires authentication and ends the Django session.
- [x] SessionAuthentication remains the only authentication mechanism.
- [x] CSRF enforcement and session logout integration tests passed.
- [x] Staff access to `/auth/me/` is covered by tests; existing staff permissions and authentication behavior are preserved.
- [x] All 102 project tests passed using the separate `test_medisa_db` database.
- [x] `makemigrations --check --dry-run` reported no changes.
- [x] Production database `medisa_db` was not modified.
- No commit or push has been made for Task 8.

### Task 9 — OTP Authentication

- [ ] Design OTP flow to establish sessions through the Task 8 accounts API.
- [ ] Phone/OTP login and session establishment.
- [ ] OTP request endpoint
- [ ] OTP verification endpoint
- [ ] Development console/mock SMS provider
- [ ] OTP expiration and verification limits
- [ ] Resend cooldown and abuse protection
- [ ] Successful verification creates an authenticated session.
- [ ] Tests for success, expiration, invalid codes, and rate limits.

**Important:** Tasks 8 and 9 must be designed together because OTP verification establishes the customer's authenticated session.

### Task 10 — Customer Addresses

- [ ] Address model and migrations
- [ ] Address CRUD API
- [ ] Customer ownership and access control
- [ ] Default address handling
- [ ] Validation and API tests

## Phase 3 — Frontend Foundation

- [ ] React + TypeScript + Vite setup
- [ ] RTL and Persian localization
- [ ] MEDISA branding and design system
- [ ] Routing and application layout
- [ ] Authentication screens
- [ ] Session handling and protected routes
- [ ] Backend API integration

## Phase 4 — Store Core

- [ ] Product catalog
- [ ] Product categories
- [ ] Product variants
- [ ] Inventory and stock management
- [ ] Product search and filtering
- [ ] Shopping cart
- [ ] Checkout
- [ ] Order creation and order history

## Phase 5 — Commerce and Operations

- [ ] Payment gateway integration
- [ ] Shipping and delivery
- [ ] Discounts and promotional codes
- [ ] Content management
- [ ] Administrative workflows
- [ ] Production deployment and monitoring

## Project Safety Rules

1. Never delete, recreate, or reset the existing PostgreSQL database.
2. Keep the real `backend/.env` private. Never commit or share its contents.
3. Review code changes before applying them to the main project.
4. Run relevant tests after every implementation task.
5. Check migration changes carefully before applying them to the database.
6. Avoid unrelated refactoring and unnecessary dependencies.
7. Preserve existing functionality unless a change is explicitly planned.
8. Keep API authentication session-based unless the architecture is deliberately reviewed and changed.
9. Never introduce JWT or token authentication; the architecture is Django sessions + CSRF.
10. Never commit or push without explicit instruction.
11. Never modify the existing User model or existing migrations without explicit approval.

## Current Git Status

- Main branch: `main` (synchronized with `origin/main`, working tree clean as of 2026-12-02).
- Latest implementation commit: `0dd84df`.
- Latest repository commit: `c5b125a` (documentation only).
