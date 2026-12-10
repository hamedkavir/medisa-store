from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase

from catalog.models import (
    Attribute,
    AttributeOption,
    Category,
    CategoryAttribute,
    Collection,
    ProductAttributeValue,
    ProductCollection,
    create_product,
)
from rest_framework.test import APIClient


class CollectionsAttributesAdminAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()
        self.staff = User.objects.create_user("09121113001")
        self.staff.is_staff = True
        self.staff.save(update_fields=("is_staff",))
        self.customer = User.objects.create_user("09121113002")
        self.category = Category.objects.create(name="پوشاک", slug="clothing")
        self.other_category = Category.objects.create(name="زنانه", slug="women")
        self.collection = Collection.objects.create(name="بهاره", slug="spring")
        self.product, self.variant = create_product(
            product_data={
                "name": "مانتو",
                "slug": "mantou",
                "base_price_toman": 800000,
            },
            first_variant_data={"sku": "MANTOU-001"},
            categories=[self.category],
        )

    def grant(self, *codenames):
        for codename in codenames:
            permission = Permission.objects.get(
                content_type__app_label="catalog", codename=codename
            )
            self.staff.user_permissions.add(permission)
        for cache_name in ("_perm_cache", "_user_perm_cache", "_group_perm_cache"):
            if hasattr(self.staff, cache_name):
                delattr(self.staff, cache_name)

    def auth(self, user=None):
        self.client.force_authenticate(user=user)

    def test_anonymous_customer_and_staff_without_permission_are_denied(self):
        urls = (
            "/api/v1/admin/catalog/collections/",
            "/api/v1/admin/catalog/attributes/",
            f"/api/v1/admin/catalog/categories/{self.category.pk}/attributes/",
        )
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
        self.auth(self.customer)
        self.assertEqual(self.client.get(urls[0]).status_code, 403)
        self.auth(self.staff)
        self.assertEqual(self.client.get(urls[0]).status_code, 403)

    def test_collection_list_search_filter_create_and_patch(self):
        self.grant("view_collection", "add_collection", "change_collection")
        self.auth(self.staff)
        response = self.client.get("/api/v1/admin/catalog/collections/?search=spring")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

        response = self.client.post(
            "/api/v1/admin/catalog/collections/",
            {"name": "تابستان", "slug": "summer", "description": "تابستانی"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        collection_id = response.data["id"]

        response = self.client.patch(
            f"/api/v1/admin/catalog/collections/{collection_id}/",
            {"description": "کالکشن تابستان"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["description"], "کالکشن تابستان")

    def test_collection_membership_add_reorder_and_remove_never_deletes_product(self):
        self.grant(
            "view_collection", "add_productcollection",
            "change_productcollection", "delete_productcollection",
        )
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/collections/{self.collection.pk}/products/"
        response = self.client.post(
            url, {"product_id": str(self.product.pk), "position": 5}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(ProductCollection.objects.count(), 1)

        response = self.client.patch(
            f"{url}{self.product.pk}/", {"position": 2}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["position"], 2)

        response = self.client.delete(f"{url}{self.product.pk}/")
        self.assertEqual(response.status_code, 204)
        self.product.refresh_from_db()
        self.assertTrue(self.product.is_active)
        self.assertTrue(self.product.categories.filter(pk=self.category.pk).exists())

    def test_collection_deactivation_requires_change_permission(self):
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/collections/{self.collection.pk}/deactivate/"
        self.assertEqual(self.client.post(url).status_code, 403)
        self.collection.refresh_from_db()
        self.assertTrue(self.collection.is_active)
        self.grant("change_collection")
        self.assertEqual(self.client.post(url).status_code, 200)
        self.collection.refresh_from_db()
        self.assertFalse(self.collection.is_active)

    def test_attribute_create_list_patch_and_type_scope_are_protected_when_used(self):
        self.grant("view_attribute", "add_attribute", "change_attribute")
        self.auth(self.staff)
        response = self.client.post(
            "/api/v1/admin/catalog/attributes/",
            {
                "name": "جنس",
                "slug": "material",
                "data_type": "text",
                "scope": "product",
                "is_filterable": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        attribute_id = response.data["id"]
        attribute = Attribute.objects.get(pk=attribute_id)
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        ProductAttributeValue.objects.create(
            product=self.product, attribute=attribute, text_value="کتان"
        )

        response = self.client.patch(
            f"/api/v1/admin/catalog/attributes/{attribute_id}/",
            {"name": "جنس پارچه"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.patch(
            f"/api/v1/admin/catalog/attributes/{attribute_id}/",
            {"data_type": "integer"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        attribute.refresh_from_db()
        self.assertEqual(attribute.data_type, "text")

    def test_attribute_option_lifecycle_and_used_value_is_immutable(self):
        attribute = Attribute.objects.create(
            name="رنگ", slug="color", data_type="option", scope="variant"
        )
        self.grant("view_attributeoption", "add_attributeoption", "change_attributeoption")
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/attributes/{attribute.pk}/options/"
        response = self.client.post(url, {"value": "مشکی", "position": 1}, format="json")
        self.assertEqual(response.status_code, 201)
        option = AttributeOption.objects.get(pk=response.data["id"])
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        from catalog.models import VariantAttributeValue
        VariantAttributeValue.objects.create(
            variant=self.variant, attribute=attribute, option=option
        )

        response = self.client.patch(
            f"{url}{option.pk}/", {"value": "سفید"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.patch(
            f"{url}{option.pk}/", {"position": 3}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(f"{url}{option.pk}/deactivate/")
        self.assertEqual(response.status_code, 200)
        option.refresh_from_db()
        self.assertFalse(option.is_active)

    def test_non_option_attribute_cannot_receive_options(self):
        attribute = Attribute.objects.create(
            name="قد", slug="height", data_type="integer", scope="product"
        )
        self.grant("add_attributeoption")
        self.auth(self.staff)
        response = self.client.post(
            f"/api/v1/admin/catalog/attributes/{attribute.pk}/options/",
            {"value": "بلند"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(AttributeOption.objects.filter(attribute=attribute).exists())

    def test_category_attribute_attach_and_duplicate_validation(self):
        attribute = Attribute.objects.create(
            name="طرح", slug="pattern", data_type="text", scope="product"
        )
        self.grant("view_categoryattribute", "add_categoryattribute")
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/categories/{self.category.pk}/attributes/"
        response = self.client.post(
            url, {"attribute_id": str(attribute.pk), "is_required": True}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(CategoryAttribute.objects.filter(category=self.category).count(), 1)
        response = self.client.post(
            url, {"attribute_id": str(attribute.pk)}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_category_attribute_detach_is_rejected_when_it_is_last_support(self):
        attribute = Attribute.objects.create(
            name="جنس", slug="material-detach", data_type="text", scope="product"
        )
        link = CategoryAttribute.objects.create(
            category=self.category, attribute=attribute
        )
        ProductAttributeValue.objects.create(
            product=self.product, attribute=attribute, text_value="کتان"
        )
        self.grant("delete_categoryattribute")
        self.auth(self.staff)
        url = (
            f"/api/v1/admin/catalog/categories/{self.category.pk}/attributes/"
            f"{attribute.pk}/"
        )
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 400)
        self.assertTrue(CategoryAttribute.objects.filter(pk=link.pk).exists())

    def test_category_attribute_detach_allowed_when_another_product_category_supports_it(self):
        attribute = Attribute.objects.create(
            name="جنس", slug="material-detach-safe", data_type="text", scope="product"
        )
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        CategoryAttribute.objects.create(category=self.other_category, attribute=attribute)
        ProductAttributeValue.objects.create(
            product=self.product, attribute=attribute, text_value="کتان"
        )
        self.product.categories.add(self.other_category)
        self.grant("delete_categoryattribute")
        self.auth(self.staff)
        url = (
            f"/api/v1/admin/catalog/categories/{self.category.pk}/attributes/"
            f"{attribute.pk}/"
        )
        response = self.client.delete(url)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            CategoryAttribute.objects.filter(category=self.category, attribute=attribute).exists()
        )

    def test_product_category_change_cannot_orphan_existing_attribute_values(self):
        attribute = Attribute.objects.create(
            name="جنس", slug="material-category-change", data_type="text", scope="product"
        )
        CategoryAttribute.objects.create(category=self.category, attribute=attribute)
        ProductAttributeValue.objects.create(
            product=self.product, attribute=attribute, text_value="کتان"
        )
        self.grant("change_product")
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/products/{self.product.pk}/"
        response = self.client.patch(
            url, {"categories": [str(self.other_category.pk)]}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.assertTrue(self.product.categories.filter(pk=self.category.pk).exists())

        CategoryAttribute.objects.create(
            category=self.other_category, attribute=attribute
        )
        response = self.client.patch(
            url, {"categories": [str(self.other_category.pk)]}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertTrue(self.product.categories.filter(pk=self.other_category.pk).exists())
