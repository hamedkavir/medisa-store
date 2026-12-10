from datetime import timedelta
from io import BytesIO
import sys
import tempfile
import threading
import uuid

from django.core.exceptions import FieldDoesNotExist, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from PIL import Image

from catalog.models import (
    Attribute,
    AttributeOption,
    Brand,
    Category,
    CategoryAttribute,
    Collection,
    Product,
    ProductAttributeValue,
    ProductCategory,
    ProductCollection,
    ProductMedia,
    ProductPrimaryMedia,
    ProductVariant,
    VariantAttributeValue,
    VariantMedia,
    create_product,
)


def small_png(name="sample.png"):
    buffer = BytesIO()
    Image.new("RGB", (8, 8), "white").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class CatalogModelTests(TestCase):
    def setUp(self):
        self.media_temp = tempfile.TemporaryDirectory()
        self.media_settings = override_settings(MEDIA_ROOT=self.media_temp.name)
        self.media_settings.enable()
        self.category = Category.objects.create(name="شال", slug="scarf")

    def tearDown(self):
        self.media_settings.disable()
        self.media_temp.cleanup()

    def product(self, **overrides):
        sku = overrides.pop("sku", "SCARF-1")
        data = {"name": "روسری", "slug": "scarf-one", "base_price_toman": 100000}
        data.update(overrides)
        categories = data.pop("categories", [self.category])
        return create_product(
            product_data=data,
            categories=categories,
            first_variant_data={"sku": sku},
        )[0]

    def test_product_and_first_variant_are_created_as_one_service(self):
        product, variant = create_product(
            product_data={"name": "کیف", "slug": "bag", "base_price_toman": 200000},
            categories=[self.category],
            first_variant_data={"sku": "BAG-1"},
        )
        self.assertEqual(product.variants.count(), 1)
        self.assertEqual(variant.effective_price_toman, 200000)
        self.assertEqual(product.id.version, 4)

    def test_product_can_belong_to_multiple_categories(self):
        other = Category.objects.create(name="روسری", slug="headscarf")
        product = self.product(categories=[self.category, other])
        self.assertEqual(set(product.categories.all()), {self.category, other})
        self.assertEqual(ProductCategory.objects.filter(product=product).count(), 2)
        self.assertEqual(set(self.category.products.all()), {product})
        self.assertEqual(set(other.products.all()), {product})

    def test_duplicate_product_category_link_is_rejected(self):
        product = self.product()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductCategory.objects.create(product=product, category=self.category)

    def test_create_product_supports_multiple_categories(self):
        other = Category.objects.create(name="روسری", slug="headscarf")
        product, variant = create_product(
            product_data={"name": "چند دسته", "slug": "multi-category", "base_price_toman": 150000},
            categories=[self.category, other],
            first_variant_data={"sku": "MULTI-1"},
        )
        self.assertEqual(set(product.categories.all()), {self.category, other})
        self.assertEqual(ProductCategory.objects.filter(product=product).count(), 2)
        self.assertEqual(product.variants.get(), variant)

    def test_create_product_requires_at_least_one_category(self):
        with self.assertRaises(ValidationError):
            create_product(
                product_data={"name": "بدون دسته", "slug": "no-category", "base_price_toman": 1},
                first_variant_data={"sku": "NO-CAT-1"},
            )
        self.assertFalse(Product.objects.filter(slug="no-category").exists())

    def test_create_product_accepts_legacy_single_category_key(self):
        product, variant = create_product(
            product_data={
                "name": "قدیمی",
                "slug": "legacy-category",
                "base_price_toman": 1,
                "category": self.category,
            },
            first_variant_data={"sku": "LEGACY-1"},
        )
        self.assertEqual(list(product.categories.all()), [self.category])
        self.assertEqual(variant.product, product)

    def test_create_product_rolls_back_when_first_variant_fails(self):
        self.product()
        with self.assertRaises(IntegrityError):
            create_product(
                product_data={"name": "ناموفق", "slug": "failed-product", "base_price_toman": 1},
                categories=[self.category],
                first_variant_data={"sku": "SCARF-1"},
            )
        self.assertFalse(Product.objects.filter(slug="failed-product").exists())
        self.assertFalse(ProductCategory.objects.filter(product__slug="failed-product").exists())

    def test_create_product_rejects_inactive_first_variant(self):
        with self.assertRaises(ValidationError):
            create_product(
                product_data={"name": "غیرفعال", "slug": "inactive-first", "base_price_toman": 1},
                categories=[self.category],
                first_variant_data={"sku": "INACTIVE-1", "is_active": False},
            )
        self.assertFalse(Product.objects.filter(slug="inactive-first").exists())

    def test_product_cannot_commit_without_active_variant(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            product = Product.objects.create(name="تک", slug="solo", base_price_toman=1)
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS cat_product_active_variant_required IMMEDIATE")
            product

    def test_last_active_variant_cannot_be_deactivated(self):
        product = self.product()
        variant = product.variants.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.filter(pk=variant.pk).update(is_active=False)
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS cat_variant_keeps_product_sellable IMMEDIATE")

    def test_variant_sku_is_case_insensitive_and_cannot_be_reused_after_deactivation(self):
        product = self.product()
        variant = product.variants.get()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.create(product=product, sku="scarf-1")
        ProductVariant.objects.create(product=product, sku="SCARF-2")
        ProductVariant.objects.filter(pk=variant.pk).update(is_active=False)
        other = self.product(name="روسری دوم", slug="scarf-two", sku="SCARF-3")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.create(product=other, sku="SCARF-1")

    def test_variant_identity_is_permanent_and_physical_deletion_is_blocked(self):
        product = self.product()
        variant = product.variants.get()
        ProductVariant.objects.create(product=product, sku="SCARF-2")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.filter(pk=variant.pk).update(sku="SCARF-3")
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.filter(pk=variant.pk).delete()

    def test_slug_is_case_insensitive(self):
        Brand.objects.create(name="A", slug="Silk")

        with self.assertRaises(IntegrityError), transaction.atomic():
            Brand.objects.create(name="B", slug="sILK")


    def test_category_self_parent_and_cycle_are_rejected(self):
        parent = self.category
        child = Category.objects.create(name="شال نخی", slug="cotton-scarf", parent=parent)
        parent.parent = child
        with self.assertRaises(ValidationError):
            parent.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.filter(pk=parent.pk).update(parent_id=parent.pk)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.filter(pk=parent.pk).update(parent=child)

    def test_product_and_variant_attribute_scope_and_datatype_are_validated(self):
        product = self.product()
        product_attr = Attribute.objects.create(name="جنس", slug="material", data_type="text", scope="product")
        CategoryAttribute.objects.create(category=self.category, attribute=product_attr)
        ProductAttributeValue.objects.create(product=product, attribute=product_attr, text_value="ابریشم")
        with self.assertRaises(ValidationError):
            ProductAttributeValue.objects.create(product=product, attribute=product_attr, integer_value=2)

        variant_attr = Attribute.objects.create(name="رنگ", slug="color", data_type="option", scope="variant")
        CategoryAttribute.objects.create(category=self.category, attribute=variant_attr)
        option = AttributeOption.objects.create(attribute=variant_attr, value="زرشکی")
        variant = product.variants.get()
        VariantAttributeValue.objects.create(variant=variant, attribute=variant_attr, option=option)
        with self.assertRaises(ValidationError):
            ProductAttributeValue.objects.create(product=product, attribute=variant_attr, text_value="غلط")

    def test_attribute_assigned_to_any_product_category_is_allowed(self):
        other = Category.objects.create(name="روسری", slug="headscarf")
        product = self.product(categories=[self.category, other])
        attribute = Attribute.objects.create(name="جنس", slug="material", data_type="text", scope="product")
        CategoryAttribute.objects.create(category=other, attribute=attribute)
        ProductAttributeValue.objects.create(product=product, attribute=attribute, text_value="ابریشم")
        self.assertTrue(ProductAttributeValue.objects.filter(product=product, attribute=attribute).exists())

    def test_variant_attribute_uses_product_categories(self):
        other = Category.objects.create(name="روسری", slug="headscarf")
        product = self.product(categories=[self.category, other])
        attribute = Attribute.objects.create(name="رنگ", slug="color", data_type="option", scope="variant")
        CategoryAttribute.objects.create(category=other, attribute=attribute)
        option = AttributeOption.objects.create(attribute=attribute, value="زرشکی")
        VariantAttributeValue.objects.create(
            variant=product.variants.get(),
            attribute=attribute,
            option=option,
        )

    def test_attribute_assigned_to_no_product_category_is_rejected_at_db_level(self):
        other = Category.objects.create(name="روسری", slug="headscarf")
        product = self.product()
        attribute = Attribute.objects.create(name="جنس", slug="material", data_type="text", scope="product")
        CategoryAttribute.objects.create(category=other, attribute=attribute)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductAttributeValue.objects.bulk_create(
                [ProductAttributeValue(product=product, attribute=attribute, text_value="ابریشم")]
            )

    def test_option_must_belong_to_same_attribute(self):
        product = self.product()
        first = Attribute.objects.create(name="رنگ اصلی", slug="main-color", data_type="option", scope="product")
        second = Attribute.objects.create(name="طرح", slug="pattern", data_type="option", scope="product")
        CategoryAttribute.objects.create(category=self.category, attribute=first)
        foreign_option = AttributeOption.objects.create(attribute=second, value="راه‌راه")
        with self.assertRaises(ValidationError):
            ProductAttributeValue.objects.create(product=product, attribute=first, option=foreign_option)

        text_attr = Attribute.objects.create(name="بافت", slug="weave", data_type="text", scope="product")
        with self.assertRaises(IntegrityError), transaction.atomic():
            AttributeOption.objects.bulk_create([AttributeOption(attribute=text_attr, value="نخی")])

    def test_only_one_primary_image_per_product_and_images_are_validated(self):
        product = self.product()
        ProductMedia.objects.create(product=product, image=small_png(), is_primary=True)
        with self.assertRaises(ValidationError):
            ProductMedia.objects.create(product=product, image=small_png("second.png"), is_primary=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductMedia.objects.bulk_create(
                [ProductMedia(product=product, image=small_png("third.png"), is_primary=True)]
            )
        with self.assertRaises(ValidationError):
            ProductMedia.objects.create(product=product, image=SimpleUploadedFile("script.gif", b"bad", content_type="image/gif"))

    def test_product_media_belongs_to_product_only(self):
        product = self.product()
        media = ProductMedia.objects.create(product=product, image=small_png())
        self.assertEqual(media.product, product)
        with self.assertRaises(FieldDoesNotExist):
            ProductMedia._meta.get_field("variant")

    def test_variant_media_is_owned_by_variant_and_validated(self):
        product = self.product()
        variant = product.variants.get()
        media = VariantMedia.objects.create(variant=variant, image=small_png("variant.png"))
        self.assertEqual(list(variant.media.all()), [media])
        with self.assertRaises(ValidationError):
            VariantMedia.objects.create(
                variant=variant,
                image=SimpleUploadedFile("script.gif", b"bad", content_type="image/gif"),
            )
        self.assertIn("is_primary", [field.name for field in VariantMedia._meta.get_fields()])
        self.assertFalse(media.is_primary)
        primary = VariantMedia.objects.create(
            variant=variant,
            image=small_png("primary.png"),
            is_primary=True,
        )
        self.assertTrue(primary.is_primary)

    def test_collections_use_product_collection_through_model(self):
        product = self.product()
        collection = Collection.objects.create(name="تابستان", slug="summer")
        collection.products.add(product)
        self.assertEqual(list(product.collections.all()), [collection])
        link = ProductCollection.objects.get(collection=collection, product=product)
        self.assertEqual(link.position, 0)

    def test_primary_media_is_unique_across_product_and_variant_media(self):
        product = self.product()
        ProductMedia.objects.create(product=product, image=small_png("primary.png"), is_primary=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            VariantMedia.objects.create(
                variant=product.variants.get(),
                image=small_png("variant.png"),
                is_primary=True,
            )
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=product).count(), 1)

        other = self.product(name="روسری دوم", slug="scarf-two", sku="SCARF-2")
        VariantMedia.objects.create(
            variant=other.variants.get(),
            image=small_png("other-variant.png"),
            is_primary=True,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductMedia.objects.create(
                product=other,
                image=small_png("other-primary.png"),
                is_primary=True,
            )
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=other).count(), 1)

    def test_primary_media_can_be_demoted_and_replaced(self):
        product = self.product()
        primary = ProductMedia.objects.create(product=product, image=small_png("primary.png"), is_primary=True)
        primary.is_primary = False
        primary.save()
        variant_media = VariantMedia.objects.create(
            variant=product.variants.get(),
            image=small_png("variant.png"),
            is_primary=True,
        )
        self.assertTrue(variant_media.is_primary)
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=product).count(), 1)
        self.assertEqual(
            ProductPrimaryMedia.objects.get(product=product).variant_media_id,
            variant_media.pk,
        )

    def test_primary_media_product_owner_change_is_guarded(self):
        source = self.product()
        target = self.product(name="روسری دوم", slug="scarf-two", sku="SCARF-2")
        media = ProductMedia.objects.create(product=source, image=small_png("primary.png"), is_primary=True)
        VariantMedia.objects.create(
            variant=target.variants.get(),
            image=small_png("target-variant.png"),
            is_primary=True,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            media.product = target
            media.save()
        self.assertEqual(ProductPrimaryMedia.objects.get(product=source).product_media_id, media.pk)
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=target).count(), 1)

    def test_primary_media_variant_owner_change_is_guarded(self):
        source = self.product()
        target = self.product(name="روسری دوم", slug="scarf-two", sku="SCARF-2")
        ProductMedia.objects.create(product=source, image=small_png("source-primary.png"), is_primary=True)
        media = VariantMedia.objects.create(
            variant=target.variants.get(),
            image=small_png("target-variant.png"),
            is_primary=False,
        )
        media.variant = source.variants.get()
        media.is_primary = True
        with self.assertRaises(IntegrityError), transaction.atomic():
            media.save()
        self.assertEqual(ProductPrimaryMedia.objects.get(product=source).product_media_id is not None, True)
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=target).count(), 0)

    def test_variant_product_change_is_guarded(self):
        source = self.product()
        target = self.product(name="روسری دوم", slug="scarf-two", sku="SCARF-2")
        source_variant = source.variants.get()
        VariantMedia.objects.create(
            variant=source_variant,
            image=small_png("source-variant.png"),
            is_primary=True,
        )
        ProductMedia.objects.create(product=target, image=small_png("target-primary.png"), is_primary=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductVariant.objects.filter(pk=source_variant.pk).update(product=target)
        self.assertEqual(ProductPrimaryMedia.objects.get(product=source).variant_media_id is not None, True)
        self.assertEqual(ProductPrimaryMedia.objects.get(product=target).product_media_id is not None, True)

    def test_deleting_primary_media_does_not_auto_promote(self):
        product = self.product()
        primary = ProductMedia.objects.create(product=product, image=small_png("primary.png"), is_primary=True)
        other = ProductMedia.objects.create(product=product, image=small_png("other.png"), position=1)
        primary.delete()
        other.refresh_from_db()
        self.assertFalse(other.is_primary)
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=product).count(), 0)
        replacement = ProductMedia.objects.create(
            product=product,
            image=small_png("replacement.png"),
            is_primary=True,
        )
        self.assertTrue(replacement.is_primary)


class CatalogMigrationMediaTests(TransactionTestCase):
    """Run real schema migrations outside TestCase's global transaction.

    Migration 0004 raises deferred constraints to IMMEDIATE at the end of its
    reverse path, before Django creates the ProductMedia.variant index from
    deferred SQL. This test validates the real migration behavior with data in
    both directions.
    """

    migrate_from = [
        ("catalog", "0003_alter_attribute_options_alter_brand_options_and_more")
    ]
    migrate_to = [("catalog", "0004_catalog_multi_category_and_variant_media")]

    def test_variant_media_is_primary_is_preserved_in_both_directions(self):
        try:
            connection.commit()
            executor = MigrationExecutor(connection)
            executor.migrate(self.migrate_from)
            old_apps = executor.loader.project_state(self.migrate_from).apps
            Category = old_apps.get_model("catalog", "Category")
            Product = old_apps.get_model("catalog", "Product")
            ProductVariant = old_apps.get_model("catalog", "ProductVariant")
            ProductMedia = old_apps.get_model("catalog", "ProductMedia")

            fixed_created_at = (timezone.now() - timedelta(days=2)).replace(
                microsecond=0
            )
            variant_image = "catalog/products/test/variant.png"
            product_image = "catalog/products/test/product.png"

            with transaction.atomic():
                category = Category.objects.create(name="شال", slug="scarf")
                product = Product.objects.create(
                    name="روسری",
                    slug="scarf-one",
                    category_id=category.pk,
                    base_price_toman=100000,
                )
                variant = ProductVariant.objects.create(
                    product_id=product.pk,
                    sku="SCARF-1",
                )

            variant_media = ProductMedia.objects.create(
                id=uuid.uuid4(),
                product_id=product.pk,
                variant_id=variant.pk,
                image=variant_image,
                alt_text="variant",
                position=3,
                is_primary=True,
            )
            product_media = ProductMedia.objects.create(
                id=uuid.uuid4(),
                product_id=product.pk,
                image=product_image,
                alt_text="product",
                position=1,
                is_primary=False,
            )
            ProductMedia.objects.filter(pk=variant_media.pk).update(
                created_at=fixed_created_at
            )

            connection.commit()
            executor = MigrationExecutor(connection)
            executor.migrate(self.migrate_to)
            new_apps = executor.loader.project_state(self.migrate_to).apps
            VariantMedia = new_apps.get_model("catalog", "VariantMedia")
            NewProductMedia = new_apps.get_model("catalog", "ProductMedia")
            ProductCategory = new_apps.get_model("catalog", "ProductCategory")

            moved = VariantMedia.objects.get(pk=variant_media.pk)
            self.assertEqual(moved.variant_id, variant.pk)
            self.assertEqual(moved.image.name, variant_image)
            self.assertEqual(moved.alt_text, "variant")
            self.assertEqual(moved.position, 3)
            self.assertTrue(moved.is_primary)
            self.assertEqual(moved.created_at, fixed_created_at)

            self.assertFalse(
                NewProductMedia.objects.filter(pk=variant_media.pk).exists()
            )
            remaining = NewProductMedia.objects.get(pk=product_media.pk)
            self.assertFalse(remaining.is_primary)
            self.assertEqual(remaining.image.name, product_image)
            self.assertTrue(
                ProductCategory.objects.filter(
                    product_id=product.pk,
                    category_id=category.pk,
                ).exists()
            )

            connection.commit()
            executor = MigrationExecutor(connection)
            executor.migrate(self.migrate_from)
            reverse_apps = executor.loader.project_state(self.migrate_from).apps
            ReverseProductMedia = reverse_apps.get_model("catalog", "ProductMedia")

            restored = ReverseProductMedia.objects.get(pk=variant_media.pk)
            self.assertEqual(restored.product_id, product.pk)
            self.assertEqual(restored.variant_id, variant.pk)
            self.assertEqual(restored.image.name, variant_image)
            self.assertEqual(restored.alt_text, "variant")
            self.assertEqual(restored.position, 3)
            self.assertTrue(restored.is_primary)
            self.assertEqual(restored.created_at, fixed_created_at)

            remaining = ReverseProductMedia.objects.get(pk=product_media.pk)
            self.assertIsNone(remaining.variant_id)
            self.assertFalse(remaining.is_primary)
            self.assertEqual(remaining.image.name, product_image)
        finally:
            active_error = sys.exc_info()[0] is not None
            try:
                connection.rollback()
                restore_executor = MigrationExecutor(connection)
                restore_executor.migrate(restore_executor.loader.graph.leaf_nodes())
            except Exception:
                if not active_error:
                    raise


class CatalogPrimaryMediaConcurrencyTests(TransactionTestCase):
    def test_concurrent_cross_table_primary_promotions_are_serialized(self):
        category = Category.objects.create(name="شال", slug="scarf")
        product, variant = create_product(
            product_data={
                "name": "روسری",
                "slug": "scarf-one",
                "base_price_toman": 100000,
            },
            categories=[category],
            first_variant_data={"sku": "SCARF-1"},
        )
        product_media = ProductMedia.objects.bulk_create(
            [
                ProductMedia(
                    id=uuid.uuid4(),
                    product=product,
                    image="catalog/products/test/concurrent-product.png",
                    alt_text="product",
                )
            ]
        )[0]
        variant_media = VariantMedia.objects.bulk_create(
            [
                VariantMedia(
                    id=uuid.uuid4(),
                    variant=variant,
                    image="catalog/variants/test/concurrent-variant.png",
                    alt_text="variant",
                )
            ]
        )[0]

        barrier = threading.Barrier(2)
        results = []

        def promote(media_type, media_id):
            from django.db import connections

            db = connections["default"]
            try:
                barrier.wait(timeout=10)
                with transaction.atomic():
                    if media_type == "product":
                        ProductMedia.objects.filter(pk=media_id).update(is_primary=True)
                    else:
                        VariantMedia.objects.filter(pk=media_id).update(is_primary=True)
                results.append("ok")
            except Exception as exc:
                if isinstance(exc, IntegrityError):
                    results.append("conflict")
                else:
                    results.append(f"error:{exc!r}")
            finally:
                db.close()

        threads = [
            threading.Thread(target=promote, args=("product", product_media.pk)),
            threading.Thread(target=promote, args=("variant", variant_media.pk)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)

        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(sorted(results), ["conflict", "ok"])
        self.assertEqual(
            ProductMedia.objects.filter(product=product, is_primary=True).count()
            + VariantMedia.objects.filter(variant__product=product, is_primary=True).count(),
            1,
        )
        self.assertEqual(ProductPrimaryMedia.objects.filter(product=product).count(), 1)


class AdminProductAPITests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from rest_framework.test import APIClient

        self.User = get_user_model()
        self.client = APIClient()
        self.category = Category.objects.create(name="مانتو", slug="mantou")
        self.staff = self.User.objects.create_user("09121110001")
        self.staff.is_staff = True
        self.staff.save(update_fields=("is_staff",))
        self.customer = self.User.objects.create_user("09121110002")

    def grant(self, user, codename):
        from django.contrib.auth.models import Permission

        permission = Permission.objects.get(
            content_type__app_label="catalog",
            codename=codename,
        )
        user.user_permissions.add(permission)

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def product_payload(self, **overrides):
        payload = {
            "name": "مانتو تابستانی",
            "slug": "summer-mantou",
            "description": "توضیحات محصول",
            "base_price_toman": 500000,
            "is_active": True,
            "is_published": False,
            "categories": [str(self.category.pk)],
            "first_variant": {
                "sku": "MANTOU-001",
                "name": "سایز فری",
            },
        }
        payload.update(overrides)
        return payload

    def test_anonymous_user_cannot_list_products(self):
        response = self.client.get("/api/v1/admin/catalog/products/")
        self.assertEqual(response.status_code, 403)

    def test_customer_cannot_list_products(self):
        self.authenticate(self.customer)
        response = self.client.get("/api/v1/admin/catalog/products/")
        self.assertEqual(response.status_code, 403)

    def test_staff_without_permission_cannot_list_products(self):
        self.authenticate(self.staff)
        response = self.client.get("/api/v1/admin/catalog/products/")
        self.assertEqual(response.status_code, 403)

    def test_staff_with_view_permission_can_list_products(self):
        self.grant(self.staff, "view_product")
        self.authenticate(self.staff)

        response = self.client.get("/api/v1/admin/catalog/products/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("results", response.data)

    def test_staff_with_add_permission_can_create_product(self):
        self.grant(self.staff, "add_product")
        self.authenticate(self.staff)

        response = self.client.post(
            "/api/v1/admin/catalog/products/",
            self.product_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        product = Product.objects.get(slug="summer-mantou")
        self.assertEqual(product.variants.count(), 1)
        self.assertEqual(product.categories.count(), 1)

    def test_staff_without_add_permission_cannot_create_product(self):
        self.authenticate(self.staff)

        response = self.client.post(
            "/api/v1/admin/catalog/products/",
            self.product_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Product.objects.filter(slug="summer-mantou").exists())

    def test_staff_with_change_permission_can_update_product(self):
        product, _ = create_product(
            product_data={
                "name": "مانتو",
                "slug": "mantou-update",
                "base_price_toman": 400000,
            },
            categories=[self.category],
            first_variant_data={"sku": "MANTOU-UPDATE"},
        )
        self.grant(self.staff, "change_product")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/products/{product.pk}/",
            {"name": "مانتو ویرایش‌شده"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        product.refresh_from_db()
        self.assertEqual(product.name, "مانتو ویرایش‌شده")

    def test_staff_with_change_permission_can_deactivate_product(self):
        product, _ = create_product(
            product_data={
                "name": "مانتو",
                "slug": "mantou-deactivate",
                "base_price_toman": 400000,
            },
            categories=[self.category],
            first_variant_data={"sku": "MANTOU-DEACTIVATE"},
        )
        self.grant(self.staff, "change_product")
        self.authenticate(self.staff)

        response = self.client.post(
            f"/api/v1/admin/catalog/products/{product.pk}/deactivate/"
        )

        self.assertEqual(response.status_code, 200)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

    def test_staff_without_change_permission_cannot_deactivate_product(self):
        product, _ = create_product(
            product_data={
                "name": "مانتو",
                "slug": "mantou-no-permission",
                "base_price_toman": 400000,
            },
            categories=[self.category],
            first_variant_data={"sku": "MANTOU-NO-PERM"},
        )
        self.authenticate(self.staff)

        response = self.client.post(
            f"/api/v1/admin/catalog/products/{product.pk}/deactivate/"
        )

        self.assertEqual(response.status_code, 403)
        product.refresh_from_db()
        self.assertTrue(product.is_active)


    def test_product_list_can_filter_by_active_status(self):
        create_product(
            product_data={
                "name": "محصول فعال",
                "slug": "active-product",
                "base_price_toman": 100000,
            },
            categories=[self.category],
            first_variant_data={"sku": "ACTIVE-PRODUCT"},
        )
        inactive_product, _ = create_product(
            product_data={
                "name": "محصول غیرفعال",
                "slug": "inactive-product",
                "base_price_toman": 100000,
            },
            categories=[self.category],
            first_variant_data={"sku": "INACTIVE-PRODUCT"},
        )
        inactive_product.is_active = False
        inactive_product.save(update_fields=("is_active", "updated_at"))

        self.grant(self.staff, "view_product")
        self.authenticate(self.staff)

        response = self.client.get(
            "/api/v1/admin/catalog/products/?is_active=false"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["slug"],
            "inactive-product",
        )


    def test_product_create_rejects_duplicate_sku_case_insensitively(self):
        create_product(
            product_data={
                "name": "مانتو اصلی",
                "slug": "existing-sku-product",
                "base_price_toman": 400000,
            },
            categories=[self.category],
            first_variant_data={"sku": "MANTOU-DUP"},
        )
        self.grant(self.staff, "add_product")
        self.authenticate(self.staff)

        response = self.client.post(
            "/api/v1/admin/catalog/products/",
            self.product_payload(
                slug="duplicate-sku-product",
                first_variant={"sku": "mantou-dup"},
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Product.objects.filter(slug="duplicate-sku-product").exists())
        self.assertEqual(
            ProductCategory.objects.filter(product__slug="duplicate-sku-product").count(),
            0,
        )

    def test_product_create_rejects_inactive_and_unknown_category(self):
        inactive_category = Category.objects.create(
            name="کفش", slug="inactive-shoes", is_active=False
        )
        self.grant(self.staff, "add_product")
        self.authenticate(self.staff)

        for label, category_id, slug in (
            ("inactive", str(inactive_category.pk), "inactive-category-product"),
            ("unknown", str(uuid.uuid4()), "unknown-category-product"),
        ):
            with self.subTest(label):
                response = self.client.post(
                    "/api/v1/admin/catalog/products/",
                    self.product_payload(
                        slug=slug,
                        categories=[category_id],
                        first_variant={"sku": f"SKU-{slug}"},
                    ),
                    format="json",
                )
                self.assertEqual(response.status_code, 400)
                self.assertFalse(Product.objects.filter(slug=slug).exists())

    def test_product_patch_rejects_inactive_brand_and_keeps_existing_brand(self):
        brand = Brand.objects.create(name="زارا", slug="zara-product-brand")
        product, _ = create_product(
            product_data={
                "name": "مانتو زارا",
                "slug": "brand-patch-product",
                "brand": brand,
                "base_price_toman": 500000,
            },
            categories=[self.category],
            first_variant_data={"sku": "BRAND-PATCH"},
        )
        brand.is_active = False
        brand.save(update_fields=("is_active", "updated_at"))
        self.grant(self.staff, "change_product")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/products/{product.pk}/",
            {"brand": str(brand.pk)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        product.refresh_from_db()
        self.assertEqual(product.brand_id, brand.pk)

        response = self.client.patch(
            f"/api/v1/admin/catalog/products/{product.pk}/",
            {"name": "مانتو زارا ویرایش‌شده"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        product.refresh_from_db()
        self.assertEqual(product.name, "مانتو زارا ویرایش‌شده")
        self.assertEqual(product.brand_id, brand.pk)

    def test_product_patch_rejects_empty_categories_and_keeps_existing_categories(self):
        other = Category.objects.create(name="روسری", slug="headscarf-patch")
        product, _ = create_product(
            product_data={
                "name": "مانتو",
                "slug": "empty-categories-product",
                "base_price_toman": 400000,
            },
            categories=[self.category, other],
            first_variant_data={"sku": "EMPTY-CATEGORIES"},
        )
        self.grant(self.staff, "change_product")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/products/{product.pk}/",
            {"categories": []},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            set(product.categories.values_list("pk", flat=True)),
            {self.category.pk, other.pk},
        )

    def test_product_patch_rejects_first_variant_and_creates_no_variant(self):
        product, _ = create_product(
            product_data={
                "name": "مانتو",
                "slug": "first-variant-patch-product",
                "base_price_toman": 400000,
            },
            categories=[self.category],
            first_variant_data={"sku": "FIRST-VARIANT-PATCH"},
        )
        self.grant(self.staff, "change_product")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/products/{product.pk}/",
            {"first_variant": {"sku": "EXTRA-VARIANT", "name": "اضافه"}},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(product.variants.count(), 1)
        self.assertFalse(ProductVariant.objects.filter(sku="EXTRA-VARIANT").exists())

    def test_product_list_rejects_invalid_boolean_filters(self):
        self.grant(self.staff, "view_product")
        self.authenticate(self.staff)

        for query in ("is_active=maybe", "is_published=1"):
            with self.subTest(query):
                response = self.client.get(f"/api/v1/admin/catalog/products/?{query}")
                self.assertEqual(response.status_code, 400)

        response = self.client.get("/api/v1/admin/catalog/products/?is_active=TRUE")
        self.assertEqual(response.status_code, 200)

    def test_product_delete_is_not_allowed_even_with_change_and_delete_permissions(self):
        product, _ = create_product(
            product_data={
                "name": "مانتو",
                "slug": "delete-not-allowed-product",
                "base_price_toman": 400000,
            },
            categories=[self.category],
            first_variant_data={"sku": "DELETE-NOT-ALLOWED"},
        )
        self.grant(self.staff, "change_product")
        self.grant(self.staff, "delete_product")
        # The detail view checks view permission before rejecting unsupported methods.
        self.grant(self.staff, "view_product")
        self.authenticate(self.staff)

        response = self.client.delete(f"/api/v1/admin/catalog/products/{product.pk}/")

        self.assertEqual(response.status_code, 405)
        product.refresh_from_db()
        self.assertTrue(product.is_active)
