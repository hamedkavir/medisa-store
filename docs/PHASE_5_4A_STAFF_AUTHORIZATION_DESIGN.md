# Phase 5.4A — Staff Authentication and Authorization Design

**Status:** Proposed design only. No implementation, migration, or data change is authorized by this document.

## Current implementation

- `accounts.User` extends Django `AbstractUser`, uses unique normalized `phone_number` as `USERNAME_FIELD`, and inherits Django's `is_active`, `is_staff`, `is_superuser`, `groups`, and `user_permissions` facilities.
- Customer accounts are created by OTP verification and have unusable passwords. The staff workflow is password-based: Django Admin uses Django authentication, staff passwords are set through its dedicated password-change view, and ordinary customer accounts cannot use that flow. The User admin enforces `is_staff=False => is_superuser=False` and makes a demoted staff password unusable.
- Customer OTP login intentionally excludes staff, superusers, and inactive accounts. This approved Task 9 behavior remains unchanged.
- DRF uses `SessionAuthentication`, global `IsAuthenticated`, Django session/CSRF middleware, and general anonymous/user throttles. JWT/bearer authentication is not present and must not be added.
- `GET /api/v1/auth/csrf/`, `GET /api/v1/auth/me/`, and authenticated `POST /api/v1/auth/logout/` exist. `/me/` currently returns only `id`, phone, names, and `phone_verified`; tests explicitly verify it omits staff flags, groups, and permissions.
- Django Admin is mounted at `/admin/`. Existing staff API actions are limited to order cancellation, card-transfer review/receipt, COD confirmation/collection/voiding, and ambiguous-payment reconciliation. Their views require authentication and `IsAdminUser`; the domain services also check action permissions where defined. This is not a complete administration API or React panel.
- Django model permissions (view/add/change/delete) are available. Repository-defined custom permissions found in the inspected commerce models are: `orders.confirm_cod_order`, `orders.cancel_preparing_order`, `payments.reconcile_ambiguous_payment`, `payments.review_cardtransfersubmission`, `payments.record_cod_collection`, `payments.void_codcollection`, `inventory.change_reservation_policy`, and `inventory.close_warehousetransfer_shortage`. No project-defined named Group catalogue was found in the inspected code; database Group rows were not inspected.

## Gaps

1. There is no staff sign-in API for the React client and `/me/` does not give the client enough information to gate staff routes or permission-specific navigation.
2. `is_staff` is Django Admin eligibility, not a complete business authorization policy. The existing `IsAdminUser` checks do not replace per-action permission checks.
3. Existing Django groups and per-user permissions are usable, but no approved mapping from existing permissions to future administration screens/workflows is recorded. Most planned administration APIs do not yet exist.
4. The existing API's general throttles are not a staff-login-specific brute-force policy.

## Proposed architecture

- Keep Django sessions and CSRF as the sole browser authentication mechanism. Reuse Django's password hashing and configured password validators. Do not allow staff login through customer OTP.
- Add a dedicated, CSRF-protected password login endpoint for active staff (`is_active and is_staff`), backed by Django `authenticate()` and `login()`. Do not build a second credential store. Use generic failure responses, rotate the session/CSRF state on success, and apply an explicitly approved login throttle before production.
- Reuse the existing authenticated, CSRF-protected logout endpoint. Invalidate the Django session server-side and clear client auth state after success.
- Keep access tiers aligned to existing Django flags: active non-staff customers; active staff; and active staff superusers. Django's existing superuser permission bypass remains a high-privilege exception; it must not be treated as a routine staff role. Do not create commercial role names. Use Django `Group` only as a bundle of existing permissions once workflow mappings are approved; direct user permissions remain Django-supported but should be exceptional and reviewed.

## Proposed API contract

| Method and path | Contract |
|---|---|
| `GET /api/v1/auth/csrf/` | Existing public CSRF bootstrap; unchanged. |
| `POST /api/v1/auth/staff/login/` | New. JSON `{ "phone_number": string, "password": string }`; require the CSRF cookie and matching `X-CSRFToken`; accept only active staff; return a safe user summary and fresh CSRF token. Never return/store the password. Use a generic denial for invalid credentials and ineligible accounts. |
| `GET /api/v1/auth/me/` | Extend the existing safe response with `is_staff`, `is_superuser`, and sorted effective Django permission strings (`app_label.codename`; group plus direct permissions). These fields describe the current session for UI gating only; do not return password data, raw permission assignments, or group membership names. Preserve existing profile fields. |
| `POST /api/v1/auth/logout/` | Existing authenticated session logout; same endpoint for customers and staff, with CSRF. |

`/api/v1/auth/staff/login/` should explicitly use `csrf_protect`: DRF's session CSRF check does not protect an anonymous login request by itself. The client must not infer access from a submitted role, group, or URL parameter. All protected API views/services remain authoritative.

## Permission model and panel route protection

- Use Django's built-in per-model permissions and the custom codenames listed above. Add a new permission only when an approved Phase 5.4B action needs it; do not create role names or permissions solely to decorate the UI.
- For a React admin route, first require a valid session and `is_staff`; then show an action only when its matching effective permission exists. Treat a non-staff customer as forbidden, not as a staff user. A frontend guard improves navigation but never secures data.
- Every management API must enforce `IsAuthenticated`, active/staff eligibility, and the exact Django permission at the endpoint/service boundary. Scope object queries and mutations server-side. Retain `IsAdminUser` only as the staff gate, not as the only check for sensitive operations. Superusers follow Django's standard permission bypass.
- Keep the current customer APIs/customer ownership rules separate. The customer OTP flow and customer data authorization must not be broadened to staff by a UI change.

## Required security tests

1. Staff password login: valid active staff succeeds; wrong password, inactive user, customer, staff without usable password, and unknown phone fail generically; failure throttling is enforced; login rotates session/CSRF state.
2. CSRF: staff login rejects absent/invalid CSRF; unsafe authenticated staff requests reject absent/invalid CSRF; valid cookie/header succeeds. Verify session cookie settings in production configuration.
3. `/me/`: customer receives no staff permissions; staff receives only effective permissions; superuser semantics match Django; no password/hash, group names, or private assignments leak.
4. Authorization matrix: anonymous, customer, staff with no permission, staff granted through a Group, staff granted directly, and superuser are checked against each protected endpoint, including object ownership and cross-customer IDs.
5. Logout invalidates the session; the old session cannot use `/me/` or staff APIs. Demotion/deactivation takes effect on subsequent requests. Customer OTP remains unavailable to staff/superuser/inactive accounts.
6. Frontend route tests verify anonymous redirect, customer denial, permission-based navigation, and clearing stale client state after logout; they do not substitute for API tests.

## Suggested implementation sequence

1. Approve the contract and remaining policy choices below; retain all already-approved OTP, session, and CSRF decisions.
2. In Phase 5.4B, implement the staff login endpoint and role-aware `/me/` metadata, then add focused API tests. Do not change models or authentication architecture unless separately approved evidence requires it.
3. Map each approved Phase 5.4B workflow to existing Django permissions; create Groups only after those mappings are approved. Keep the mapping in versioned project documentation/fixtures only if separately authorized.
4. In Phase 5.4C, add the React staff login and protected routes, using session state and effective permission strings for presentation only.
5. In Phase 5.4D, run the authorization matrix and session/CSRF workflows using the isolated test database and a safe staff test account.

## Decisions requiring user approval

1. Approve a dedicated phone-and-password `POST /auth/staff/login/` for the React panel, or explicitly keep staff authentication limited to Django Admin.
2. Approve extending `/auth/me/` with `is_staff`, `is_superuser`, and effective permission strings as specified, rather than introducing a separate staff-session endpoint.
3. Approve the policy that `is_staff` gates entry while action permissions govern capabilities, with Django's default superuser bypass retained; approve the exact staff-login throttle before deployment.
4. Approve the mapping of actual Django permissions to Phase 5.4B workflows and any Group assignments only after those workflows are defined. No named business roles are proposed here.
