from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from catalog.models import Attribute, AttributeOption, Brand, Category, CategoryAttribute, ProductAttributeValue, ProductVariant, VariantAttributeValue, create_product
from inventory.models import InventoryBalance, Warehouse


class PublicCatalogApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="شال", slug="scarf-public")
        self.brand = Brand.objects.create(name="مدیسا", slug="medisa-public")
        self.product, self.variant = create_product(
            product_data={"name": "روسری ابریشم", "slug": "silk-scarf-public", "base_price_toman": 120000, "is_published": True, "brand": self.brand},
            categories=[self.category],
            first_variant_data={"sku": "SCARF-PUBLIC"},
        )

    def test_catalog_is_public_and_only_published_active_products_are_visible(self):
        response = self.client.get("/api/v1/catalog/products/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["slug"] for item in response.data["results"]], [self.product.slug])
        self.product.is_published = False
        self.product.save(update_fields=("is_published",))
        response = self.client.get("/api/v1/catalog/products/")
        self.assertEqual(response.data["results"], [])

    def test_search_category_brand_sort_and_detail(self):
        self.assertEqual(self.client.get("/api/v1/catalog/products/?search=ابریشم").data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/catalog/products/?category=scarf-public").data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/catalog/products/?brand=medisa-public").data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/catalog/products/?sort=invalid").status_code, 400)
        detail = self.client.get(f"/api/v1/catalog/products/{self.product.slug}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["variants"][0]["id"], str(self.variant.pk))
        self.assertEqual(detail.data["price_toman"], 120000)

    def test_categories_are_public_and_active_only(self):
        self.assertEqual(self.client.get("/api/v1/catalog/categories/").status_code, 200)
        self.category.is_active = False
        self.category.save(update_fields=("is_active",))
        self.assertEqual(self.client.get("/api/v1/catalog/categories/").data, [])

    def test_filterable_variant_attribute_values_are_supported_and_validated(self):
        attribute = Attribute.objects.create(name="رنگ", slug="color-public", data_type=Attribute.DataType.OPTION, scope=Attribute.Scope.VARIANT, is_filterable=True)
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        option = AttributeOption.objects.create(attribute=attribute, value="زرشکی")
        VariantAttributeValue.objects.create(variant=self.variant, attribute=attribute, option=option)
        filtered = self.client.get("/api/v1/catalog/products/?attribute.color-public=زرشکی")
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.data["count"], 1)
        invalid = self.client.get("/api/v1/catalog/products/?attribute.missing=red")
        self.assertEqual(invalid.status_code, 400)

    def test_out_of_stock_products_remain_visible_and_in_stock_filter_is_explicit(self):
        warehouse = Warehouse.objects.create(code="PUBLIC", name="انبار عمومی")
        InventoryBalance.objects.create(warehouse=warehouse, product_variant=self.variant, sellable_quantity=2)
        self.assertTrue(self.client.get("/api/v1/catalog/products/").data["results"][0]["is_available"])
        self.assertEqual(self.client.get("/api/v1/catalog/products/?in_stock=true").data["count"], 1)
        InventoryBalance.objects.filter(product_variant=self.variant).update(sellable_quantity=0)
        self.assertEqual(self.client.get("/api/v1/catalog/products/?in_stock=true").data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/catalog/products/?in_stock=false").data["count"], 1)

    def test_inactive_variant_stock_does_not_make_product_available(self):
        inactive = ProductVariant.objects.create(product=self.product, sku="SCARF-INACTIVE", is_active=False)
        warehouse = Warehouse.objects.create(code="INACTIVE", name="انبار مدل غیرفعال")
        InventoryBalance.objects.create(warehouse=warehouse, product_variant=inactive, sellable_quantity=3)

        response = self.client.get("/api/v1/catalog/products/")
        self.assertFalse(response.data["results"][0]["is_available"])
        self.assertEqual(self.client.get("/api/v1/catalog/products/?in_stock=true").data["count"], 0)

    def test_paginated_product_query_count_does_not_grow_per_product(self):
        attribute = Attribute.objects.create(name="جنس فهرست", slug="catalog-material-query", data_type=Attribute.DataType.TEXT, scope=Attribute.Scope.PRODUCT, is_filterable=True)
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        ProductAttributeValue.objects.create(product=self.product, attribute=attribute, text_value="پنبه")

        with CaptureQueriesContext(connection) as one_product_queries:
            response = self.client.get("/api/v1/catalog/products/")
        self.assertEqual(response.status_code, 200)

        for index in range(3):
            product, _ = create_product(
                product_data={"name": f"محصول پرس‌وجو {index}", "slug": f"catalog-query-{index}", "base_price_toman": 10000, "is_published": True},
                categories=[self.category],
                first_variant_data={"sku": f"CATALOG-QUERY-{index}"},
            )
            ProductAttributeValue.objects.create(product=product, attribute=attribute, text_value="پنبه")

        with CaptureQueriesContext(connection) as four_product_queries:
            response = self.client.get("/api/v1/catalog/products/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(four_product_queries), len(one_product_queries))

    def test_category_query_count_does_not_grow_per_category(self):
        attribute = Attribute.objects.create(name="رنگ دسته", slug="category-color-query", data_type=Attribute.DataType.OPTION, scope=Attribute.Scope.PRODUCT, is_filterable=True)
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        AttributeOption.objects.create(attribute=attribute, value="آبی")

        with CaptureQueriesContext(connection) as one_category_queries:
            response = self.client.get("/api/v1/catalog/categories/")
        self.assertEqual(response.status_code, 200)

        for index in range(3):
            category = Category.objects.create(name=f"دسته پرس‌وجو {index}", slug=f"category-query-{index}")
            CategoryAttribute.objects.create(category=category, attribute=attribute)

        with CaptureQueriesContext(connection) as four_category_queries:
            response = self.client.get("/api/v1/catalog/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(four_category_queries), len(one_category_queries))

    def test_product_listing_uses_project_pagination(self):
        for index in range(21):
            create_product(
                product_data={"name": f"محصول {index}", "slug": f"public-page-{index}", "base_price_toman": 10000, "is_published": True},
                categories=[self.category],
                first_variant_data={"sku": f"PUBLIC-PAGE-{index}"},
            )
        first = self.client.get("/api/v1/catalog/products/")
        second = self.client.get("/api/v1/catalog/products/?page=2")
        self.assertEqual(first.data["count"], 22)
        self.assertEqual(len(first.data["results"]), 20)
        self.assertEqual(len(second.data["results"]), 2)
