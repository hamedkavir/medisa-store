from django.db import migrations


FORWARD_SQL = r"""
CREATE OR REPLACE FUNCTION catalog_check_product_variant()
RETURNS trigger AS $$
DECLARE
    target_product uuid;
BEGIN
    IF TG_TABLE_NAME = 'catalog_product' THEN
        target_product := NEW.id;
        PERFORM id FROM catalog_product WHERE id = target_product FOR UPDATE;
        IF NOT EXISTS (
            SELECT 1 FROM catalog_productvariant
            WHERE product_id = target_product AND is_active
        ) THEN
            RAISE EXCEPTION 'A product must have at least one active variant.'
                USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_product_active_variant_required';
        END IF;
        RETURN NULL;
    END IF;

    FOR target_product IN
        SELECT DISTINCT product_id FROM (
            SELECT CASE WHEN TG_OP <> 'INSERT' THEN OLD.product_id END AS product_id
            UNION ALL
            SELECT CASE WHEN TG_OP <> 'DELETE' THEN NEW.product_id END AS product_id
        ) affected WHERE product_id IS NOT NULL ORDER BY product_id
    LOOP
        PERFORM id FROM catalog_product WHERE id = target_product FOR UPDATE;
        IF FOUND AND NOT EXISTS (
            SELECT 1 FROM catalog_productvariant
            WHERE product_id = target_product AND is_active
        ) THEN
            RAISE EXCEPTION 'A product must have at least one active variant.'
                USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_product_active_variant_required';
        END IF;
    END LOOP;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER cat_product_active_variant_required
AFTER INSERT ON catalog_product
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION catalog_check_product_variant();

CREATE CONSTRAINT TRIGGER cat_variant_keeps_product_sellable
AFTER UPDATE OR DELETE ON catalog_productvariant
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION catalog_check_product_variant();

CREATE OR REPLACE FUNCTION catalog_protect_variant_identity()
RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Variants must be deactivated instead of physically deleted.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_variant_no_physical_delete';
    END IF;
    IF NEW.sku IS DISTINCT FROM OLD.sku THEN
        RAISE EXCEPTION 'Variant SKU is permanent and cannot be changed.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_variant_sku_immutable';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER cat_variant_identity_guard
BEFORE UPDATE OR DELETE ON catalog_productvariant
FOR EACH ROW EXECUTE FUNCTION catalog_protect_variant_identity();

CREATE OR REPLACE FUNCTION catalog_prevent_category_cycle()
RETURNS trigger AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(73190412061);
    IF NEW.parent_id = NEW.id THEN
        RAISE EXCEPTION 'A category cannot be its own parent.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_category_no_cycles';
    END IF;
    IF NEW.parent_id IS NOT NULL AND EXISTS (
        WITH RECURSIVE ancestors(id, parent_id) AS (
            SELECT id, parent_id FROM catalog_category WHERE id = NEW.parent_id
            UNION ALL
            SELECT c.id, c.parent_id FROM catalog_category c
            JOIN ancestors a ON c.id = a.parent_id
        )
        SELECT 1 FROM ancestors WHERE id = NEW.id
    ) THEN
        RAISE EXCEPTION 'Category hierarchy cannot contain a cycle.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_category_no_cycles';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER cat_category_no_cycles
BEFORE INSERT OR UPDATE OF parent_id ON catalog_category
FOR EACH ROW EXECUTE FUNCTION catalog_prevent_category_cycle();

CREATE OR REPLACE FUNCTION catalog_validate_attribute_value()
RETURNS trigger AS $$
DECLARE
    attr_type varchar(10);
    attr_scope varchar(8);
    expected_scope varchar(8);
    target_product uuid;
    populated integer;
BEGIN
    IF TG_TABLE_NAME = 'catalog_productattributevalue' THEN
        expected_scope := 'product';
        target_product := NEW.product_id;
    ELSE
        expected_scope := 'variant';
        SELECT product_id INTO target_product FROM catalog_productvariant WHERE id = NEW.variant_id;
    END IF;

    SELECT data_type, scope INTO attr_type, attr_scope
    FROM catalog_attribute WHERE id = NEW.attribute_id;
    IF attr_scope IS DISTINCT FROM expected_scope THEN
        RAISE EXCEPTION 'Attribute scope does not match value scope.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_attribute_value_scope';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM catalog_categoryattribute ca
        JOIN catalog_product p ON p.category_id = ca.category_id
        WHERE p.id = target_product AND ca.attribute_id = NEW.attribute_id
    ) THEN
        RAISE EXCEPTION 'Attribute is not assigned to the product category.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_attribute_value_category';
    END IF;

    populated := (NEW.text_value IS NOT NULL)::integer
        + (NEW.integer_value IS NOT NULL)::integer
        + (NEW.decimal_value IS NOT NULL)::integer
        + (NEW.boolean_value IS NOT NULL)::integer
        + (NEW.option_id IS NOT NULL)::integer;
    IF populated <> 1
        OR (attr_type = 'text' AND NEW.text_value IS NULL)
        OR (attr_type = 'integer' AND NEW.integer_value IS NULL)
        OR (attr_type = 'decimal' AND NEW.decimal_value IS NULL)
        OR (attr_type = 'boolean' AND NEW.boolean_value IS NULL)
        OR (attr_type = 'option' AND NEW.option_id IS NULL)
        OR attr_type NOT IN ('text', 'integer', 'decimal', 'boolean', 'option') THEN
        RAISE EXCEPTION 'Exactly one value matching the attribute data type is required.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_attribute_value_type';
    END IF;
    IF NEW.option_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM catalog_attributeoption WHERE id = NEW.option_id AND attribute_id = NEW.attribute_id
    ) THEN
        RAISE EXCEPTION 'Option does not belong to selected attribute.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_attribute_option_match';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER cat_product_attribute_value_valid
BEFORE INSERT OR UPDATE ON catalog_productattributevalue
FOR EACH ROW EXECUTE FUNCTION catalog_validate_attribute_value();
CREATE TRIGGER cat_variant_attribute_value_valid
BEFORE INSERT OR UPDATE ON catalog_variantattributevalue
FOR EACH ROW EXECUTE FUNCTION catalog_validate_attribute_value();

CREATE OR REPLACE FUNCTION catalog_validate_attribute_option()
RETURNS trigger AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM catalog_attribute WHERE id = NEW.attribute_id AND data_type = 'option'
    ) THEN
        RAISE EXCEPTION 'Options may only belong to option attributes.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_attribute_option_type';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER cat_attribute_option_valid
BEFORE INSERT OR UPDATE ON catalog_attributeoption
FOR EACH ROW EXECUTE FUNCTION catalog_validate_attribute_option();

CREATE OR REPLACE FUNCTION catalog_validate_media_variant()
RETURNS trigger AS $$
BEGIN
    IF NEW.variant_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM catalog_productvariant
        WHERE id = NEW.variant_id AND product_id = NEW.product_id
    ) THEN
        RAISE EXCEPTION 'Media variant must belong to the same product.'
            USING ERRCODE = 'check_violation', CONSTRAINT = 'cat_media_variant_product_match';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER cat_product_media_variant_valid
BEFORE INSERT OR UPDATE ON catalog_productmedia
FOR EACH ROW EXECUTE FUNCTION catalog_validate_media_variant();
"""

REVERSE_SQL = r"""
DROP TRIGGER IF EXISTS cat_category_no_cycles ON catalog_category;
DROP FUNCTION IF EXISTS catalog_prevent_category_cycle();
DROP TRIGGER IF EXISTS cat_product_attribute_value_valid ON catalog_productattributevalue;
DROP TRIGGER IF EXISTS cat_variant_attribute_value_valid ON catalog_variantattributevalue;
DROP FUNCTION IF EXISTS catalog_validate_attribute_value();
DROP TRIGGER IF EXISTS cat_attribute_option_valid ON catalog_attributeoption;
DROP FUNCTION IF EXISTS catalog_validate_attribute_option();
DROP TRIGGER IF EXISTS cat_product_media_variant_valid ON catalog_productmedia;
DROP FUNCTION IF EXISTS catalog_validate_media_variant();
DROP TRIGGER IF EXISTS cat_variant_keeps_product_sellable ON catalog_productvariant;
DROP TRIGGER IF EXISTS cat_product_active_variant_required ON catalog_product;
DROP FUNCTION IF EXISTS catalog_check_product_variant();
DROP TRIGGER IF EXISTS cat_variant_identity_guard ON catalog_productvariant;
DROP FUNCTION IF EXISTS catalog_protect_variant_identity();
"""


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
