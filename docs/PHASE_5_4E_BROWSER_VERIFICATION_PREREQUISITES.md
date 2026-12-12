# Phase 5.4E — Real-Browser Verification: Prerequisites

Status: **Checklist only.** It describes what a browser test of the admin panel needs. It contains no credentials, keys or personal data, and nothing here has been run.

Scope: the admin screens merged in Phase 5.4D (PR #10) and the staff boundary they depend on. This checklist does not cover the storefront checkout or payment journey, which has its own outstanding verification in PLAN.md.

---

## 1. Safe backend setup

The browser test must run against a backend that uses a **separate, disposable database**. It must never use `medisa_db`.

Required:

1. A PostgreSQL 18 database created for this test only (for example `medisa_e2e`). Do not reuse `medisa_db` or `test_medisa_db`.
2. A dedicated PostgreSQL role with privileges only on that database. Do not grant superuser or cluster-wide rights.
3. A local `backend/.env` that points at that database. The real `backend/.env` for `medisa_db` must not be edited or copied for this purpose. Prefer environment variables set only for the test process.
4. Migrations applied to that disposable database only: `python manage.py migrate`. Review the output first. Do not run any data import, including the geographic import.
5. `DJANGO_DEBUG` off for a production-like run. The OTP and IP HMAC keys must be set to values generated for this environment, never copied from another environment.
6. `MEDISA_SMS_PROVIDER=console` so no real SMS is sent.
7. The backend bound to `127.0.0.1` only.

Stop conditions (do not proceed if any applies):

- The database name is `medisa_db` or any name that holds real customer data.
- Any command would drop, truncate or reset a database.
- Any secret would have to be written into a file under version control.

## 2. Frontend

- Build the frontend from the same commit under test (`npm ci`, then `npm run build`), or run `npm run dev`, which proxies `/api` to the backend.
- Use the Vite development proxy so requests stay same-origin. Session cookies and CSRF depend on it.

## 3. Staff account

Create one dedicated staff account in the disposable database only. Do not create it in the primary database.

- Active, with `is_staff` set.
- Not a superuser. Superusers pass every permission check and would hide missing grants.
- Phone number: a test value that is not a real person's number.
- Password: generated for the test, stored only in the operator's password manager, never in the repository, a commit, a chat or a log.

Create one **second** staff account with fewer permissions, to test denial states. Do not create a superuser for either account.

## 4. Permissions to grant

Grant each permission directly or through a group. Use the exact codenames from the backend models and migrations, not a broad role.

Read access (for each admin list and detail page):

- `catalog.view_category`, `catalog.view_brand`, `catalog.view_product`, `catalog.view_productvariant`, `catalog.view_productmedia`, `catalog.view_variantmedia`, `catalog.view_attribute`, `catalog.view_attributeoption`, `catalog.view_collection`, `catalog.view_productcollection`
- `inventory.view_warehouse`, `inventory.view_inventorybalance`, `inventory.view_stockmovement`, `inventory.view_warehousetransfer`
- `orders.view_order`, `orders.view_orderitem`, `orders.view_orderevent`
- `payments.view_payment`, `payments.view_paymentevent`
- `payments.view_cardtransfersubmission`
- `accounts.view_user`
- `addresses.view_customeraddress`

Write and action permissions (grant only to the full-access account):

- Catalog: `catalog.add_*` and `catalog.change_*` for category, brand, product, productvariant, productmedia, variantmedia, attribute, attributeoption, collection, productcollection; `catalog.delete_productcollection`.
- Inventory: `inventory.add_warehouse`, `inventory.change_warehouse`, `inventory.record_stock_movement`, `inventory.change_stock_condition`, `inventory.add_warehousetransfer`, `inventory.change_warehousetransfer`, `inventory.dispatch_warehousetransfer`, `inventory.receive_warehousetransfer`, `inventory.close_warehousetransfer_shortage`.
- Orders: `orders.cancel_preparing_order`, `orders.confirm_cod_order`.
- Payments: `payments.reconcile_ambiguous_payment`, `payments.review_cardtransfersubmission`, `payments.record_cod_collection`, `payments.void_codcollection`.
- Sensitive data: `accounts.view_sensitive_customer_data`.

The second, restricted account should hold only the read permissions. It must not hold any write, action or sensitive-data permission. Use it for the denial checks.

Note: the frontend hides controls based on `permissions` returned by `/api/v1/auth/me/`. A control that is hidden for the restricted account is expected. A control that is visible but returns 403 is a finding.

## 5. Test data

Create only what the checks need, in the disposable database:

- At least one active warehouse, and a second one for transfer checks.
- A few categories, one brand, and products with variants and stock.
- At least one customer account with a saved address and one order in each of `placed`, `confirmed` and `cancelled`.
- At least one card-transfer submission awaiting review, with a receipt image.
- At least one COD order in `confirmed` for the collection checks.

The seed command `catalog/management/commands/seed_demo_products.py` is dry-run by default and must be run with `--apply` only against the disposable database. Confirm the database name first.

## 6. Checks to run

For each admin page, in the browser:

1. Signed out: visiting `/admin` redirects to `/admin/login`.
2. Customer account: `/admin` is denied.
3. Restricted staff: pages load for read permissions; write controls are absent; a direct request for a write action is refused by the server (403).
4. Full staff: each list and detail page loads, shows an empty state when there is no data, and shows an error state when the API fails.
5. Sensitive data: the phone reveal and address reveal require a reason; the audit record is created; no sensitive value appears without the reason.
6. Card-transfer receipt: the receipt loads for a permitted account and is refused for others. The response must be `Cache-Control: private, no-store`.
7. Order cancellation, COD confirmation, COD collection, card-transfer review and ambiguous-payment reconciliation: each succeeds once, and a repeated submission with the same idempotency key does not create a duplicate.

Record each result as pass, fail or not run, with the commit hash and date. Do not record credentials, phone numbers, receipt contents or customer data in the notes.

## 7. Output

- A short results note committed to `docs/` or added to `CHANGELOG.md`, with the commit tested and the outcome of each check.
- Screenshots only if they contain no customer data. Prefer screenshots of empty and denied states.
- Update `PLAN.md` Phase 5.4E only from the recorded results.

## 8. Decisions the owner must make before running

1. Whether a shared staging database is acceptable, or whether every run must use a freshly created disposable database.
2. Who holds the full-access and restricted staff passwords.
3. Where the browser run takes place: a local machine, or a CI job with a PostgreSQL service container (as `backend-ci.yml` uses).
