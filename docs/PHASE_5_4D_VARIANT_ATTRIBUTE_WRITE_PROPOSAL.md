# Phase 5.4D — Variant Attribute Write API: Design Proposal

Status: **proposal only. Nothing is implemented.** Each decision marked **[APPROVE]** needs an explicit answer before code is written.

## 1. Current state (verified by reading the code)

- `VariantAttributeValue` (`backend/catalog/models.py`) links a `ProductVariant` to an `Attribute` with exactly one typed value (`text_value`, `integer_value`, `decimal_value`, `boolean_value`, or `option`). The DB check `cat_variant_attr_one_typed` enforces exactly one.
- `_validate_typed_value` enforces: the attribute scope must be `variant`; the parent product must belong to a category that carries the attribute (`CategoryAttribute`); the value type must match `Attribute.data_type`; an option must belong to the attribute.
- DB triggers from migration `0002` and `0004` repeat these rules (`catalog_validate_attribute_value`), so writes are protected even outside the ORM.
- Reads: the public product API exposes variant attribute values; `orders/services.py` reads them for order snapshots.
- Writes: **no HTTP endpoint or serializer writes `VariantAttributeValue` or `ProductAttributeValue`.** The only writers are model code and tests.
- Existing admin conventions to follow: staff-only views using `staff_permission("catalog.<codename>")`, Django model permission codenames (`add_variantattributevalue`, `change_…`, `delete_…`), soft-deactivation rather than physical deletion for variants, and validation via model `full_clean()` mapped to DRF `ValidationError`.
- Attribute `data_type` and `scope` cannot change once values exist (`AttributeWriteSerializer` in `admin_taxonomy_api.py`).

## 2. Proposed contract (for approval)

Nested under the existing variant route, following the variant-media pattern:

- `GET  /api/v1/admin/catalog/variants/{variant_id}/attribute-values/` — list values for a variant. Permission: `catalog.view_variantattributevalue`.
- `POST /api/v1/admin/catalog/variants/{variant_id}/attribute-values/` — create one value. Permission: `catalog.add_variantattributevalue`. Body: `{ "attribute": <uuid>, "option": <uuid> }` for `option` attributes, or `{ "attribute": <uuid>, "text_value" | "integer_value" | "decimal_value" | "boolean_value": <value> }` for typed attributes.
- `PATCH /api/v1/admin/catalog/variants/{variant_id}/attribute-values/{value_id}/` — change the value. Permission: `catalog.change_variantattributevalue`. The attribute itself is immutable.
- `DELETE /api/v1/admin/catalog/variants/{variant_id}/attribute-values/{value_id}/` — remove a value. Permission: `catalog.delete_variantattributevalue`.

Validation reuses `_validate_typed_value` and the DB triggers; the API adds no new business rules.

## 3. Decisions requiring approval

1. **[APPROVE] Route shape.** Nested under `/admin/catalog/variants/{id}/attribute-values/` (proposed) versus a flat `/admin/catalog/variant-attribute-values/` collection.
2. **[APPROVE] Delete semantics.** Hard delete of a `VariantAttributeValue` row (proposed, since the model has no soft-delete field) versus adding an `is_active` field, which needs a migration.
3. **[APPROVE] Unique value per attribute.** The model enforces one value per (variant, attribute). Proposed: POST returns 400 when one already exists, and clients use PATCH. Alternative: upsert semantics on POST.
4. **[APPROVE] Option values referenced by order items.** Order snapshots store names, not option ids, so deleting an option referenced by a variant is blocked by `on_delete=PROTECT`. Confirm that deactivating options (existing behavior) is the only removal path for options.
5. **[APPROVE] Whether category gating blocks writes.** The model requires the parent product's categories to carry the attribute. Proposed: enforce it (existing rule), returning a 400 with the existing Persian message.
6. **[APPROVE] Scope of "color and size".** Proposed: no seed or new attribute definitions are created by this work; staff create `Attribute` and `AttributeOption` records through the existing taxonomy API first.
7. **[APPROVE] Audit.** Existing catalog admin writes are not audited beyond Django's model history. Confirm whether variant-attribute changes need a durable audit row like sensitive customer reads have.
8. **[APPROVE] Frontend.** Add a variant attribute panel to the existing variant modal in `AdminProductsPage.tsx`, reusing its table and form patterns.

## 4. Verification plan (after approval)

- Backend: tests for permission matrix (401/403), scope and category gating, type/option validation, uniqueness, PATCH immutability of `attribute`, and DELETE. Run via `manage_isolated_tests.py test`.
- Frontend: `npm run build` and lint in CI; manual check against a running backend.

No migration is expected unless decision 2 changes the model.
