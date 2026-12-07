import uuid
from datetime import timedelta
from hashlib import sha256
from io import BytesIO
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, close_old_connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from addresses.models import CustomerAddress
from catalog.models import Category, ProductVariant, create_product
from inventory.models import InventoryBalance, InventoryReservation, Warehouse
from inventory.reservations import expire_order_if_due
from locations.models import City, Province
from orders.cart_services import add_cart_item, get_customer_cart, set_cart_item_quantity
from orders.models import CartItem, Order
from orders.services import cancel_order, create_checkout_order
from payments.gateways import VerifiedCallback
from payments.models import Payment
from payments.services import (
    confirm_cod_order,
    initiate_online_payment,
    process_gateway_callback,
    record_cod_collection,
    review_card_transfer,
    submit_card_transfer,
)


class CommerceFlowTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        User = get_user_model()
        self.customer = User.objects.create_user(phone_number="+989121234567", is_active=True)
        self.province = Province.objects.create(name="تهران")
        self.city = City.objects.create(name="تهران", province=self.province)
        self.address = CustomerAddress.objects.create(
            user=self.customer,
            recipient_first_name="مینا",
            recipient_last_name="آزمایشی",
            recipient_phone="+989121234567",
            city=self.city,
            postal_code="1234567890",
            street="خیابان نمونه",
            plaque="۱",
        )
        self.category = Category.objects.create(name="شال", slug="scarf")
        self.product, self.variant = create_product(
            product_data={"name": "روسری ابریشم", "slug": "silk-scarf", "base_price_toman": 125000, "is_published": True},
            categories=[self.category],
            first_variant_data={"sku": "SILK-ONE"},
        )
        self.warehouse = Warehouse.objects.create(code="MAIN", name="انبار اصلی", is_default=True)
        self.balance = InventoryBalance.objects.create(
            warehouse=self.warehouse,
            product_variant=self.variant,
            sellable_quantity=8,
        )
        self.cart = get_customer_cart(self.customer)

    def add_line(self, variant=None, quantity=1):
        return add_cart_item(cart_id=self.cart.pk, variant_id=(variant or self.variant).pk, quantity=quantity)

    def checkout(self, method=Order.PaymentMethod.ONLINE, key=None):
        return create_checkout_order(
            customer=self.customer,
            address_id=self.address.pk,
            payment_method=method,
            idempotency_key=key or uuid.uuid4(),
        )

    def test_checkout_uses_server_price_snapshots_and_reserves_without_stock_movement(self):
        self.add_line(quantity=2)
        order, payment, created = self.checkout()
        item = order.items.get()
        reservation = item.reservation

        self.assertTrue(created)
        self.assertEqual(order.total_toman, 250000)
        self.assertEqual(item.unit_price_toman, 125000)
        self.assertEqual(item.product_name_snapshot, "روسری ابریشم")
        self.assertEqual(order.street, "خیابان نمونه")
        self.assertEqual(payment.amount_toman, 250000)
        self.assertEqual(reservation.quantity, 2)
        self.assertAlmostEqual((reservation.expires_at - reservation.created_at).total_seconds(), 15 * 60, delta=1)
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.sellable_quantity, 8)
        self.assertEqual(self.balance.reserved_quantity, 2)
        self.assertFalse(CartItem.objects.filter(cart=self.cart).exists())

    def test_cart_changes_do_not_reserve_inventory_and_checkout_retry_is_idempotent(self):
        self.add_line()
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.reserved_quantity, 0)
        key = uuid.uuid4()
        first, first_payment, created = self.checkout(key=key)
        again, again_payment, created_again = self.checkout(key=key)
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(again.pk, first.pk)
        self.assertEqual(again_payment.pk, first_payment.pk)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(InventoryReservation.objects.count(), 1)

    def test_cart_rejects_quantities_above_current_availability_without_reserving(self):
        self.balance.sellable_quantity = 1
        self.balance.save(update_fields=("sellable_quantity", "updated_at"))
        with self.assertRaises(ValidationError):
            self.add_line(quantity=2)
        self.assertFalse(CartItem.objects.filter(cart=self.cart).exists())
        item = self.add_line(quantity=1)
        with self.assertRaises(ValidationError):
            set_cart_item_quantity(cart_id=self.cart.pk, item_id=item.pk, quantity=2)
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.reserved_quantity, 0)

    def test_reusing_checkout_key_with_a_different_cart_is_rejected(self):
        self.add_line(quantity=1)
        key = uuid.uuid4()
        self.checkout(key=key)
        self.add_line(quantity=2)
        with self.assertRaises(ValidationError):
            self.checkout(key=key)
        self.assertEqual(Order.objects.count(), 1)

    def test_same_warehouse_must_fulfill_every_item_and_failed_checkout_rolls_back(self):
        second = ProductVariant.objects.create(product=self.product, sku="SILK-TWO", price_override_toman=50000)
        other = Warehouse.objects.create(code="SECOND", name="انبار دوم")
        InventoryBalance.objects.create(warehouse=other, product_variant=self.variant, sellable_quantity=0)
        InventoryBalance.objects.create(warehouse=self.warehouse, product_variant=second, sellable_quantity=0)
        InventoryBalance.objects.create(warehouse=other, product_variant=second, sellable_quantity=1)
        self.add_line(self.variant)
        self.add_line(second)

        with self.assertRaises(ValidationError):
            self.checkout()

        self.assertFalse(Order.objects.exists())
        self.assertFalse(InventoryReservation.objects.exists())
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 2)

    def test_concurrent_checkouts_cannot_reserve_the_last_unit_twice(self):
        self.balance.sellable_quantity = 1
        self.balance.save(update_fields=("sellable_quantity", "updated_at"))
        self.add_line()

        second_customer = get_user_model().objects.create_user(phone_number="+989121234570", is_active=True)
        second_address = CustomerAddress.objects.create(
            user=second_customer,
            recipient_first_name="ندا",
            recipient_last_name="آزمایشی",
            city=self.city,
            postal_code="1234567891",
            street="خیابان دوم",
            plaque="۲",
        )
        second_cart = get_customer_cart(second_customer)
        add_cart_item(cart_id=second_cart.pk, variant_id=self.variant.pk, quantity=1)
        barrier = Barrier(2)

        def attempt(customer_id, address_id):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                user = get_user_model().objects.get(pk=customer_id)
                try:
                    create_checkout_order(
                        customer=user,
                        address_id=address_id,
                        payment_method=Order.PaymentMethod.COD,
                        idempotency_key=uuid.uuid4(),
                    )
                    return "success"
                except ValidationError:
                    return "no-stock"
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(attempt, self.customer.pk, self.address.pk),
                pool.submit(attempt, second_customer.pk, second_address.pk),
            ]
            results = [future.result(timeout=20) for future in futures]

        self.assertCountEqual(results, ["success", "no-stock"])
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.reserved_quantity, 1)
        self.assertEqual(InventoryReservation.objects.count(), 1)

    def test_cancellation_and_expiry_release_reservations_once(self):
        self.add_line(quantity=2)
        order, _, _ = self.checkout()
        changed_order, changed = cancel_order(order_id=order.pk, actor=self.customer, reason="لغو مشتری")
        _, changed_again = cancel_order(order_id=order.pk, actor=self.customer, reason="لغو مشتری")
        self.assertTrue(changed)
        self.assertFalse(changed_again)
        self.balance.refresh_from_db()
        self.assertEqual(self.balance.reserved_quantity, 0)

        self.add_line()
        expiring_order, _, _ = self.checkout(method=Order.PaymentMethod.CARD_TO_CARD)
        card_reservation = expiring_order.items.get().reservation
        self.assertAlmostEqual((card_reservation.expires_at - card_reservation.created_at).total_seconds(), 2 * 60 * 60, delta=1)
        expiry = card_reservation.expires_at
        self.assertTrue(expire_order_if_due(expiring_order.pk, now=expiry + timedelta(seconds=1)))
        self.assertFalse(expire_order_if_due(expiring_order.pk, now=expiry + timedelta(seconds=2)))
        expiring_order.refresh_from_db()
        self.assertEqual(expiring_order.status, Order.Status.CANCELLED)

    def test_duplicate_verified_gateway_callback_confirms_order_once(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": "https://pay.example/1", "transaction_id": "tx-1"}

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(payment.pk), event_id="evt-1", transaction_id="tx-1",
                    amount_toman=payment.amount_toman, succeeded=True, reference="ref-1",
                )

        with patch("payments.services.get_gateway", return_value=Gateway()):
            initiate_online_payment(payment.pk)
            paid, changed = process_gateway_callback({"opaque": "provider-data"})
            duplicate, changed_duplicate = process_gateway_callback({"opaque": "provider-data"})

        self.assertEqual(paid.status, Payment.Status.SUCCEEDED)
        self.assertFalse(changed_duplicate)
        self.assertEqual(duplicate.pk, payment.pk)
        self.assertTrue(changed)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(order.items.get().reservation.status, InventoryReservation.Status.SECURED)

    def test_late_success_callback_after_reservation_expiry_is_ignored(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": "https://pay.example/late", "transaction_id": "tx-late"}

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(payment.pk), event_id="evt-late", transaction_id="tx-late",
                    amount_toman=payment.amount_toman, succeeded=True,
                )

        with patch("payments.services.get_gateway", return_value=Gateway()):
            initiate_online_payment(payment.pk)
            expires_at = order.items.get().reservation.expires_at
            expire_order_if_due(order.pk, now=expires_at + timedelta(seconds=1))
            late, changed = process_gateway_callback({"opaque": "provider-data"})

        order.refresh_from_db()
        self.assertFalse(changed)
        self.assertEqual(late.status, Payment.Status.EXPIRED)
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertTrue(payment.events.filter(provider_event_id="evt-late", outcome="late_ignored").exists())

    def test_card_transfer_review_is_audited_private_and_does_not_extend_expiry(self):
        self.add_line()
        order, payment, _ = self.checkout(method=Order.PaymentMethod.CARD_TO_CARD)
        reservation = order.items.get().reservation
        expiry = reservation.expires_at
        buffer = BytesIO()
        Image.new("RGB", (8, 8), "white").save(buffer, format="PNG")
        image_bytes = buffer.getvalue()
        staff = get_user_model().objects.create_user(phone_number="+989121234569", is_staff=True, is_active=True)
        staff.user_permissions.add(Permission.objects.get(codename="review_cardtransfersubmission", content_type__app_label="payments"))

        with tempfile.TemporaryDirectory() as media_root, override_settings(PRIVATE_MEDIA_ROOT=media_root):
            receipt = SimpleUploadedFile("receipt.png", image_bytes, content_type="image/png")
            submission, created = submit_card_transfer(
                order_id=order.pk,
                customer=self.customer,
                image=receipt,
                source_card_last_four="1234",
                amount_toman=payment.amount_toman,
                transferred_at=timezone.now(),
                idempotency_key=uuid.uuid4(),
                receipt_sha256=sha256(image_bytes).hexdigest(),
            )
            self.assertTrue(created)
            with self.assertRaises(ValueError):
                _ = submission.receipt_image.url
            reviewed, changed = review_card_transfer(submission_id=submission.pk, actor=staff, approve=True, reason="رسید معتبر")

        self.assertTrue(changed)
        self.assertTrue(reviewed.approved)
        order.refresh_from_db()
        payment.refresh_from_db()
        reservation.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(reservation.status, InventoryReservation.Status.SECURED)
        self.assertEqual(reservation.expires_at, expiry)

    def test_cod_partial_collections_are_idempotent_and_only_confirmed_order_can_collect(self):
        self.add_line()
        order, payment, _ = self.checkout(method=Order.PaymentMethod.COD)
        reservation = order.items.get().reservation
        self.assertAlmostEqual((reservation.expires_at - reservation.created_at).total_seconds(), 30 * 60, delta=1)
        staff = get_user_model().objects.create_user(phone_number="+989121234568", is_staff=True, is_active=True)
        staff.user_permissions.add(
            Permission.objects.get(codename="confirm_cod_order", content_type__app_label="orders"),
            Permission.objects.get(codename="record_cod_collection", content_type__app_label="payments"),
        )
        with self.assertRaises(ValidationError):
            record_cod_collection(payment_id=payment.pk, actor=staff, amount_toman=50000, collected_at=timezone.now(), idempotency_key=uuid.uuid4())
        confirm_cod_order(order_id=order.pk, actor=staff)
        key = uuid.uuid4()
        collection, created = record_cod_collection(payment_id=payment.pk, actor=staff, amount_toman=50000, collected_at=timezone.now(), idempotency_key=key)
        repeated, repeated_created = record_cod_collection(payment_id=payment.pk, actor=staff, amount_toman=50000, collected_at=collection.collected_at, idempotency_key=key)
        self.assertTrue(created)
        self.assertFalse(repeated_created)
        self.assertEqual(collection.pk, repeated.pk)
        record_cod_collection(payment_id=payment.pk, actor=staff, amount_toman=75000, collected_at=timezone.now(), idempotency_key=uuid.uuid4())
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)

    def test_order_address_and_price_snapshot_is_database_immutable(self):
        self.add_line()
        order, _, _ = self.checkout()
        with self.assertRaises(DatabaseError), transaction.atomic():
            Order.objects.filter(pk=order.pk).update(street="مقدار دستکاری‌شده")

    def test_checkout_api_requires_session_and_csrf(self):
        self.add_line()
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.customer)
        csrf_response = client.get("/api/v1/auth/csrf/")
        token = csrf_response.data["csrfToken"]
        payload = {"address_id": self.address.pk, "payment_method": Order.PaymentMethod.COD}
        key = str(uuid.uuid4())

        rejected = client.post("/api/v1/checkout/", payload, format="json", HTTP_IDEMPOTENCY_KEY=key)
        self.assertEqual(rejected.status_code, 403)
        accepted = client.post(
            "/api/v1/checkout/",
            payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 201)
