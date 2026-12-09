# Phase 5.4B Part 1 — Staff Authentication & Authorization

## Scope and current state

This plan covers staff session login, staff authorization metadata, permission enforcement foundations, and audited access to sensitive customer fields. It does not implement the later admin API endpoints themselves.

**Existing:** `accounts.User` is an `AbstractUser` with unique E.164 `phone_number` as `USERNAME_FIELD`; Django supplies `is_active`, `is_staff`, `is_superuser`, groups and direct permissions. Django's default `ModelBackend` is in effect. Django Admin uses password authentication; its user form creates OTP-only customers with unusable passwords, while staff promotion/password management is a separate admin workflow. The public OTP request/verify endpoints are CSRF protected and OTP eligibility explicitly excludes staff, superusers and inactive accounts. DRF uses session authentication, global `IsAuthenticated`, and global anonymous/user throttles. `/auth/me/` currently returns profile fields only; `/auth/logout/` ends the session. Current staff order/payment endpoints use `IsAdminUser`, which checks `is_staff` rather than operation-specific permissions. Existing action permissions include order COD/cancellation and payment/card-transfer/COD reconciliation permissions. No custom sensitive-customer permission, generic customer-data access audit model/service, or staff login endpoint was found. `OrderEvent`, `PaymentEvent`, and inventory events record business changes and are not general read-access audits.

**Proposed:** Add a separate staff password login endpoint and effective permission metadata; enforce staff status plus the specific Django permission on each protected operation. Introduce the approved sensitive-data permission and durable access audit foundation before any admin endpoint returns sensitive customer fields. Keep Group grants explicit and reviewed; do not auto-grant to `is_staff` users.

## Likely files

Existing files likely to change:

- `backend/accounts/views.py` — staff login and `/me/` metadata.
- `backend/config/api_urls.py` — staff login route.
- `backend/accounts/models.py` — declare `view_sensitive_customer_data` and the shared audit record model owned by `accounts`.
- `backend/accounts/test_accounts_api.py` — `/me/` contract and existing auth expectations.
- `backend/accounts/test_otp_request_api.py` and `backend/accounts/test_otp_verify_api.py` — retain and extend customer/staff isolation assertions only as needed.
- `backend/config/settings.py` — register dedicated staff throttling and rates without changing customer OTP or global limits.
- `backend/accounts` migration after existing `0003_phoneotp_phoneotpthrottle.py` — permission and audit schema if the audit model is implemented here.
- `frontend/src/features/auth/types.ts` and `frontend/src/features/auth/auth-service.ts` — represent and parse the added `/me/` staff metadata if frontend state needs it; do not add an admin UI in this part.

Likely new files:

- `backend/accounts/permissions.py` — reusable active-staff gate and permission composition, if existing permission classes cannot express it cleanly.
- `backend/accounts/staff_throttling.py` — independent phone-and-IP staff login throttle.
- `backend/accounts/sensitive_data_audit.py` — one service for validated reason, canonical context/field list, and fail-closed audit creation.
- `backend/accounts/test_staff_auth_api.py`, `backend/accounts/test_staff_throttling.py`, and `backend/accounts/test_sensitive_data_audit.py` — focused regression/security coverage.

These are proposed paths, not existing infrastructure. The `accounts` app owns the shared audit model and service; other apps must reuse them rather than introduce competing audit systems. No Group seeding/assignment script is proposed.

## Staff login contract

Add `POST /api/v1/auth/staff/login/` with JSON `{ "phone_number": "…", "password": "…" }`. It is a public session-establishment endpoint, but must be `csrf_protect`-protected and called with the existing `/auth/csrf/` cookie/token flow (`credentials: include`, `X-CSRFToken`). Validate JSON shape, nonblank password, and normalize phone through the existing `normalize_iranian_mobile`; authenticate with Django's configured/default backend and the normalized phone. Permit only `is_active and is_staff`; this includes a valid superuser because Django superusers normally have `is_staff=True`. Reject customers, inactive accounts, unusable passwords, unknown numbers, and wrong passwords with the same generic 400/401 response so account eligibility is not disclosed. Malformed phone/input may receive a field validation 400. Do not create a password or OTP fallback, send SMS, or alter customer OTP responses.

On success use Django `login()` so normal session and CSRF rotation behavior applies. Return the safe current-user fields, staff flags and effective permissions, plus the rotated CSRF token if following the existing OTP login response contract. Never return password/hash, group assignments, or sensitive profile data. Logout remains the existing authenticated CSRF-protected session endpoint.

## `/auth/me/` and authorization

Add `is_staff`, `is_superuser`, and `permissions` to `/api/v1/auth/me/`. For authenticated customers, return false flags and an empty permission list. For staff, return sorted effective Django permission strings (`app_label.codename`) from `get_all_permissions()`. This reflects group and direct grants plus Django's normal superuser behavior; do not expose group names or invent role labels. Extend frontend auth types/parser so these values are not silently discarded.

For protected staff operations, require all of: authenticated session, active user, `is_staff`, and the operation's specific `has_perm("app_label.codename")`. Use a reusable staff base permission plus a per-view Django permission check (or a small composable DRF permission class). `IsAdminUser` alone is insufficient for least privilege. Do not rely on hidden UI controls or `/me/` as enforcement. Preserve ModelBackend's default superuser `has_perm()` behavior. Replace staff endpoints' broad staff-only gate only when each endpoint's appropriate existing permission is established; do not change their business behavior as part of this auth slice.

## Throttling

The staff login throttle is independent of both the global DRF anonymous/user rates and customer OTP history/rules. Enforce both limits independently; a login attempt proceeds only when both pass:

- At most **5 attempts per canonical phone number in 15 minutes**.
- At most **20 attempts per client IP in 1 hour**.

Count failed credential attempts; success must not erase recent failure history. Return a generic 429 with `Retry-After` when either limit is exhausted. Credential failures for unknown, ineligible, or incorrect-password accounts must remain indistinguishable. Existing OTP throttles and quotas remain unchanged. Do not store passwords or raw throttle keys in logs.

**Production configuration:** use a shared, persistent cache backend configured through Django's `CACHES`, with atomic counter/expiry behavior shared by every application worker and instance. Give staff-throttle keys a dedicated namespace and finite expiry aligned with the two windows. Production must not silently fall back to process-local memory; missing or unsuitable shared-cache configuration must be caught as a deployment/configuration failure. Resolve forwarded client-IP headers only when the immediate peer is in an explicitly configured trusted-proxy list; ignore forwarded headers from all other sources. Document and validate the trusted proxy chain at deployment.

**Development behavior:** keep both limits enabled, using the configured local cache for the single-process development server if no shared cache is configured. Do not trust forwarded headers by default; use `REMOTE_ADDR`. Local cache is not a production-equivalent limiter and must not be used for multi-worker production. Do not weaken or disable limits to make development convenient.

## Sensitive customer data permission and audit

Declare the approved Django custom permission `accounts.view_sensitive_customer_data` (prefer `User.Meta.permissions`, since the target is customer records represented by `accounts.User`). It authorizes a narrowly scoped sensitive-data read only; it does not grant general account management. Enforce active staff + this permission server-side.

No generic read-audit infrastructure exists. Add an append-only audit record and shared service in `accounts`; all applications must reuse this single infrastructure. Each record contains actor FK, customer FK, controlled operation context, reason, server timestamp, and the exact fields returned/accessed. Store field identifiers only, never sensitive values. Require a nonblank bounded reason at the eventual sensitive-data API boundary; derive actor, customer and context from the authenticated request/target, not client-supplied identity. Record the audit durably before returning sensitive fields and fail closed if the record cannot be written. Use a transaction boundary that does not return data without its audit row. Existing `OrderEvent`/`PaymentEvent` records must not be repurposed as read audits.

Validate context against a controlled allowlist. Initial identifiers are `customer_lookup`, `order_support`, and `address_review`. The calling endpoint selects the context; arbitrary client-provided strings are rejected. To add a context later, document its purpose and owning workflow, confirm the relevant permission/data scope, review the privacy impact, then update the approved design and allowlist with tests. The later admin API's restricted customer/order lookup endpoints must invoke the shared accounts audit service on every sensitive read using the appropriate approved context.

## Required verification tests

- Staff login: valid active staff and superuser create a session; customer, inactive staff, unusable password, unknown phone and wrong password are denied with non-enumerating responses; malformed inputs are rejected; response contains no secrets.
- Session/CSRF: login requires missing/invalid CSRF to fail and valid CSRF to succeed; session and CSRF token rotate on login; logout invalidates session; `/me/` requires authentication.
- OTP isolation: existing customer OTP flow remains unchanged; staff/superuser remain ineligible for OTP even when staff login exists; staff login never calls SMS/OTP services.
- `/me/`: customer flags false/permissions empty; staff gets sorted effective `app_label.codename` values from direct and group grants; superuser representation matches Django's effective permissions.
- Authorization: anonymous, customer, inactive staff, staff lacking permission, staff with direct/group permission, and superuser cases for each protected endpoint; confirm UI-independent server enforcement and no privilege escalation through request data.
- Throttling: independent phone and IP limits, normalization prevents phone-format bypass, correct 429/`Retry-After`, generic errors, and no interaction with OTP or global DRF quotas. Use isolated cache state and deterministic time where supported.
- Sensitive audit: missing/blank reason and missing permission denied; successful read records actor, customer, context, reason, server timestamp, exact accessed field names; values are absent from audit; audit persistence failure prevents data response; unrelated customer access and customer/staff isolation are denied.

Use the repository's existing isolated Django test utilities and `APIClient(enforce_csrf_checks=True)` patterns. Do not call SMS or payment providers in tests.

## Implementation order and dependencies

1. Configure and verify production shared persistent cache, atomic throttling operations, and the explicitly trusted proxy chain. Implement the already-approved thresholds and three initial audit contexts; no further policy approval is required for these.
2. Add custom permission and audit model/service, then generate a migration (do not hand-edit schema at runtime). Ensure audit service fails closed.
3. Add explicit staff gate + per-operation permission composition and focused permission tests. Map existing endpoints to already-defined Django permissions; defer endpoints with no justified permission mapping rather than inventing codenames.
4. Add isolated staff throttling and settings, then staff login serializer/view/route with CSRF and Django session login; test generic failures and OTP isolation.
5. Extend `/auth/me/` and frontend types/parser; update contract tests.
6. Run the focused backend auth/security suite and full required checks during implementation; deploy migration before code that writes audit rows. No Group membership or grants should be applied automatically. Group grants require an explicit reviewed matrix and operator action.

## Risks and unresolved decisions

- **Deployment prerequisite, not a policy decision:** configure and verify the production shared persistent cache, its atomic counter/expiry operations, and trusted proxy addresses/chain before enabling staff login in production. Forwarded IP headers remain untrusted by default.
- **Compatibility:** `/auth/me/` currently has tests asserting staff flags and permission assignments are absent; update those contract assertions. Existing customer auth consumers must tolerate additive fields. Existing OTP eligibility and throttles remain unchanged.
- **Permission mapping:** the repository has several explicit order/payment action permissions, but current staff views often use `IsAdminUser`. Map each existing operation only to an existing justified permission; any genuinely missing action permission requires a separately approved design rather than a guessed codename.

No architecture or policy decisions remain unresolved for this part. Production infrastructure configuration must still be supplied and verified before release. Group/user permission grants remain explicit, reviewed operator actions under the approved matrix; no automatic grants are introduced.
