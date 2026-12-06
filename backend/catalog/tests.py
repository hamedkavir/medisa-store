from io import BytesIO
import tempfile

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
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
    ProductMedia,
    ProductVariant,
    VariantAttributeValue,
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
        data = {"name": "روسری", "slug": "scarf-one", "category": self.category, "base_price_toman": 100000}
        data.update(overrides)
        return create_product(product_data=data, first_variant_data={"sku": "SCARF-1"})[0]

    def test_product_and_first_variant_are_created_as_one_service(self):
        product, variant = create_product(
            product_data={"name": "کیف", "slug": "bag", "category": self.category, "base_price_toman": 200000},
            first_variant_data={"sku": "BAG-1"},
        )
        self.assertEqual(product.variants.count(), 1)
        self.assertEqual(variant.effective_price_toman, 200000)
        self.assertEqual(product.id.version, 4)

    def test_product_cannot_commit_without_active_variant(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            product = Product.objects.create(name="تک", slug="solo", category=self.category, base_price_toman=1)
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS cat_product_active_variant_required IMMEDIATE")
            product  # trigger must reject the transaction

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
        other = self.product(name="روسری دوم", slug="scarf-two")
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
        with self.assertRaises(IntegrityError), transaction.atomic():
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
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductMedia.objects.create(product=product, image=small_png("second.png"), is_primary=True)
        with self.assertRaises(ValidationError):
            ProductMedia.objects.create(product=product, image=SimpleUploadedFile("script.gif", b"bad", content_type="image/gif"))

    def test_collections_are_independent_many_to_many_product_memberships(self):
        product = self.product()
        collection = Collection.objects.create(name="تابستان", slug="summer")
        collection.products.add(product)
        self.assertEqual(list(product.collections.all()), [collection])
