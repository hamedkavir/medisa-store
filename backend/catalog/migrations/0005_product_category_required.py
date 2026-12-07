from django.db import migrations


FORWARD_SQL = r"""
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM catalog_product p
        WHERE NOT EXISTS (
            SELECT 1
            FROM catalog_productcategory pc
            WHERE pc.product_id = p.id
        )
    ) THEN
        RAISE EXCEPTION
            'Cannot enable the product-category constraint: existing products without categories were found.'
            USING ERRCODE = 'check_violation',
                  CONSTRAINT = 'cat_product_category_required';
    END IF;
END;
$$;

-- Serialize changes to a product's category links before the FK checks and
-- deferred validation run. This prevents concurrent transactions from
-- deleting different final links and then deadlocking while upgrading locks.
CREATE OR REPLACE FUNCTION catalog_lock_product_category_parent()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    target_product uuid;
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM id
        FROM catalog_product
        WHERE id = NEW.product_id
        FOR UPDATE;
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM id
        FROM catalog_product
        WHERE id = OLD.product_id
        FOR UPDATE;
        RETURN OLD;
    END IF;

    -- Lock both owners in a stable order when a link is moved.
    FOR target_product IN
        SELECT DISTINCT affected.product_id
        FROM (
            SELECT OLD.product_id AS product_id
            UNION ALL
            SELECT NEW.product_id AS product_id
        ) AS affected
        WHERE affected.product_id IS NOT NULL
        ORDER BY affected.product_id
    LOOP
        PERFORM id
        FROM catalog_product
        WHERE id = target_product
        FOR UPDATE;
    END LOOP;

    RETURN NEW;
END;
$$;

CREATE TRIGGER cat_productcategory_parent_lock
BEFORE INSERT OR UPDATE OR DELETE ON catalog_productcategory
FOR EACH ROW
EXECUTE FUNCTION catalog_lock_product_category_parent();

CREATE OR REPLACE FUNCTION catalog_assert_product_has_category(
    target_product uuid
)
RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
    PERFORM id
    FROM catalog_product
    WHERE id = target_product
    FOR UPDATE;

    -- Product deletion cascades to ProductCategory. A deleted product
    -- no longer needs to satisfy the category requirement.
    IF NOT FOUND THEN
        RETURN;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM catalog_productcategory
        WHERE product_id = target_product
    ) THEN
        RAISE EXCEPTION
            'A product must belong to at least one category.'
            USING ERRCODE = 'check_violation',
                  CONSTRAINT = 'cat_product_category_required';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION catalog_check_product_category()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    target_product uuid;
BEGIN
    IF TG_TABLE_NAME = 'catalog_product' THEN
        PERFORM catalog_assert_product_has_category(NEW.id);
        RETURN NULL;
    END IF;

    IF TG_OP = 'INSERT' THEN
        PERFORM catalog_assert_product_has_category(NEW.product_id);
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM catalog_assert_product_has_category(OLD.product_id);
    ELSE
        -- Check both products in a stable order when a link is moved.
        FOR target_product IN
            SELECT DISTINCT affected.product_id
            FROM (
                SELECT OLD.product_id AS product_id
                UNION ALL
                SELECT NEW.product_id AS product_id
            ) AS affected
            WHERE affected.product_id IS NOT NULL
            ORDER BY affected.product_id
        LOOP
            PERFORM catalog_assert_product_has_category(target_product);
        END LOOP;
    END IF;

    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER cat_product_category_required
AFTER INSERT ON catalog_product
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION catalog_check_product_category();

CREATE CONSTRAINT TRIGGER cat_productcategory_required
AFTER INSERT OR UPDATE OR DELETE ON catalog_productcategory
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION catalog_check_product_category();
"""


REVERSE_SQL = r"""
DROP TRIGGER IF EXISTS cat_productcategory_required
ON catalog_productcategory;

DROP TRIGGER IF EXISTS cat_product_category_required
ON catalog_product;

DROP TRIGGER IF EXISTS cat_productcategory_parent_lock
ON catalog_productcategory;

DROP FUNCTION IF EXISTS catalog_check_product_category();

DROP FUNCTION IF EXISTS catalog_assert_product_has_category(uuid);

DROP FUNCTION IF EXISTS catalog_lock_product_category_parent();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0004_catalog_multi_category_and_variant_media"),
    ]

    operations = [
        migrations.RunSQL(FORWARD_SQL, REVERSE_SQL),
    ]
