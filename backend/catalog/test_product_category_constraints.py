from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test import TransactionTestCase

from catalog.models import (
    Category,
    Product,
    ProductCategory,
    ProductVariant,
    create_product,
)


class ProductCategoryDatabaseConstraintTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.category = Category.objects.create(
            name="شال",
            slug="scarf",
        )

    def create_product(self, *, slug="scarf-one", sku="SCARF-1", categories=None):
        if categories is None:
            categories = [self.category]
        return create_product(
            product_data={
                "name": "روسری",
                "slug": slug,
                "base_price_toman": 100000,
            },
            categories=categories,
            first_variant_data={"sku": sku},
        )

    def test_product_and_category_can_be_created_in_one_transaction(self):
        product, variant = self.create_product()

        self.assertTrue(
            ProductCategory.objects.filter(
                product=product,
                category=self.category,
            ).exists()
        )
        self.assertTrue(variant.is_active)

    def test_database_rejects_product_without_category_even_with_active_variant(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                product = Product.objects.create(
                    name="بدون دسته‌بندی",
                    slug="without-category",
                    base_price_toman=100000,
                )
                ProductVariant.objects.create(
                    product=product,
                    sku="NO-CATEGORY-1",
                    is_active=True,
                )

        self.assertFalse(
            Product.objects.filter(slug="without-category").exists()
        )

    def test_database_rejects_removing_last_category(self):
        product, _ = self.create_product()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProductCategory.objects.filter(
                    product=product,
                    category=self.category,
                ).delete()

        self.assertTrue(
            ProductCategory.objects.filter(
                product=product,
                category=self.category,
            ).exists()
        )

    def test_removing_one_of_multiple_categories_is_allowed(self):
        second = Category.objects.create(
            name="روسری",
            slug="headscarf",
        )
        product, _ = self.create_product(categories=[self.category, second])

        ProductCategory.objects.filter(
            product=product,
            category=self.category,
        ).delete()

        self.assertEqual(
            list(product.categories.values_list("pk", flat=True)),
            [second.pk],
        )

    def test_category_reassignment_is_allowed_atomically(self):
        second = Category.objects.create(
            name="روسری",
            slug="headscarf",
        )
        product, _ = self.create_product()

        with transaction.atomic():
            ProductCategory.objects.filter(
                product=product,
                category=self.category,
            ).delete()
            ProductCategory.objects.create(
                product=product,
                category=second,
            )

        self.assertEqual(
            list(product.categories.values_list("pk", flat=True)),
            [second.pk],
        )

    def test_bulk_category_insertion_satisfies_deferred_constraint(self):
        second = Category.objects.create(
            name="روسری",
            slug="headscarf",
        )

        with transaction.atomic():
            product = Product.objects.create(
                name="چند دسته",
                slug="multi-category",
                base_price_toman=150000,
            )
            ProductVariant.objects.create(
                product=product,
                sku="MULTI-CATEGORY-1",
            )
            ProductCategory.objects.bulk_create(
                [
                    ProductCategory(product=product, category=self.category),
                    ProductCategory(product=product, category=second),
                ]
            )

        self.assertEqual(product.categories.count(), 2)

    def test_concurrent_removal_of_different_category_links_is_serialized(self):
        if connection.vendor != "postgresql":
            self.skipTest("This concurrency guarantee is PostgreSQL-specific.")

        second = Category.objects.create(
            name="روسری",
            slug="headscarf",
        )
        product, _ = self.create_product(categories=[self.category, second])
        barrier = Barrier(2)

        def remove_link(category_id):
            close_old_connections()
            try:
                try:
                    with transaction.atomic():
                        barrier.wait(timeout=10)
                        ProductCategory.objects.filter(
                            product_id=product.pk,
                            category_id=category_id,
                        ).delete()
                except IntegrityError:
                    return "rejected"
                return "deleted"
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(
                executor.map(
                    remove_link,
                    (self.category.pk, second.pk),
                )
            )

        self.assertCountEqual(outcomes, ["deleted", "rejected"])
        self.assertEqual(
            ProductCategory.objects.filter(product=product).count(),
            1,
        )
