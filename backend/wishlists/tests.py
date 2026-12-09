from django.contrib.auth import get_user_model
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from catalog.models import Category, create_product
from orders.cart_services import create_guest_cart
from wishlists.models import Wishlist, WishlistItem
from wishlists.services import merge_wishlist


class WishlistApiTests(TransactionTestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="اکسسوری", slug="accessories-wishlist")
        self.product, _ = create_product(product_data={"name": "کیف", "slug": "bag-wishlist", "base_price_toman": 70000, "is_published": True}, categories=[self.category], first_variant_data={"sku": "BAG-WISH"})
        _, self.token = create_guest_cart()
        self.client.credentials(HTTP_X_MEDISA_GUEST_CART=self.token)

    def test_guest_add_is_idempotent_list_and_remove_are_scoped(self):
        first = self.client.post("/api/v1/wishlist/", {"product_id": str(self.product.pk)}, format="json")
        second = self.client.post("/api/v1/wishlist/", {"product_id": str(self.product.pk)}, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(WishlistItem.objects.count(), 1)
        listed = self.client.get("/api/v1/wishlist/")
        self.assertEqual(listed.data["items"][0]["product"]["slug"], self.product.slug)
        self.assertEqual(self.client.delete(f"/api/v1/wishlist/items/{first.data['id']}/").status_code, 204)
        self.assertEqual(WishlistItem.objects.count(), 0)

    def test_guest_wishlist_merges_after_login_without_duplicates(self):
        self.client.post("/api/v1/wishlist/", {"product_id": str(self.product.pk)}, format="json")
        user = get_user_model().objects.create_user(phone_number="+989121234567", is_active=True)
        self.client.force_authenticate(user=user)
        response = self.client.post("/api/v1/wishlist/merge/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        repeated = self.client.post("/api/v1/wishlist/merge/", {}, format="json")
        self.assertEqual(repeated.status_code, 200)
        self.assertEqual(WishlistItem.objects.filter(wishlist__customer=user, product=self.product).count(), 1)
        self.assertFalse(Wishlist.objects.filter(guest_token_hash__isnull=False).exists())

    def test_authenticated_read_with_guest_token_is_transaction_safe(self):
        self.client.post("/api/v1/wishlist/", {"product_id": str(self.product.pk)}, format="json")
        user = get_user_model().objects.create_user(phone_number="+989121234566", is_active=True)
        self.client.force_authenticate(user=user)

        response = self.client.get("/api/v1/wishlist/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["items"][0]["product"]["slug"], self.product.slug)
        self.assertFalse(Wishlist.objects.filter(guest_token_hash__isnull=False).exists())

    def test_concurrent_guest_merges_are_safe_and_do_not_duplicate_items(self):
        self.client.post("/api/v1/wishlist/", {"product_id": str(self.product.pk)}, format="json")
        user = get_user_model().objects.create_user(phone_number="+989121234565", is_active=True)
        barrier = Barrier(2)

        def merge():
            close_old_connections()
            try:
                customer = get_user_model().objects.get(pk=user.pk)
                barrier.wait(timeout=10)
                return merge_wishlist(user=customer, guest_token=self.token).pk
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [future.result(timeout=20) for future in (pool.submit(merge), pool.submit(merge))]

        self.assertEqual(results[0], results[1])
        self.assertEqual(WishlistItem.objects.filter(wishlist__customer=user, product=self.product).count(), 1)
        self.assertFalse(Wishlist.objects.filter(guest_token_hash__isnull=False).exists())

    def test_guest_cannot_remove_another_wishlists_item(self):
        self.client.post("/api/v1/wishlist/", {"product_id": str(self.product.pk)}, format="json")
        item = WishlistItem.objects.get()
        _, other_token = create_guest_cart()
        self.client.credentials(HTTP_X_MEDISA_GUEST_CART=other_token)
        self.assertEqual(self.client.delete(f"/api/v1/wishlist/items/{item.pk}/").status_code, 204)
        self.assertTrue(WishlistItem.objects.filter(pk=item.pk).exists())
