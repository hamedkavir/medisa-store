import uuid
from datetime import timedelta
from hashlib import sha256
from io import BytesIO
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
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
from orders.serializers import OrderSerializer
from orders.services import cancel_order, create_checkout_order
from payments.gateways import DefiniteGatewayInitiationFailure, GatewayInitiationInProgress, GatewayInitiationUnknown, GatewayUnavailable, VerifiedCallback
from payments.models import Payment, PaymentEvent
from payments.services import (
    confirm_cod_order,
    create_payment_retry,
    initiate_online_payment,
    mark_abandoned_payment_initiations,
    process_gateway_callback,
    record_cod_collection,
    resolve_ambiguous_payment_without_transaction,
    review_card_transfer,
    safe_payment_redirect_url,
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
        with self.assertRaises(ValidationError):
            create_payment_retry(order_id=order.pk, customer=self.customer, idempotency_key=uuid.uuid4())

    def test_online_gateway_timeout_is_ambiguous_and_never_reinitiated(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class TimeoutGateway:
            def start_payment(self, **kwargs):
                raise TimeoutError("provider timeout")

        with patch("payments.services.get_gateway", return_value=TimeoutGateway()):
            with self.assertRaises(GatewayInitiationUnknown):
                initiate_online_payment(payment.pk)

        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATION_UNKNOWN)
        self.assertEqual(payment.redirect_url, "")
        self.assertFalse(OrderSerializer(order).data["payments"][0]["can_retry"])

        with patch("payments.services.get_gateway") as gateway_factory:
            with self.assertRaises(GatewayInitiationUnknown):
                create_payment_retry(order_id=order.pk, customer=self.customer, idempotency_key=uuid.uuid4())

        gateway_factory.assert_not_called()
        self.assertEqual(Payment.objects.filter(order=order).count(), 1)
        self.assertEqual(Payment.objects.get(pk=payment.pk).status, Payment.Status.INITIATION_UNKNOWN)

    def test_concurrent_payment_initiations_call_provider_once(self):
        self.add_line()
        _, payment, _ = self.checkout()
        entered = Event()
        release = Event()

        class BlockingGateway:
            calls = 0

            def start_payment(self, **kwargs):
                self.calls += 1
                entered.set()
                if not release.wait(timeout=10):
                    raise TimeoutError("test timeout")
                return {"gateway": "fake", "redirect_url": "https://pay.example/concurrent", "transaction_id": "tx-concurrent"}

        gateway = BlockingGateway()
        def start_first():
            close_old_connections()
            try:
                return initiate_online_payment(payment.pk)
            finally:
                close_old_connections()

        with patch("payments.services.get_gateway", return_value=gateway):
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(start_first)
                self.assertTrue(entered.wait(timeout=10))
                with self.assertRaises(GatewayInitiationInProgress):
                    initiate_online_payment(payment.pk)
                release.set()
                self.assertEqual(first.result(timeout=15).status, Payment.Status.INITIATED)

        self.assertEqual(gateway.calls, 1)

    def test_late_valid_initiation_after_unknown_sets_initiated_once(self):
        self.add_line()
        order, payment, _ = self.checkout()
        entered = Event()
        release = Event()

        class BlockingGateway:
            calls = 0

            def start_payment(self, **kwargs):
                self.calls += 1
                entered.set()
                if not release.wait(timeout=10):
                    raise TimeoutError("test timeout")
                return {
                    "gateway": "fake",
                    "redirect_url": "https://pay.example/recovered",
                    "transaction_id": "tx-recovered",
                }

        gateway = BlockingGateway()

        def start_payment():
            close_old_connections()
            try:
                return initiate_online_payment(payment.pk)
            finally:
                close_old_connections()

        with patch("payments.services.get_gateway", return_value=gateway):
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(start_payment)
                self.assertTrue(entered.wait(timeout=10))
                Payment.objects.filter(pk=payment.pk).update(status=Payment.Status.INITIATION_UNKNOWN)
                release.set()
                recovered = future.result(timeout=15)

        order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(gateway.calls, 1)
        self.assertEqual(recovered.status, Payment.Status.INITIATED)
        self.assertEqual(payment.status, Payment.Status.INITIATED)
        self.assertEqual(payment.gateway_transaction_id, "tx-recovered")
        self.assertEqual(payment.redirect_url, "https://pay.example/recovered")
        self.assertEqual(order.status, Order.Status.PLACED)
        self.assertTrue(
            payment.events.filter(
                event_type=PaymentEvent.EventType.INITIATED,
                provider_transaction_id="tx-recovered",
            ).exists()
        )

    def test_verified_callback_resolves_ambiguous_payment(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                raise TimeoutError("response lost")

            def verify_callback(self, payload):
                return VerifiedCallback(str(payment.pk), "evt-ambiguous", "tx-known", payment.amount_toman, True)

        with patch("payments.services.get_gateway", return_value=Gateway()):
            with self.assertRaises(GatewayInitiationUnknown):
                initiate_online_payment(payment.pk)
            recovered, changed = process_gateway_callback({"verified-by-adapter": True})

        order.refresh_from_db()
        self.assertTrue(changed)
        self.assertEqual(recovered.status, Payment.Status.SUCCEEDED)
        self.assertEqual(order.status, Order.Status.CONFIRMED)

    def test_verified_callback_during_initiation_confirms_order_once(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                process_gateway_callback({"opaque": "callback-during-init"})
                return {
                    "gateway": "fake",
                    "redirect_url": "https://pay.example/during-init",
                    "transaction_id": "tx-during-init",
                }

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(payment.pk),
                    event_id="evt-during-init",
                    transaction_id="tx-during-init",
                    amount_toman=payment.amount_toman,
                    succeeded=True,
                )

        with patch("payments.services.get_gateway", return_value=Gateway()):
            result = initiate_online_payment(payment.pk)

        order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(result.status, Payment.Status.SUCCEEDED)
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        self.assertEqual(order.items.get().reservation.status, InventoryReservation.Status.SECURED)
        self.assertEqual(payment.events.filter(event_type=PaymentEvent.EventType.SUCCEEDED).count(), 1)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.CALLBACK, provider_event_id="evt-during-init", outcome="succeeded").exists())

    def test_definite_pre_submission_failure_returns_to_pending_safely(self):
        self.add_line()
        _, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                raise DefiniteGatewayInitiationFailure("connection rejected before send")

        with patch("payments.services.get_gateway", return_value=Gateway()):
            with self.assertRaises(GatewayUnavailable):
                initiate_online_payment(payment.pk)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.events.filter(outcome="pre_submission_failure").count(), 1)

    def test_unverified_callback_cannot_resolve_unknown_payment(self):
        self.add_line()
        _, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                raise TimeoutError("response lost")

            def verify_callback(self, payload):
                raise ValidationError("invalid provider signature")

        with patch("payments.services.get_gateway", return_value=Gateway()):
            with self.assertRaises(GatewayInitiationUnknown):
                initiate_online_payment(payment.pk)
            with self.assertRaises(ValidationError):
                process_gateway_callback({"untrusted": True})
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATION_UNKNOWN)

    def test_abandoned_claim_becomes_unknown_and_staff_reconciliation_is_audited(self):
        self.add_line()
        _, payment, _ = self.checkout()
        payment.status = Payment.Status.INITIATING
        payment.initiation_started_at = timezone.now() - timedelta(minutes=3)
        payment.save(update_fields=("status", "initiation_started_at", "updated_at"))
        with self.assertRaises(GatewayInitiationUnknown):
            initiate_online_payment(payment.pk)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATION_UNKNOWN)

        staff = get_user_model().objects.create_user(phone_number="+989121234571", is_staff=True, is_active=True)
        staff.user_permissions.add(Permission.objects.get(codename="reconcile_ambiguous_payment", content_type__app_label="payments"))
        resolved, changed = resolve_ambiguous_payment_without_transaction(
            payment_id=payment.pk,
            actor=staff,
            reason="بررسی پنل پذیرنده",
            evidence_reference="SUPPORT-CASE-123",
        )
        self.assertTrue(changed)
        self.assertEqual(resolved.status, Payment.Status.FAILED)
        event = payment.events.get(event_type=PaymentEvent.EventType.MANUAL_RECONCILIATION)
        self.assertEqual(event.outcome, "external_evidence")
        self.assertEqual(event.evidence_reference, "SUPPORT-CASE-123")
        self.assertEqual(event.actor_id, staff.pk)
        self.assertIsNotNone(event.created_at)

    def test_expiry_worker_marks_abandoned_payment_claim_unknown(self):
        self.add_line()
        _, payment, _ = self.checkout()
        started_at = timezone.now() - timedelta(minutes=3)
        Payment.objects.filter(pk=payment.pk).update(status=Payment.Status.INITIATING, initiation_started_at=started_at)
        marked = mark_abandoned_payment_initiations(now=timezone.now())
        payment.refresh_from_db()
        self.assertEqual(marked, 1)
        self.assertEqual(payment.status, Payment.Status.INITIATION_UNKNOWN)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.INITIATION_UNKNOWN, outcome="abandoned_claim").exists())

    def test_postgres_payment_trigger_rejects_unsafe_transition(self):
        self.add_line()
        _, payment, _ = self.checkout()
        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                Payment.objects.filter(pk=payment.pk).update(status=Payment.Status.SUCCEEDED)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)

    def test_online_retry_does_not_restart_valid_redirect_or_successful_payment(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            calls = 0

            def start_payment(self, **kwargs):
                self.calls += 1
                return {"gateway": "fake", "redirect_url": "https://pay.example/ready", "transaction_id": "tx-ready"}

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(payment.pk), event_id="evt-ready", transaction_id="tx-ready",
                    amount_toman=payment.amount_toman, succeeded=True,
                )

        gateway = Gateway()
        with patch("payments.services.get_gateway", return_value=gateway):
            initiate_online_payment(payment.pk)
            retry = create_payment_retry(order_id=order.pk, customer=self.customer, idempotency_key=uuid.uuid4())
            self.assertEqual(retry.pk, payment.pk)
            self.assertEqual(initiate_online_payment(payment.pk).redirect_url, "https://pay.example/ready")
            self.assertEqual(gateway.calls, 1)
            process_gateway_callback({"opaque": "provider-data"})

        self.assertEqual(Payment.objects.filter(order=order).count(), 1)
        self.assertFalse(OrderSerializer(order).data["payments"][0]["can_retry"])
        with self.assertRaises(ValidationError):
            create_payment_retry(order_id=order.pk, customer=self.customer, idempotency_key=uuid.uuid4())

    def test_terminal_payment_retry_key_does_not_create_another_attempt(self):
        self.add_line()
        order, first_payment, _ = self.checkout()

        class FailedGateway:
            def __init__(self, payment, suffix):
                self.payment = payment
                self.suffix = suffix

            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": f"https://pay.example/{self.suffix}", "transaction_id": f"tx-{self.suffix}"}

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(self.payment.pk), event_id=f"evt-{self.suffix}",
                    transaction_id=f"tx-{self.suffix}", amount_toman=self.payment.amount_toman,
                    succeeded=False,
                )

        with patch("payments.services.get_gateway", return_value=FailedGateway(first_payment, "first")):
            initiate_online_payment(first_payment.pk)
            process_gateway_callback({"opaque": "first"})

        retry_key = uuid.uuid4()
        second_payment = create_payment_retry(order_id=order.pk, customer=self.customer, idempotency_key=retry_key)
        with patch("payments.services.get_gateway", return_value=FailedGateway(second_payment, "second")):
            initiate_online_payment(second_payment.pk)
            process_gateway_callback({"opaque": "second"})

        repeated = create_payment_retry(order_id=order.pk, customer=self.customer, idempotency_key=retry_key)
        self.assertEqual(repeated.pk, second_payment.pk)
        with patch("payments.services.get_gateway") as gateway_factory:
            with self.assertRaises(ValidationError):
                initiate_online_payment(repeated.pk)
        gateway_factory.assert_not_called()
        self.assertEqual(Payment.objects.filter(order=order).count(), 2)

    def test_late_success_callback_after_reservation_expiry_requires_refund(self):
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
            duplicate, changed_duplicate = process_gateway_callback({"opaque": "provider-data"})

        order.refresh_from_db()
        reservation = order.items.get().reservation
        reservation.refresh_from_db()
        self.assertFalse(changed)
        self.assertFalse(changed_duplicate)
        self.assertEqual(duplicate.pk, payment.pk)
        self.assertEqual(late.status, Payment.Status.SUCCEEDED)
        self.assertEqual(late.gateway_transaction_id, "tx-late")
        self.assertEqual(late.redirect_url, "")
        self.assertIsNotNone(late.verified_at)
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(reservation.status, InventoryReservation.Status.EXPIRED)
        self.assertEqual(payment.events.filter(event_type=PaymentEvent.EventType.REFUND_REQUIRED).count(), 1)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.CALLBACK, provider_event_id="evt-late", outcome="verified_after_cancel").exists())
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.REFUND_REQUIRED, outcome="verified_after_cancel").exists())

    def test_gateway_unavailable_before_submission_returns_to_pending_with_audit(self):
        self.add_line()
        _, payment, _ = self.checkout()

        with patch("payments.services.get_gateway", side_effect=GatewayUnavailable("no adapter")):
            with self.assertRaises(GatewayUnavailable):
                initiate_online_payment(payment.pk)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.PENDING)
        self.assertEqual(payment.events.filter(event_type=PaymentEvent.EventType.INITIATION_STARTED).count(), 1)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.INITIATION_ABORTED, outcome="adapter_unavailable").exists())

    def test_invalid_provider_response_is_ambiguous_and_preserves_transaction_evidence(self):
        self.add_line()
        _, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "transaction_id": "tx-invalid"}

        with patch("payments.services.get_gateway", return_value=Gateway()):
            with self.assertRaises(GatewayInitiationUnknown):
                initiate_online_payment(payment.pk)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATION_UNKNOWN)
        self.assertEqual(payment.gateway_transaction_id, "")
        event = payment.events.get(event_type=PaymentEvent.EventType.INITIATION_UNKNOWN, outcome="ambiguous_response")
        self.assertEqual(event.provider_transaction_id, "tx-invalid")

    def test_late_successful_initiation_after_cancellation_is_audited_without_reactivation(self):
        self.add_line()
        order, payment, _ = self.checkout()
        reservation = order.items.get().reservation
        customer = self.customer

        class Gateway:
            def start_payment(self, **kwargs):
                cancel_order(order_id=order.pk, actor=customer, reason="لغو هم‌زمان")
                return {"gateway": "fake", "redirect_url": "https://pay.example/late-cancel", "transaction_id": "tx-cancel"}

        with patch("payments.services.get_gateway", return_value=Gateway()):
            late = initiate_online_payment(payment.pk)
        order.refresh_from_db()
        payment.refresh_from_db()
        reservation.refresh_from_db()
        self.assertEqual(late.status, Payment.Status.CANCELLED)
        self.assertEqual(payment.status, Payment.Status.CANCELLED)
        self.assertEqual(payment.gateway_transaction_id, "tx-cancel")
        self.assertEqual(payment.redirect_url, "")
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(reservation.status, InventoryReservation.Status.RELEASED)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.INITIATION_LATE_RESPONSE, provider_transaction_id="tx-cancel", outcome="late_response").exists())

    def test_conflicting_initiation_transaction_is_not_overwritten(self):
        self.add_line()
        _, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                Payment.objects.filter(pk=payment.pk).update(gateway_transaction_id="tx-existing")
                return {"gateway": "fake", "redirect_url": "https://pay.example/conflict", "transaction_id": "tx-new"}

        with patch("payments.services.get_gateway", return_value=Gateway()):
            with self.assertRaises(GatewayInitiationUnknown):
                initiate_online_payment(payment.pk)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATION_UNKNOWN)
        self.assertEqual(payment.gateway_transaction_id, "tx-existing")
        self.assertEqual(payment.redirect_url, "")
        event = payment.events.get(event_type=PaymentEvent.EventType.INITIATION_LATE_RESPONSE, outcome="transaction_conflict")
        self.assertEqual(event.provider_transaction_id, "tx-new")

    def test_successful_callback_after_cancellation_sets_payment_succeeded_and_refunds_once(self):
        self.add_line()
        order, payment, _ = self.checkout()
        reservation = order.items.get().reservation

        class Gateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": "https://pay.example/cancel-callback", "transaction_id": "tx-cancel-callback"}

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(payment.pk),
                    event_id="evt-cancel-callback",
                    transaction_id="tx-cancel-callback",
                    amount_toman=payment.amount_toman,
                    succeeded=True,
                    reference="ref-cancel",
                )

        with patch("payments.services.get_gateway", return_value=Gateway()):
            initiate_online_payment(payment.pk)
            cancel_order(order_id=order.pk, actor=self.customer, reason="لغو سفارش")
            paid, changed = process_gateway_callback({"opaque": "provider"})
            duplicate, changed_duplicate = process_gateway_callback({"opaque": "provider"})

        order.refresh_from_db()
        payment.refresh_from_db()
        reservation.refresh_from_db()
        self.assertFalse(changed)
        self.assertFalse(changed_duplicate)
        self.assertEqual(duplicate.pk, payment.pk)
        self.assertEqual(payment.status, Payment.Status.SUCCEEDED)
        self.assertEqual(payment.gateway_transaction_id, "tx-cancel-callback")
        self.assertEqual(payment.redirect_url, "")
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(reservation.status, InventoryReservation.Status.RELEASED)
        self.assertEqual(payment.events.filter(event_type=PaymentEvent.EventType.REFUND_REQUIRED).count(), 1)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.CALLBACK, provider_event_id="evt-cancel-callback", outcome="verified_after_cancel").exists())

    def test_failed_callback_after_cancellation_is_audited(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": "https://pay.example/cancel-fail", "transaction_id": "tx-cancel-fail"}

            def verify_callback(self, payload):
                return VerifiedCallback(
                    payment_id=str(payment.pk),
                    event_id="evt-cancel-fail",
                    transaction_id="tx-cancel-fail",
                    amount_toman=payment.amount_toman,
                    succeeded=False,
                )

        with patch("payments.services.get_gateway", return_value=Gateway()):
            initiate_online_payment(payment.pk)
            cancel_order(order_id=order.pk, actor=self.customer, reason="لغو سفارش")
            failed, changed = process_gateway_callback({"opaque": "provider"})

        order.refresh_from_db()
        payment.refresh_from_db()
        self.assertFalse(changed)
        self.assertEqual(payment.status, Payment.Status.CANCELLED)
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertTrue(payment.events.filter(event_type=PaymentEvent.EventType.CALLBACK, provider_event_id="evt-cancel-fail", outcome="failed_after_terminal").exists())

    def test_callback_rejects_amount_and_transaction_mismatch(self):
        self.add_line()
        _, payment, _ = self.checkout()

        class InitGateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": "https://pay.example/mismatch", "transaction_id": "tx-mismatch"}

        with patch("payments.services.get_gateway", return_value=InitGateway()):
            initiate_online_payment(payment.pk)

        class BadAmountGateway:
            def verify_callback(self, payload):
                return VerifiedCallback(str(payment.pk), "evt-bad-amount", "tx-mismatch", payment.amount_toman + 1, True)

        with patch("payments.services.get_gateway", return_value=BadAmountGateway()):
            with self.assertRaises(ValidationError):
                process_gateway_callback({})
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.INITIATED)
        self.assertFalse(payment.events.filter(provider_event_id="evt-bad-amount").exists())

        class BadTransactionGateway:
            def verify_callback(self, payload):
                return VerifiedCallback(str(payment.pk), "evt-bad-transaction", "tx-other", payment.amount_toman, True)

        with patch("payments.services.get_gateway", return_value=BadTransactionGateway()):
            with self.assertRaises(ValidationError):
                process_gateway_callback({})
        payment.refresh_from_db()
        self.assertEqual(payment.gateway_transaction_id, "tx-mismatch")

    def test_manual_reconciliation_requires_evidence_and_is_idempotent(self):
        self.add_line()
        _, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                raise TimeoutError("lost")

        with patch("payments.services.get_gateway", return_value=Gateway()):
            with self.assertRaises(GatewayInitiationUnknown):
                initiate_online_payment(payment.pk)

        staff = get_user_model().objects.create_user(phone_number="+989121234572", is_staff=True, is_active=True)
        staff.user_permissions.add(Permission.objects.get(codename="reconcile_ambiguous_payment", content_type__app_label="payments"))
        with self.assertRaises(ValidationError):
            resolve_ambiguous_payment_without_transaction(payment_id=payment.pk, actor=staff, reason="", evidence_reference="CASE-1")
        with self.assertRaises(ValidationError):
            resolve_ambiguous_payment_without_transaction(payment_id=payment.pk, actor=staff, reason="reason", evidence_reference="")
        resolved, changed = resolve_ambiguous_payment_without_transaction(
            payment_id=payment.pk,
            actor=staff,
            reason="بررسی پنل پذیرنده",
            evidence_reference="CASE-1",
        )
        duplicate, changed_duplicate = resolve_ambiguous_payment_without_transaction(
            payment_id=payment.pk,
            actor=staff,
            reason="بررسی پنل پذیرنده",
            evidence_reference="CASE-1",
        )
        self.assertTrue(changed)
        self.assertFalse(changed_duplicate)
        self.assertEqual(duplicate.pk, payment.pk)
        self.assertEqual(resolved.status, Payment.Status.FAILED)
        events = payment.events.filter(event_type=PaymentEvent.EventType.MANUAL_RECONCILIATION)
        self.assertEqual(events.count(), 1)
        event = events.get()
        self.assertEqual(event.outcome, "external_evidence")
        self.assertEqual(event.evidence_reference, "CASE-1")
        self.assertEqual(event.actor_id, staff.pk)
        self.assertIsNotNone(event.created_at)

    def test_manual_reconciliation_rejects_unauthorized_wrong_state_and_existing_transaction(self):
        self.add_line()
        _, payment, _ = self.checkout()
        staff = get_user_model().objects.create_user(phone_number="+989121234573", is_staff=True, is_active=True)
        with self.assertRaises(ValidationError):
            resolve_ambiguous_payment_without_transaction(payment_id=payment.pk, actor=staff, reason="reason", evidence_reference="CASE-2")

        staff.user_permissions.add(Permission.objects.get(codename="reconcile_ambiguous_payment", content_type__app_label="payments"))
        with self.assertRaises(ValidationError):
            resolve_ambiguous_payment_without_transaction(payment_id=payment.pk, actor=staff, reason="reason", evidence_reference="CASE-2")

        Payment.objects.filter(pk=payment.pk).update(status=Payment.Status.INITIATING)
        Payment.objects.filter(pk=payment.pk).update(
            status=Payment.Status.INITIATION_UNKNOWN,
            gateway_transaction_id="tx-existing",
        )
        with self.assertRaises(ValidationError):
            resolve_ambiguous_payment_without_transaction(payment_id=payment.pk, actor=staff, reason="reason", evidence_reference="CASE-2")

    def test_safe_redirect_url_only_for_initiated_placed_order(self):
        self.add_line()
        order, payment, _ = self.checkout()

        class Gateway:
            def start_payment(self, **kwargs):
                return {"gateway": "fake", "redirect_url": "https://pay.example/safe", "transaction_id": "tx-safe"}

        with patch("payments.services.get_gateway", return_value=Gateway()):
            initiate_online_payment(payment.pk)
        order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(safe_payment_redirect_url(order, payment), "https://pay.example/safe")

        Payment.objects.filter(pk=payment.pk).update(redirect_url="http://pay.example/insecure")
        payment.refresh_from_db()
        self.assertEqual(safe_payment_redirect_url(order, payment), "")

        Payment.objects.filter(pk=payment.pk).update(
            redirect_url="https://pay.example/safe",
            status=Payment.Status.FAILED,
        )
        payment.refresh_from_db()
        self.assertEqual(safe_payment_redirect_url(order, payment), "")

        cancel_order(order_id=order.pk, actor=self.customer, reason="لغو")
        order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(safe_payment_redirect_url(order, payment), "")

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

    def test_staff_cannot_review_own_card_transfer_receipts_after_customer_promotion(self):
        submissions = []
        reservations = []
        buffer = BytesIO()
        Image.new("RGB", (8, 8), "white").save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        with tempfile.TemporaryDirectory() as media_root, override_settings(PRIVATE_MEDIA_ROOT=media_root):
            for index in range(2):
                self.add_line()
                order, payment, _ = self.checkout(method=Order.PaymentMethod.CARD_TO_CARD)
                reservation = order.items.get().reservation
                reservations.append((reservation.pk, reservation.status, reservation.expires_at))
                receipt = SimpleUploadedFile(
                    f"own-receipt-{index}.png", image_bytes, content_type="image/png"
                )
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
                submissions.append((order.pk, payment.pk, submission.pk))

            # This is the important lifecycle: the account placed the orders
            # as a customer and was promoted to staff afterwards.
            self.customer.is_staff = True
            self.customer.user_permissions.add(
                Permission.objects.get(
                    codename="review_cardtransfersubmission",
                    content_type__app_label="payments",
                )
            )
            self.customer.save(update_fields=("is_staff",))

            for (order_id, payment_id, submission_id), approve in zip(submissions, (True, False)):
                with self.assertRaises(ValidationError):
                    review_card_transfer(
                        submission_id=submission_id,
                        actor=self.customer,
                        approve=approve,
                        reason="بررسی آزمایشی",
                    )

                order = Order.objects.get(pk=order_id)
                payment = Payment.objects.get(pk=payment_id)
                submission = __import__(
                    "payments.models", fromlist=["CardTransferSubmission"]
                ).CardTransferSubmission.objects.get(pk=submission_id)
                self.assertEqual(order.status, Order.Status.PLACED)
                self.assertEqual(payment.status, Payment.Status.PENDING_REVIEW)
                self.assertIsNone(submission.approved)
                self.assertIsNone(submission.reviewed_at)
                self.assertIsNone(submission.reviewed_by_id)

        for reservation_id, original_status, original_expiry in reservations:
            reservation = InventoryReservation.objects.get(pk=reservation_id)
            self.assertEqual(reservation.status, original_status)
            self.assertEqual(reservation.expires_at, original_expiry)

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
