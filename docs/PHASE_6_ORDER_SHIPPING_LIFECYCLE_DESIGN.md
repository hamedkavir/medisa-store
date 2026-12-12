# Phase 6 — Order, Payment, Shipping and Fulfilment Lifecycle: Technical Design

Status: **Design only.** Nothing in this document is implemented, and nothing in it authorizes code, migrations or database changes.

Sources: `PLAN.md` (sections A, B, H, J and the Phase 6 entry), the current code in `backend/orders`, `backend/payments`, `backend/inventory` and `backend/config/api_urls.py`.

Each rule is labelled one of:

- **Approved (PLAN.md §H):** the operative design rule is recorded in PLAN.md as approved. Design approval is not implementation authorization.
- **Current code:** behaviour that exists in the repository today.
- **Proposed:** a technical design choice made here. It is not a business rule, and it may change.
- **Decision needed:** a business or policy decision that the owner must make. See the last section.

---

## 1. Current state (verified from code)

| Area | What exists today |
|---|---|
| Order status | `placed`, `confirmed`, `preparing`, `cancelled` (`Order.Status`). |
| Allowed transitions | DB trigger `medisa_order_immutable_and_transition`: `placed→confirmed|cancelled`, `confirmed→preparing|cancelled`, `preparing→cancelled`. |
| Who moves status | `confirm_cod_order`, payment success (`payments/services.py`), `cancel_order`, `expire_order_if_due`. |
| `preparing` | Allowed by the trigger and the cancel rule, but **no code path sets it.** |
| Shipping and tax | Stored as `shipping_toman` and `tax_toman`, but a check constraint `ord_v1_no_discount_shipping_tax` forces both to `0`. |
| Fulfilment | No shipment, carrier, tracking number, delivery attempt, return or refund model exists. |
| Refund | `PaymentEvent.REFUND_REQUIRED` is recorded when a paid order is cancelled. No refund record is created and no refund is performed. |
| Payment states | `pending`, `initiating`, `initiation_unknown`, `initiated`, `pending_review`, `succeeded`, `failed`, `rejected`, `expired`, `cancelled`, `refund_required` (see `payments/models.py`). |
| Stock | Reservations per order item (`InventoryReservation`) with `active`, `secured`, `released`, `expired`. `secure_order_reservations` makes them non-expiring at confirmation. |
| Staff endpoints | Cancel, COD confirm, COD collection and void, card-transfer review, ambiguous-payment reconciliation. |
| Order admin API | Read-only list, detail, items and events (`orders/admin_api.py`). |

---

## 2. Order state machine

### 2.1 States

| State | Meaning | Current code |
|---|---|---|
| `placed` | Order created, awaiting payment or confirmation. Stock reserved. | Yes |
| `confirmed` | Payment verified (online, card-to-card approved) or COD confirmed. Reservation secured. | Yes |
| `preparing` | Packing has started. | Trigger only; no setter |
| `packed` | Packing finished and checked line by line (PLAN §H "packaging"). | Not implemented |
| `shipped` | Handed to a carrier. | Not implemented |
| `delivered` | Delivery confirmed. Enables the return window and reviews. | Not implemented |
| `delivery_failed` | Delivery attempt failed; retry or return pending. | Not implemented |
| `returning` | Returned to the warehouse after exhausted attempts or a return request. | Not implemented |
| `returned` | Physically received and inspected. | Not implemented |
| `cancelled` | Terminal. | Yes |
| `completed` | Terminal after the return window closes with no open return. | Not implemented |

### 2.2 Proposed transitions

| From | To | Actor | Guard |
|---|---|---|---|
| `placed` | `confirmed` | System (payment), operator (COD) | Verified payment or COD confirmation. |
| `placed` | `cancelled` | Customer, system (expiry), staff | Existing `cancel_order` and expiry rules. |
| `confirmed` | `preparing` | Warehouse operator | Stock available in the allocated warehouse. |
| `confirmed` | `cancelled` | Staff with `cancel_preparing_order` | Existing rule. |
| `preparing` | `packed` | Packer | Every line checked (PLAN §H). |
| `preparing` | `cancelled` | Staff with `cancel_preparing_order` | Existing rule. |
| `packed` | `shipped` | Warehouse operator | Shipment record created with a method and tracking reference. |
| `shipped` | `delivered` | Delivery operator | Delivery confirmation recorded. |
| `shipped` | `delivery_failed` | Delivery operator | Attempt recorded with reason. |
| `delivery_failed` | `shipped` | Delivery operator | Attempts remaining (see §8). |
| `delivery_failed` | `returning` | System or operator | Attempts exhausted. |
| `returning` | `returned` | Warehouse operator | Physical receipt and inspection recorded. |
| `delivered` | `returning` | Customer request approved by staff | Return window open (see §9). |
| `delivered` | `completed` | System | Return window closed, no open return. |

Every transition writes an `OrderEvent` (append-only). A transition that is not in the table is rejected by the database trigger, not only by application code.

### 2.3 Proposed implementation rules

- Keep the existing trigger as the source of truth. Extend its allowed-transition list in a new migration. Do not rewrite the existing migration.
- Add `packed`, `shipped`, `delivered`, `delivery_failed`, `returning`, `returned`, `completed` to the `Order.Status` choices and to the `ord_status_valid` constraint in the same migration.
- Write transitions only through one service function that locks the order row (`select_for_update`), as the current `cancel_order` does.

---

## 3. Payment state machine

Payment state is independent of order state (PLAN §H). A payment record is never overwritten; corrections are new records or events.

### 3.1 Existing states and transitions (current code)

- Online: `pending → initiating → initiated → succeeded | failed | expired`. Ambiguous outcome: `initiation_unknown`, resolved only by staff with `reconcile_ambiguous_payment`.
- Card-to-card: `pending → pending_review → succeeded | rejected`. A rejected submission can be replaced by a new receipt (PLAN §H).
- COD: payment stays `pending` until money is recorded through `CODCollection`. Partial collections are allowed and an incomplete amount does not mark the payment succeeded.
- Cancellation: a `succeeded` payment on a cancelled order emits `refund_required`.

### 3.2 Refund states (proposed; not implemented)

PLAN §H requires full and partial refunds, an operator-created request and a Store Manager approval, with immutable records. Proposed:

`refund_requested → refund_approved → refund_paid`, or `refund_requested → refund_rejected`.

A refund is a separate `Refund` record linked to the `Payment`, with amount, reason, requester, approver and timestamps. A refund never edits the original payment.

---

## 4. Shipment state machine (proposed)

A `Shipment` record belongs to one order. PLAN §H allows one warehouse per order in version one, so one order has at most one active shipment. Re-shipment after a failed delivery reuses the same record and appends attempts.

The shipment has its own status, separate from `Order.status`. The order status is the customer-facing and reporting state; the shipment status tracks the carrier leg. The two are kept in step by the single transition service (§13), not by copying states between tables.

Shipment states: `pending_pack → ready → handed_over → in_transit → delivered`, with `in_transit → attempt_failed → in_transit` (retry) or `attempt_failed → returning_to_warehouse → returned_to_warehouse`.

Mapping to order states (proposed):

| Shipment event | Order transition (§2.2) |
|---|---|
| `handed_over` | `packed → shipped` |
| `attempt_failed` | `shipped → delivery_failed` |
| retry after attempt failure | `delivery_failed → shipped` |
| attempts exhausted, `returning_to_warehouse` | `delivery_failed → returning` |
| `delivered` | `shipped → delivered` |
| `returned_to_warehouse` | `returning → returned` |

Each attempt is an append-only `DeliveryAttempt` with timestamp, outcome, reason and operator.

---

## 5. Roles and access levels

PLAN §H names these roles. Permission codenames are proposals; each must be added as a Django permission and tested with the existing `staff_permission` pattern.

| Role (PLAN §H) | Proposed capabilities |
|---|---|
| Store Manager | Final approval of cancellations, refunds, returns and exchanges; set COD limits, reservation windows and return windows; manager-level overrides. |
| Order operator | Confirm COD, view orders, move `confirmed → preparing → packed`, record delivery outcomes, create refund requests. Cannot approve refunds. |
| Packer | Record packing checks for lines. |
| Delivery agent | Record `handed_over`, `delivered` and `attempt_failed` for assigned shipments. |
| Finance | Read payments and refunds, record COD collections within granted permissions. |
| Technical administrator | Logs and security settings only. Not an order role. |

Separation of duties: the person who requests a refund cannot approve it, and a staff member cannot review a card-transfer receipt for an order they placed (already enforced for card transfers).

---

## 6. Shipping methods (proposed model; methods are a business decision)

`ShippingMethod`: code, Persian name, active flag, and rules.

The model supports several methods without code changes. The rules that decide which methods are offered are **Decision needed** (§12).

---

## 7. Shipping cost calculation (proposed)

Inputs: method, destination city and province (from the order snapshot), and the order subtotal after discounts.

Output: `shipping_toman` (a non-negative integer, canonical unit) stored on the order at checkout and then immutable, as the existing snapshot rule requires.

Rules that must be decided by the business before implementation:

- the price table or formula per method and region;
- free-shipping thresholds;
- whether shipping is charged on COD;
- the tax treatment of shipping.

Technical constraints that apply regardless of those decisions:

- The server computes the cost. The client never sends an amount.
- The cost is recorded in an `OrderEvent` or a snapshot field at order creation.
- `total_toman` must still equal `subtotal - discount + shipping + tax`. The existing check constraint `ord_total_matches_components` already enforces this; removing the `shipping = 0` restriction is a migration step, not a formula change.
- Currently `ord_v1_no_discount_shipping_tax` forces shipping and tax to zero. Relaxing it requires a migration with a reversible `RunSQL`, and a test that proves old rows (all zero) remain valid.

---

## 8. Failed delivery attempts (proposed mechanics)

- The number of attempts is a manager-configurable setting (PLAN §H). The default is **Decision needed**.
- Each attempt is recorded by an operator with an outcome and a reason.
- When attempts are exhausted, the order moves to `returning`, and stock is not released to sellable inventory until physical return and inspection (PLAN §H).
- Any prepaid amount follows the refund policy (§3.2). A COD order that is not delivered has no money to refund.

---

## 9. Cancellation, return and refund (proposed flow)

### 9.1 Cancellation

- Current code (`orders/services.py::cancel_order`): a customer may cancel only their own order and only while it is `placed`. For `confirmed` or `preparing`, the actor needs `orders.cancel_preparing_order`. A customer therefore cannot cancel a confirmed order directly today.
- Proposed: a customer may cancel while `placed`, as now. From `confirmed` onward the customer submits a cancellation request, and staff with `cancel_preparing_order` approve or reject it. No customer request object exists yet.
- An approved cancellation releases reserved stock (existing `release_order_reservations`) and creates a refund request if money was received.

### 9.2 Return

- The return window is a manager-configurable number of days from `delivered` (PLAN §H). **Decision needed** for the default.
- The request carries a reason and supporting images, using the existing private-media pattern (`payments/private_media.py`).
- Stock returns to sellable only after physical receipt and a condition check, recorded as a stock movement.

### 9.3 Exchange (PLAN §H: version one)

Managed separately from return and refund. An operator does the first review; the Store Manager makes the final decision. The replacement is reserved only at finalisation. A price difference is collected or refunded.

### 9.4 Refund

- Partial and full refunds are supported.
- An operator creates a request; the Store Manager approves (PLAN §H). The requester and approver must differ.
- Each refund records amount, reason, time, order, method, requester and approver.
- COD refunds follow the same workflow. Money collected through COD is refunded by the same approval path.

---

## 10. Admin and customer API surface (proposed)

All paths are under `/api/v1/`. Every write requires session authentication, CSRF and the exact Django permission, following the existing pattern.

### Customer

| Method | Path | Purpose |
|---|---|---|
| GET | `/orders/{id}/` | Already exists. Add `shipment` and `delivery_attempts` fields. |
| POST | `/orders/{id}/cancel/` | Already exists. |
| POST | `/orders/{id}/return-requests/` | Create a return request with reason and images. |
| POST | `/orders/{id}/exchange-requests/` | Create an exchange request. |
| GET | `/orders/{id}/invoice/` | Invoice (PLAN §C/§I), out of scope for this phase. |

### Staff

| Method | Path | Purpose |
|---|---|---|
| POST | `/admin/orders/{id}/transition/` | Single guarded transition endpoint with `to_status` and `reason`. Rejects any transition not in §2.2. |
| POST | `/admin/orders/{id}/pack/` | Record packing checks. |
| POST | `/admin/orders/{id}/shipments/` | Create shipment with method and tracking reference. |
| POST | `/admin/shipments/{id}/attempts/` | Record a delivery attempt. |
| POST | `/admin/refunds/` | Create refund request. |
| POST | `/admin/refunds/{id}/approve/` | Manager approval (requester ≠ approver). |
| POST | `/admin/refunds/{id}/reject/` | Manager rejection with reason. |
| POST | `/admin/return-requests/{id}/decide/` | Approve or reject a return. |
| GET | `/admin/shipping-methods/` | List methods. |
| PATCH | `/admin/shipping-methods/{id}/` | Change method settings (manager only). |

A single generic transition endpoint is preferred over one endpoint per state, because it keeps the transition table in one place. Each transition still has its own permission check.

---

## 11. Database model proposal

| Model | Key fields | Notes |
|---|---|---|
| `ShippingMethod` | `code` (unique), `name_fa`, `is_active`, `rule_json` | Rules are decided in §7 before the schema is fixed. |
| `Shipment` | `id`, `order` (FK, one active per order), `method` (FK), `status`, `tracking_reference`, `handed_over_at`, `delivered_at` | Append-only history through events. |
| `DeliveryAttempt` | `id`, `shipment` (FK), `attempt_number` (unique per shipment), `outcome`, `reason`, `actor`, `created_at` | Immutable after insert, as the order-event ledger is. |
| `ReturnRequest` | `id`, `order` (FK), `reason`, `status`, `requested_by`, `decided_by`, `decided_at` | Images in private media. |
| `ReturnRequestImage` | `id`, `return_request` (FK), `image` | Private, image-only. |
| `Refund` | `id`, `payment` (FK), `order` (FK), `amount_toman` (> 0), `status`, `reason`, `requested_by`, `approved_by` (≠ `requested_by`), timestamps | Original payment remains unchanged. |
| `OrderPackingCheck` | `id`, `order_item` (FK), `checked_by`, `checked_at`, `passed` | One row per line. |

Each new table needs its own immutability trigger, which is new SQL and not something the Django models create. Follow the existing pattern in `orders/migrations/0004_order_sequence_and_integrity_triggers.py` and `payments/migrations/0003_payment_integrity_triggers.py`: a `RunSQL` with forward and reverse SQL. Each table also needs its permission set and migration tests. Every migration is reversible and reviewed before it touches `medisa_db`.

Existing reference points that the new models must match: `Payment` (`payments/models.py`) uses UUID primary keys and `idempotency_key` uniqueness; `CODCollection` already implements append-only voiding with `voided_at`/`voided_by`/`void_reason` and a shape constraint. `Refund` should reuse that void-with-reason pattern rather than editing rows.

---

## 12. Decisions that need the owner

These are business decisions. Implementation must not start on any of them until they are answered.

1. **Shipping methods:** which methods exist (for example post, courier, pickup) and which are offered in which cities.
2. **Shipping prices:** the price per method and region, or a formula; the free-shipping threshold.
3. **Shipping on COD:** whether shipping is charged on cash-on-delivery orders.
4. **Shipping tax:** whether shipping is taxed and at what rate. Tax rules are not yet approved anywhere in PLAN.md.
5. **Delivery attempts:** the number of attempts allowed before return (default).
6. **Return window:** the default number of days from delivery.
7. **Who packs and who ships:** whether the packer and the delivery agent are separate roles or the same person. The Store Manager's delegation rules also need confirming.
8. **Exchange finalisation:** what happens when the replacement is out of stock at finalisation.
9. **Refund timing:** the deadline for paying a refund after approval.
10. **Customer cancellation after preparation:** the expected response time for a staff decision.
11. **Partial shipment:** PLAN §H says one warehouse per order in version one. Confirm that a backorder for the missing line is not allowed (the order is never split).
12. **Gateway provider:** the online payment gateway is not selected (PLAN Phase 5.2B). Refund-through-gateway depends on it.

---

## 13. Implementation sequence (proposed, after the decisions above)

1. Resolve §12 items 1–5 and 11 (shipping and attempts).
2. Migration: extend order states and transition trigger; add `packed`, `shipped`, `delivered` and related states. Reversible. Tests for every allowed and forbidden transition.
3. Models and append-only ledgers for `Shipment`, `DeliveryAttempt`, `OrderPackingCheck`.
4. Staff transition and packing APIs with permission tests in the existing `test_staff_endpoint_permissions.py` matrix.
5. Shipping methods and cost calculation, behind the relaxed constraint.
6. Return, exchange and refund requests, with separation-of-duties tests.
7. Frontend: admin fulfilment screens and customer shipment status.

Each step has its own PR, its own isolated test run against `test_medisa_db`, and an updated `PLAN.md` entry. No step deploys a migration to `medisa_db` without explicit approval.

---

## 14. Safety notes for implementation

- Keep `medisa_db` untouched. All tests run through `manage_isolated_tests.py` against `test_medisa_db`.
- Do not change the existing migrations. Add new ones.
- The order snapshot rule (PLAN §H, `medisa_order_immutable_and_transition`) must keep address and price fields immutable.
- Keep the idempotency pattern used by `create_checkout_order` and `record_cod_collection` for every new write endpoint.
