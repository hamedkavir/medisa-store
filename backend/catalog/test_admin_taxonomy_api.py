from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase

from catalog.models import Brand, Category, create_product
from rest_framework.test import APIClient


class AdminCategoryBrandAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()
        self.staff = User.objects.create_user("09121112001")
        self.staff.is_staff = True
        self.staff.save(update_fields=("is_staff",))
        self.customer = User.objects.create_user("09121112002")
        self.parent = Category.objects.create(name="پوشاک", slug="clothing")
        self.child = Category.objects.create(
            name="مانتو", slug="mantou", parent=self.parent
        )

    def grant(self, user, codename):
        permission = Permission.objects.get(
            content_type__app_label="catalog",
            codename=codename,
        )
        user.user_permissions.add(permission)

        for cache_name in (
            "_perm_cache",
            "_user_perm_cache",
            "_group_perm_cache",
        ):
            if hasattr(user, cache_name):
                delattr(user, cache_name)
    
    def authenticate(self, user=None):
        self.client.force_authenticate(user=user)

    def test_anonymous_and_customer_cannot_access_admin_taxonomy(self):
        response = self.client.get("/api/v1/admin/catalog/categories/")
        self.assertEqual(response.status_code, 403)

        self.authenticate(self.customer)
        response = self.client.get("/api/v1/admin/catalog/brands/")
        self.assertEqual(response.status_code, 403)

    def test_staff_without_exact_permission_is_denied(self):
        self.authenticate(self.staff)
        for url in (
            "/api/v1/admin/catalog/categories/",
            "/api/v1/admin/catalog/brands/",
        ):
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_category_list_search_parent_and_active_filters(self):
        inactive = Category.objects.create(
            name="کفش", slug="shoes", is_active=False
        )
        self.grant(self.staff, "view_category")
        self.authenticate(self.staff)

        response = self.client.get("/api/v1/admin/catalog/categories/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)

        response = self.client.get(
            "/api/v1/admin/catalog/categories/?search=مان"
        )
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(self.child.pk))

        response = self.client.get(
            f"/api/v1/admin/catalog/categories/?parent={self.parent.pk}"
        )
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(self.child.pk))

        response = self.client.get(
            "/api/v1/admin/catalog/categories/?parent=root&is_active=false"
        )
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], str(inactive.pk))

    def test_category_create_requires_add_permission(self):
        self.authenticate(self.staff)
        payload = {"name": "کیف", "slug": "bags"}
        response = self.client.post(
            "/api/v1/admin/catalog/categories/", payload, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Category.objects.filter(slug="bags").exists())

        self.grant(self.staff, "add_category")
        response = self.client.post(
            "/api/v1/admin/catalog/categories/",
            {**payload, "parent": str(self.parent.pk)},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            Category.objects.get(slug="bags").parent_id, self.parent.pk
        )

    def test_category_patch_and_cycle_validation(self):
        self.grant(self.staff, "change_category")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/categories/{self.child.pk}/",
            {"name": "مانتو زنانه", "position": 4},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.child.refresh_from_db()
        self.assertEqual(self.child.name, "مانتو زنانه")
        self.assertEqual(self.child.position, 4)

        response = self.client.patch(
            f"/api/v1/admin/catalog/categories/{self.parent.pk}/",
            {"parent": str(self.child.pk)},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.parent.refresh_from_db()
        self.assertIsNone(self.parent.parent_id)

    def test_category_deactivation_does_not_change_children(self):
        self.grant(self.staff, "change_category")
        self.authenticate(self.staff)

        response = self.client.post(
            f"/api/v1/admin/catalog/categories/{self.parent.pk}/deactivate/"
        )
        self.assertEqual(response.status_code, 200)
        self.parent.refresh_from_db()
        self.child.refresh_from_db()
        self.assertFalse(self.parent.is_active)
        self.assertTrue(self.child.is_active)

        response = self.client.post(
            f"/api/v1/admin/catalog/categories/{self.parent.pk}/deactivate/"
        )
        self.assertEqual(response.status_code, 200)
        self.child.refresh_from_db()
        self.assertTrue(self.child.is_active)

    def test_category_deactivation_requires_change_permission(self):
        self.authenticate(self.staff)
        response = self.client.post(
            f"/api/v1/admin/catalog/categories/{self.parent.pk}/deactivate/"
        )
        self.assertEqual(response.status_code, 403)
        self.parent.refresh_from_db()
        self.assertTrue(self.parent.is_active)

    def test_brand_list_search_and_active_filter(self):
        Brand.objects.create(name="نایک", slug="nike")
        Brand.objects.create(name="آدیداس", slug="adidas", is_active=False)
        self.grant(self.staff, "view_brand")
        self.authenticate(self.staff)

        response = self.client.get(
            "/api/v1/admin/catalog/brands/?search=nike&is_active=true"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["slug"], "nike")

        response = self.client.get(
            "/api/v1/admin/catalog/brands/?is_active=false"
        )
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["slug"], "adidas")

    def test_brand_create_requires_add_permission(self):
        self.authenticate(self.staff)
        payload = {"name": "زارا", "slug": "zara"}
        response = self.client.post(
            "/api/v1/admin/catalog/brands/", payload, format="json"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Brand.objects.filter(slug="zara").exists())

        self.grant(self.staff, "add_brand")
        response = self.client.post(
            "/api/v1/admin/catalog/brands/", payload, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Brand.objects.filter(slug="zara").exists())

    def test_brand_patch_and_case_insensitive_duplicate_validation(self):
        brand = Brand.objects.create(name="زارا", slug="zara")
        Brand.objects.create(name="مانگو", slug="mango")
        self.grant(self.staff, "change_brand")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/brands/{brand.pk}/",
            {"description": "برند پوشاک"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        brand.refresh_from_db()
        self.assertEqual(brand.description, "برند پوشاک")

        response = self.client.patch(
            f"/api/v1/admin/catalog/brands/{brand.pk}/",
            {"name": "مانگو"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_brand_deactivation_preserves_existing_products(self):
        brand = Brand.objects.create(name="زارا", slug="zara")
        product, _variant = create_product(
            product_data={
                "name": "مانتو زارا",
                "slug": "zara-mantou",
                "brand": brand,
                "base_price_toman": 500000,
            },
            first_variant_data={
                "sku": "zara-mantou-default",
            },
            categories=[self.parent],
        )
        self.grant(self.staff, "change_brand")
        self.authenticate(self.staff)

        response = self.client.post(
            f"/api/v1/admin/catalog/brands/{brand.pk}/deactivate/"
        )
        self.assertEqual(response.status_code, 200)
        brand.refresh_from_db()
        product.refresh_from_db()
        self.assertFalse(brand.is_active)
        self.assertEqual(product.brand_id, brand.pk)

    def test_brand_deactivation_requires_change_permission(self):
        brand = Brand.objects.create(name="زارا", slug="zara")
        self.authenticate(self.staff)
        response = self.client.post(
            f"/api/v1/admin/catalog/brands/{brand.pk}/deactivate/"
        )
        self.assertEqual(response.status_code, 403)
        brand.refresh_from_db()
        self.assertTrue(brand.is_active)


    def test_category_patch_rejects_multi_level_parent_cycle(self):
        grandchild = Category.objects.create(
            name="مانتو بلند", slug="long-mantou", parent=self.child
        )
        self.grant(self.staff, "change_category")
        self.authenticate(self.staff)

        response = self.client.patch(
            f"/api/v1/admin/catalog/categories/{self.parent.pk}/",
            {"parent": str(grandchild.pk)},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.parent.refresh_from_db()
        self.assertIsNone(self.parent.parent_id)
        grandchild.refresh_from_db()
        self.assertEqual(grandchild.parent_id, self.child.pk)

    def test_category_and_brand_delete_are_not_allowed(self):
        brand = Brand.objects.create(name="زارا", slug="zara-delete-check")
        for codename in (
            "change_category",
            "delete_category",
            "view_category",
            "change_brand",
            "delete_brand",
            "view_brand",
        ):
            self.grant(self.staff, codename)
        self.authenticate(self.staff)

        for url, record in (
            (f"/api/v1/admin/catalog/categories/{self.child.pk}/", self.child),
            (f"/api/v1/admin/catalog/brands/{brand.pk}/", brand),
        ):
            with self.subTest(url):
                response = self.client.delete(url)
                self.assertEqual(response.status_code, 405)
                record.refresh_from_db()
                self.assertTrue(record.is_active)

    def test_category_and_brand_list_reject_invalid_boolean_filters(self):
        self.grant(self.staff, "view_category")
        self.grant(self.staff, "view_brand")
        self.authenticate(self.staff)

        for url in (
            "/api/v1/admin/catalog/categories/?is_active=maybe",
            "/api/v1/admin/catalog/brands/?is_active=1",
        ):
            with self.subTest(url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 400)
