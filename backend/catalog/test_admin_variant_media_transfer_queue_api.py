from datetime import timedelta
from io import BytesIO
import tempfile
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from catalog.models import Category, ProductMedia, ProductPrimaryMedia, ProductVariant, VariantMedia, create_product
from inventory.models import InventoryBalance, InventoryReservation, Warehouse
from orders.models import Order, OrderItem
from payments.models import CardTransferSubmission, Payment
from rest_framework.test import APIClient


User = get_user_model()


def png_upload(name="sample.png"):
    buffer = BytesIO()
    Image.new("RGB", (12, 12), "white").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class AdminVariantMediaAPITests(TestCase):
    def setUp(self):
        self.media_temp = tempfile.TemporaryDirectory()
        self.media_override = override_settings(MEDIA_ROOT=self.media_temp.name)
        self.media_override.enable()
        self.addCleanup(self.media_temp.cleanup)
        self.addCleanup(self.media_override.disable)

        self.client = APIClient()
        self.staff = User.objects.create_user("+989121220001")
        self.staff.is_staff = True
        self.staff.save(update_fields=("is_staff",))
        self.customer = User.objects.create_user("+989121220002")
        self.category = Category.objects.create(name="پوشاک", slug="clothing-part6")
        self.product, self.variant = create_product(
            product_data={
                "name": "مانتو",
                "slug": "mantou-part6",
                "base_price_toman": 900000,
            },
            first_variant_data={"sku": "MANTOU-P6-01"},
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

    def test_variant_list_requires_active_staff_and_exact_view_permission(self):
        url = f"/api/v1/admin/catalog/products/{self.product.pk}/variants/"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.auth(self.customer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.auth(self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.grant("view_productvariant")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["sku"], self.variant.sku)

    def test_variant_create_patch_and_soft_deactivate(self):
        self.grant("view_productvariant", "add_productvariant", "change_productvariant")
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/products/{self.product.pk}/variants/"
        created = self.client.post(
            url,
            {"sku": "MANTOU-P6-02", "name": "رنگ کرم", "price_override_toman": 950000},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        variant_id = created.data["id"]

        patched = self.client.patch(
            f"/api/v1/admin/catalog/variants/{variant_id}/",
            {"name": "رنگ مشکی"},
            format="json",
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data["name"], "رنگ مشکی")
        immutable_sku = self.client.patch(
            f"/api/v1/admin/catalog/variants/{variant_id}/",
            {"sku": "MANTOU-P6-RENAMED"},
            format="json",
        )
        self.assertEqual(immutable_sku.status_code, 400)

        deactivated = self.client.post(f"/api/v1/admin/catalog/variants/{variant_id}/deactivate/")
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(ProductVariant.objects.get(pk=variant_id).is_active)

    def test_last_active_variant_cannot_be_deactivated(self):
        self.grant("change_productvariant")
        self.auth(self.staff)
        response = self.client.post(
            f"/api/v1/admin/catalog/variants/{self.variant.pk}/deactivate/"
        )
        self.assertEqual(response.status_code, 400)
        self.variant.refresh_from_db()
        self.assertTrue(self.variant.is_active)

    def test_duplicate_sku_is_rejected_case_insensitively(self):
        self.grant("add_productvariant")
        self.auth(self.staff)
        response = self.client.post(
            f"/api/v1/admin/catalog/products/{self.product.pk}/variants/",
            {"sku": self.variant.sku.lower()},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_media_upload_requires_permission_and_rejects_non_image_extension(self):
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/products/{self.product.pk}/media/"
        self.assertEqual(
            self.client.post(url, {"image": png_upload("invalid.gif")}, format="multipart").status_code,
            403,
        )
        self.grant("add_productmedia")
        response = self.client.post(
            url, {"image": png_upload("invalid.gif")}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(ProductMedia.objects.count(), 0)

    def test_primary_image_is_unique_across_product_and_variant_media(self):
        self.grant(
            "view_productmedia", "add_productmedia", "change_productmedia",
            "view_variantmedia", "add_variantmedia", "change_variantmedia",
        )
        self.auth(self.staff)

        product_media_url = f"/api/v1/admin/catalog/products/{self.product.pk}/media/"
        product_upload = self.client.post(
            product_media_url, {"image": png_upload("product.png"), "alt_text": "تصویر محصول"},
            format="multipart",
        )
        self.assertEqual(product_upload.status_code, 201)
        product_media = ProductMedia.objects.get(pk=product_upload.data["id"])

        variant_media_url = f"/api/v1/admin/catalog/variants/{self.variant.pk}/media/"
        variant_upload = self.client.post(
            variant_media_url, {"image": png_upload("variant.png"), "alt_text": "تصویر مدل"},
            format="multipart",
        )
        self.assertEqual(variant_upload.status_code, 201)
        variant_media = VariantMedia.objects.get(pk=variant_upload.data["id"])

        selected_product = self.client.post(
            f"{product_media_url}{product_media.pk}/set-primary/"
        )
        self.assertEqual(selected_product.status_code, 200)
        product_media.refresh_from_db()
        self.assertTrue(product_media.is_primary)
        registry = ProductPrimaryMedia.objects.get(product=self.product)
        self.assertEqual(registry.product_media, product_media)
        self.assertIsNone(registry.variant_media)

        selected_variant = self.client.post(
            f"{variant_media_url}{variant_media.pk}/set-primary/"
        )
        self.assertEqual(selected_variant.status_code, 200)
        product_media.refresh_from_db()
        variant_media.refresh_from_db()
        self.assertFalse(product_media.is_primary)
        self.assertTrue(variant_media.is_primary)
        # The database trigger replaces the registry row when the old
        # primary flag is cleared and the new media becomes primary.
        registry = ProductPrimaryMedia.objects.get(product=self.product)
        self.assertIsNone(registry.product_media)
        self.assertEqual(registry.variant_media, variant_media)
        self.assertEqual(
            ProductMedia.objects.filter(product=self.product, is_primary=True).count()
            + VariantMedia.objects.filter(variant__product=self.product, is_primary=True).count(),
            1,
        )

    def test_primary_selection_requires_both_media_change_permissions(self):
        media = ProductMedia.objects.create(
            product=self.product, image=png_upload("existing.png")
        )
        self.grant("change_productmedia")
        self.auth(self.staff)
        response = self.client.post(
            f"/api/v1/admin/catalog/products/{self.product.pk}/media/{media.pk}/set-primary/"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(ProductMedia.objects.get(pk=media.pk).is_primary)

    def test_media_endpoints_are_read_only_except_upload_and_primary_selection(self):
        self.grant("view_productmedia", "add_productmedia")
        self.auth(self.staff)
        url = f"/api/v1/admin/catalog/products/{self.product.pk}/media/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)
        self.assertEqual(self.client.patch(url, {}, format="json").status_code, 405)
        self.assertEqual(self.client.delete(url).status_code, 405)


class AdminCardTransferQueueAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.staff = User.objects.create_user("+989121220011")
        self.staff.is_staff = True
        self.staff.save(update_fields=("is_staff",))
        self.customer = User.objects.create_user("+989121220012")
        self.warehouse = Warehouse.objects.create(code="P6-WH", name="انبار مرکزی")
        self.category = Category.objects.create(name="پوشاک صف", slug="clothing-queue-part6")
        self.product, self.variant = create_product(
            product_data={
                "name": "مانتو صف",
                "slug": "mantou-queue-part6",
                "base_price_toman": 250000,
            },
            first_variant_data={"sku": "MANTOU-QUEUE-P6"},
            categories=[self.category],
        )
        self.order = Order.objects.create(
            order_number=610001,
            customer=self.customer,
            warehouse=self.warehouse,
            payment_method=Order.PaymentMethod.CARD_TO_CARD,
            idempotency_key=uuid.uuid4(),
            request_fingerprint="a" * 64,
            recipient_first_name="سارا",
            recipient_last_name="احمدی",
            province_name="تهران",
            city_name="تهران",
            street="خیابان نمونه",
            plaque="۱",
            postal_code="1234567890",
            subtotal_toman=250000,
            total_toman=250000,
        )
        order_item = OrderItem.objects.create(
            order=self.order,
            product=self.product,
            variant=self.variant,
            product_name_snapshot=self.product.name,
            sku_snapshot=self.variant.sku,
            quantity=1,
            unit_price_toman=250000,
            line_total_toman=250000,
        )
        balance = InventoryBalance.objects.create(
            warehouse=self.warehouse,
            product_variant=self.variant,
            sellable_quantity=1,
        )
        InventoryReservation.objects.create(
            order_item=order_item,
            balance=balance,
            quantity=1,
            expires_at=timezone.now() + timedelta(hours=1),
            idempotency_key=uuid.uuid4(),
        )
        self.payment = Payment.objects.create(
            order=self.order,
            attempt_number=1,
            amount_toman=250000,
            idempotency_key=uuid.uuid4(),
            status=Payment.Status.PENDING_REVIEW,
        )
        self.submission = CardTransferSubmission.objects.create(
            payment=self.payment,
            receipt_image="private/receipt.png",
            source_card_last_four="1234",
            transferred_amount_toman=250000,
            transferred_at=timezone.now(),
            receipt_sha256="b" * 64,
            idempotency_key=uuid.uuid4(),
            submitted_by=self.customer,
        )

    def grant(self):
        permission = Permission.objects.get(
            content_type__app_label="payments",
            codename="view_cardtransfersubmission",
        )
        self.staff.user_permissions.add(permission)
        for cache_name in ("_perm_cache", "_user_perm_cache", "_group_perm_cache"):
            if hasattr(self.staff, cache_name):
                delattr(self.staff, cache_name)

    def test_queue_requires_staff_and_exact_view_permission(self):
        url = "/api/v1/admin/card-transfer-submissions/"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(user=self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.grant()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_queue_filters_pending_approved_rejected_and_order_number(self):
        self.grant()
        self.client.force_authenticate(user=self.staff)
        base = "/api/v1/admin/card-transfer-submissions/"
        pending = self.client.get(base + "?review_status=pending")
        self.assertEqual(pending.status_code, 200)
        self.assertEqual(pending.data["count"], 1)

        approved = self.client.get(base + "?review_status=approved")
        self.assertEqual(approved.data["count"], 0)
        rejected_submission = CardTransferSubmission.objects.create(
            payment=self.payment,
            receipt_image="private/rejected-receipt.png",
            source_card_last_four="9876",
            transferred_amount_toman=250000,
            transferred_at=timezone.now(),
            receipt_sha256="c" * 64,
            idempotency_key=uuid.uuid4(),
            submitted_by=self.customer,
            approved=False,
            reviewed_by=self.staff,
            review_reason="رسید نامعتبر",
            reviewed_at=timezone.now(),
        )
        rejected = self.client.get(base + "?review_status=rejected")
        self.assertEqual(rejected.data["count"], 1)
        by_order = self.client.get(base + "?order_number=610001")
        # The order-number filter returns every matching submission, not one row per order.
        self.assertEqual(by_order.data["count"], 2)
        invalid = self.client.get(base + "?review_status=unknown")
        self.assertEqual(invalid.status_code, 400)
        invalid_order = self.client.get(base + "?order_number=not-a-number")
        self.assertEqual(invalid_order.status_code, 400)

    def test_queue_does_not_disclose_receipt_or_card_transfer_private_fields(self):
        self.grant()
        self.client.force_authenticate(user=self.staff)
        response = self.client.get("/api/v1/admin/card-transfer-submissions/")
        self.assertEqual(response.status_code, 200)
        row = response.data["results"][0]
        for field in (
            "receipt_image", "source_card_last_four", "transferred_amount_toman",
            "transferred_at", "receipt_sha256", "idempotency_key", "submitted_by",
        ):
            self.assertNotIn(field, row)
        self.assertEqual(row["review_status"], "pending")
        self.assertEqual(self.client.post("/api/v1/admin/card-transfer-submissions/", {}, format="json").status_code, 405)

    def test_payment_detail_exposes_order_method_for_action_gating(self):
        permission = Permission.objects.get(
            content_type__app_label="payments",
            codename="view_payment",
        )
        self.staff.user_permissions.add(permission)
        self.client.force_authenticate(user=self.staff)
        response = self.client.get(f"/api/v1/admin/payments/{self.payment.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["payment_method"], "card_to_card")
        self.assertEqual(response.data["order_status"], "placed")

    def test_queue_date_range_validation(self):
        self.grant()
        self.client.force_authenticate(user=self.staff)
        base = "/api/v1/admin/card-transfer-submissions/"
        self.assertEqual(
            self.client.get(base + "?created_after=not-a-date").status_code, 400
        )
        start = (timezone.now() + timedelta(days=2)).isoformat()
        end = timezone.now().isoformat()
        self.assertEqual(
            self.client.get(base + f"?created_after={start}&created_before={end}").status_code,
            400,
        )
