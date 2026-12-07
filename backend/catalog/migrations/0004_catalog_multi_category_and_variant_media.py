"""
Catalog multi-category and media migration.

Forward:
- Product.category is replaced by Product.categories through ProductCategory.
- CollectionItem is renamed to ProductCollection.
- ProductMedia rows with variant_id IS NOT NULL are moved to VariantMedia
  before the ProductMedia.variant column is removed.
- ProductMedia rows with variant_id IS NULL remain untouched.

VariantMedia is created with a temporary related_name ("variant_media") so the
historical model state does not expose two ProductVariant.media relations while
ProductMedia.variant still exists. The final AlterField restores the approved
related_name ("media").

Reverse limitations:
- A product with multiple categories is collapsed to its first category using
  deterministic ordering (category position, category name, category id). This
  is lossy because the previous schema supported exactly one category.

The ProductPrimaryMedia registry and PostgreSQL triggers enforce at most
one primary image per product across both ProductMedia and VariantMedia.
A separate per-variant uniqueness constraint is therefore unnecessary.

In reverse, after moving VariantMedia rows back to ProductMedia, the migration
runs SET CONSTRAINTS ALL IMMEDIATE before Django's deferred index creation.
This clears the deferred FK trigger events queued by the inserts; PostgreSQL
otherwise rejects CREATE INDEX with "pending trigger events". The forward path
runs a harmless SELECT instead.

Reverse primary-media limitation:
The reverse migration assumes that the ProductPrimaryMedia registry and
its PostgreSQL triggers have remained active and that their integrity
rules have not been bypassed. Under normal supported operations, the
global one-primary-image-per-product rule guarantees that moving
VariantMedia records back to ProductMedia will satisfy the existing
product-level partial unique constraint.

If database triggers were disabled or bypassed and multiple VariantMedia
records belonging to different variants of the same product were marked
as primary, the reverse migration could fail because of that constraint.
"""

import uuid

import catalog.validators
import django.db.models.deletion
from django.db import migrations, models


DROP_MEDIA_VARIANT_TRIGGER_SQL = r"""
DROP TRIGGER IF EXISTS cat_product_media_variant_valid ON catalog_productmedia;
DROP FUNCTION IF EXISTS catalog_validate_media_variant();
"""

RESTORE_MEDIA_VARIANT_TRIGGER_SQL = r"""
DROP TRIGGER IF EXISTS cat_product_media_variant_valid ON catalog_productmedia;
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

MULTI_CATEGORY_ATTRIBUTE_TRIGGER_SQL = r"""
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
        JOIN catalog_productcategory pc ON pc.category_id = ca.category_id
        WHERE pc.product_id = target_product AND ca.attribute_id = NEW.attribute_id
    ) THEN
        RAISE EXCEPTION 'Attribute is not assigned to any product category.'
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
"""

SINGLE_CATEGORY_ATTRIBUTE_TRIGGER_SQL = r"""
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
"""

CREATE_PRIMARY_MEDIA_TRIGGER_SQL = r"""
CREATE OR REPLACE FUNCTION catalog_sync_productmedia_primary()
RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.is_primary THEN
            INSERT INTO catalog_productprimarymedia (id, product_id, product_media_id, variant_media_id)
            VALUES (gen_random_uuid(), NEW.product_id, NEW.id, NULL);
        END IF;
        RETURN NEW;
    END IF;

    IF OLD.is_primary AND NOT NEW.is_primary THEN
        DELETE FROM catalog_productprimarymedia WHERE product_media_id = OLD.id;
    ELSIF NOT OLD.is_primary AND NEW.is_primary THEN
        INSERT INTO catalog_productprimarymedia (id, product_id, product_media_id, variant_media_id)
        VALUES (gen_random_uuid(), NEW.product_id, NEW.id, NULL);
    ELSIF OLD.is_primary AND NEW.is_primary
          AND (OLD.id IS DISTINCT FROM NEW.id OR OLD.product_id IS DISTINCT FROM NEW.product_id) THEN
        DELETE FROM catalog_productprimarymedia WHERE product_media_id = OLD.id;
        INSERT INTO catalog_productprimarymedia (id, product_id, product_media_id, variant_media_id)
        VALUES (gen_random_uuid(), NEW.product_id, NEW.id, NULL);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER cat_productmedia_primary_sync
AFTER INSERT OR UPDATE ON catalog_productmedia
FOR EACH ROW EXECUTE FUNCTION catalog_sync_productmedia_primary();

CREATE OR REPLACE FUNCTION catalog_sync_variantmedia_primary()
RETURNS trigger AS $$
DECLARE
    old_product uuid;
    new_product uuid;
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.is_primary THEN
            SELECT product_id INTO new_product FROM catalog_productvariant WHERE id = NEW.variant_id;
            INSERT INTO catalog_productprimarymedia (id, product_id, product_media_id, variant_media_id)
            VALUES (gen_random_uuid(), new_product, NULL, NEW.id);
        END IF;
        RETURN NEW;
    END IF;

    IF OLD.is_primary THEN
        SELECT product_id INTO old_product FROM catalog_productvariant WHERE id = OLD.variant_id;
    END IF;
    IF NEW.is_primary THEN
        SELECT product_id INTO new_product FROM catalog_productvariant WHERE id = NEW.variant_id;
    END IF;

    IF OLD.is_primary AND NOT NEW.is_primary THEN
        DELETE FROM catalog_productprimarymedia WHERE variant_media_id = OLD.id;
    ELSIF NOT OLD.is_primary AND NEW.is_primary THEN
        INSERT INTO catalog_productprimarymedia (id, product_id, product_media_id, variant_media_id)
        VALUES (gen_random_uuid(), new_product, NULL, NEW.id);
    ELSIF OLD.is_primary AND NEW.is_primary
          AND (OLD.id IS DISTINCT FROM NEW.id OR OLD.variant_id IS DISTINCT FROM NEW.variant_id) THEN
        DELETE FROM catalog_productprimarymedia WHERE variant_media_id = OLD.id;
        INSERT INTO catalog_productprimarymedia (id, product_id, product_media_id, variant_media_id)
        VALUES (gen_random_uuid(), new_product, NULL, NEW.id);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER cat_variantmedia_primary_sync
AFTER INSERT OR UPDATE ON catalog_variantmedia
FOR EACH ROW EXECUTE FUNCTION catalog_sync_variantmedia_primary();

CREATE OR REPLACE FUNCTION catalog_sync_variant_primary_owner()
RETURNS trigger AS $$
BEGIN
    IF NEW.product_id IS DISTINCT FROM OLD.product_id THEN
        UPDATE catalog_productprimarymedia
        SET product_id = NEW.product_id
        WHERE variant_media_id IN (
            SELECT id FROM catalog_variantmedia
            WHERE variant_id = NEW.id AND is_primary
        );
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER cat_variant_primary_owner_sync
AFTER UPDATE OF product_id ON catalog_productvariant
FOR EACH ROW EXECUTE FUNCTION catalog_sync_variant_primary_owner();
"""

DROP_PRIMARY_MEDIA_TRIGGER_SQL = r"""
DROP TRIGGER IF EXISTS cat_variant_primary_owner_sync ON catalog_productvariant;
DROP FUNCTION IF EXISTS catalog_sync_variant_primary_owner();
DROP TRIGGER IF EXISTS cat_variantmedia_primary_sync ON catalog_variantmedia;
DROP FUNCTION IF EXISTS catalog_sync_variantmedia_primary();
DROP TRIGGER IF EXISTS cat_productmedia_primary_sync ON catalog_productmedia;
DROP FUNCTION IF EXISTS catalog_sync_productmedia_primary();
"""


def copy_categories_forward(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    ProductCategory = apps.get_model("catalog", "ProductCategory")
    ProductCategory.objects.bulk_create(
        [
            ProductCategory(
                id=uuid.uuid4(),
                product_id=product.pk,
                category_id=product.category_id,
            )
            for product in Product.objects.exclude(category_id=None).iterator()
        ],
        batch_size=1000,
    )


def copy_categories_reverse(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    ProductCategory = apps.get_model("catalog", "ProductCategory")
    for product in Product.objects.iterator():
        link = (
            ProductCategory.objects.filter(product_id=product.pk)
            .order_by("category__position", "category__name", "category_id")
            .first()
        )
        if link is None:
            raise RuntimeError(
                f"Product {product.pk} has no category; cannot reverse migration."
            )
        Product.objects.filter(pk=product.pk).update(category_id=link.category_id)


def move_variant_media_forward(apps, schema_editor):
    ProductMedia = apps.get_model("catalog", "ProductMedia")
    VariantMedia = apps.get_model("catalog", "VariantMedia")

    media_rows = list(
        ProductMedia.objects.filter(variant_id__isnull=False).iterator()
    )
    if not media_rows:
        return

    VariantMedia.objects.bulk_create(
        [
            VariantMedia(
                id=row.id,
                variant_id=row.variant_id,
                image=row.image.name,
                alt_text=row.alt_text,
                position=row.position,
                is_primary=row.is_primary,
                created_at=row.created_at,
            )
            for row in media_rows
        ],
        batch_size=1000,
    )
    for row in media_rows:
        VariantMedia.objects.filter(pk=row.pk).update(created_at=row.created_at)
    ProductMedia.objects.filter(variant_id__isnull=False).delete()


def move_variant_media_reverse(apps, schema_editor):
    ProductMedia = apps.get_model("catalog", "ProductMedia")
    VariantMedia = apps.get_model("catalog", "VariantMedia")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    media_rows = list(VariantMedia.objects.iterator())
    if not media_rows:
        return

    variant_ids = {row.variant_id for row in media_rows}
    product_by_variant = dict(
        ProductVariant.objects.filter(pk__in=variant_ids).values_list(
            "pk", "product_id"
        )
    )

    restored = []
    for row in media_rows:
        product_id = product_by_variant.get(row.variant_id)
        if product_id is None:
            raise RuntimeError(
                f"VariantMedia {row.pk} references missing variant {row.variant_id}."
            )
        restored.append(
            ProductMedia(
                id=row.id,
                product_id=product_id,
                variant_id=row.variant_id,
                image=row.image.name,
                alt_text=row.alt_text,
                position=row.position,
                is_primary=row.is_primary,
                created_at=row.created_at,
            )
        )

    ProductMedia.objects.bulk_create(restored, batch_size=1000)
    for row in media_rows:
        ProductMedia.objects.filter(pk=row.pk).update(created_at=row.created_at)
    VariantMedia.objects.all().delete()


def backfill_primary_media(apps, schema_editor):
    ProductPrimaryMedia = apps.get_model("catalog", "ProductPrimaryMedia")
    ProductMedia = apps.get_model("catalog", "ProductMedia")
    VariantMedia = apps.get_model("catalog", "VariantMedia")
    ProductVariant = apps.get_model("catalog", "ProductVariant")

    rows = [
        ProductPrimaryMedia(
            id=uuid.uuid4(),
            product_id=media.product_id,
            product_media_id=media.pk,
            variant_media_id=None,
        )
        for media in ProductMedia.objects.filter(is_primary=True).iterator()
    ]

    variant_media = list(VariantMedia.objects.filter(is_primary=True).iterator())
    if variant_media:
        variant_ids = {media.variant_id for media in variant_media}
        product_by_variant = dict(
            ProductVariant.objects.filter(pk__in=variant_ids).values_list(
                "pk", "product_id"
            )
        )
        rows.extend(
            ProductPrimaryMedia(
                id=uuid.uuid4(),
                product_id=product_by_variant[media.variant_id],
                product_media_id=None,
                variant_media_id=media.pk,
            )
            for media in variant_media
        )

    ProductPrimaryMedia.objects.bulk_create(rows, batch_size=1000)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0003_alter_attribute_options_alter_brand_options_and_more"),
    ]

    operations = [
        migrations.RunSQL(
            DROP_MEDIA_VARIANT_TRIGGER_SQL,
            RESTORE_MEDIA_VARIANT_TRIGGER_SQL,
        ),
        migrations.RenameModel(
            old_name="CollectionItem",
            new_name="ProductCollection",
        ),
        migrations.AlterField(
            model_name="productcollection",
            name="collection",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="product_links",
                to="catalog.collection",
            ),
        ),
        migrations.AlterField(
            model_name="productcollection",
            name="product",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="collection_links",
                to="catalog.product",
            ),
        ),
        migrations.CreateModel(
            name="ProductCategory",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "product",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="category_links",
                        to="catalog.product",
                    ),
                ),
                (
                    "category",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="product_links",
                        to="catalog.category",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("product", "category"),
                        name="cat_product_category_uniq",
                    )
                ],
            },
        ),
        migrations.RunSQL(
            MULTI_CATEGORY_ATTRIBUTE_TRIGGER_SQL,
            SINGLE_CATEGORY_ATTRIBUTE_TRIGGER_SQL,
        ),
        migrations.AlterField(
            model_name="product",
            name="category",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="products",
                to="catalog.category",
            ),
        ),
        migrations.RunPython(
            copy_categories_forward,
            copy_categories_reverse,
        ),
        migrations.RemoveField(
            model_name="product",
            name="category",
        ),
        migrations.AddField(
            model_name="product",
            name="categories",
            field=models.ManyToManyField(
                related_name="products",
                through="catalog.ProductCategory",
                to="catalog.category",
            ),
        ),
        migrations.CreateModel(
            name="VariantMedia",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "image",
                    models.ImageField(
                        upload_to="catalog/variants/%Y/%m/",
                        validators=[catalog.validators.validate_catalog_image],
                    ),
                ),
                ("alt_text", models.CharField(blank=True, max_length=240)),
                ("position", models.PositiveIntegerField(default=0)),
                ("is_primary", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "variant",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="variant_media",
                        to="catalog.productvariant",
                    ),
                ),
            ],
            options={
                "ordering": ("position", "created_at"),
            },
        ),
        # Reverse runs this after the media transfer and before deferred SQL.
        migrations.RunSQL(
            sql="SELECT 1",
            reverse_sql="SET CONSTRAINTS ALL IMMEDIATE",
        ),
        migrations.RunPython(
            move_variant_media_forward,
            move_variant_media_reverse,
        ),
        migrations.RemoveField(
            model_name="productmedia",
            name="variant",
        ),
        migrations.AlterField(
            model_name="variantmedia",
            name="variant",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="media",
                to="catalog.productvariant",
            ),
        ),
        migrations.CreateModel(
            name="ProductPrimaryMedia",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "product",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="primary_media",
                        to="catalog.product",
                    ),
                ),
                (
                    "product_media",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="primary_registry",
                        to="catalog.productmedia",
                    ),
                ),
                (
                    "variant_media",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="primary_registry",
                        to="catalog.variantmedia",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=(
                            models.Q(
                                product_media__isnull=False,
                                variant_media__isnull=True,
                            )
                            | models.Q(
                                product_media__isnull=True,
                                variant_media__isnull=False,
                            )
                        ),
                        name="cat_primary_media_exactly_one",
                    )
                ],
            },
        ),
        migrations.RunPython(backfill_primary_media, migrations.RunPython.noop),
        migrations.RunSQL(
            CREATE_PRIMARY_MEDIA_TRIGGER_SQL,
            DROP_PRIMARY_MEDIA_TRIGGER_SQL,
        ),
    ]
