import hashlib
import json
import uuid

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from addresses.models import CustomerAddress
from addresses.permissions import is_active_customer
from catalog.models import Product, ProductPrimaryMedia, ProductVariant
from inventory.models import InventoryBalance, InventoryReservationEvent, Warehouse
from inventory.reservations import create_reservation, reservation_expiry
from orders.models import Cart, CartItem, Order, OrderEvent, OrderItem
from payments.models import Payment, PaymentEvent


def _request_fingerprint(*, address_id, payment_method):
    normalized = {
        "address_id": address_id,
        "payment_method": payment_method,
    }
    return hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _cart_fingerprint(lines):
    normalized = sorted((str(line["variant_id"]), int(line["quantity"])) for line in lines)
    return hashlib.sha256(json.dumps(normalized, separators=(",", ":")).encode()).hexdigest()


def _value_snapshot(value):
    if value.option_id:
        return value.option.value
    if value.boolean_value is not None:
        return value.boolean_value
    if value.integer_value is not None:
        return value.integer_value
    if value.decimal_value is not None:
        return str(value.decimal_value)
    return value.text_value


def _product_image(product, variant):
    primary = ProductPrimaryMedia.objects.filter(product=product).select_related("product_media", "variant_media").first()
    if primary:
        media = primary.product_media or primary.variant_media
        if media:
            return media.image.name
    variant_image = variant.media.order_by("position", "created_at").first()
    if variant_image:
        return variant_image.image.name
    product_image = product.media.order_by("position", "created_at").first()
    return product_image.image.name if product_image else ""


def _specifications(product, variant):
    values = {}
    for value in product.attribute_values.select_related("attribute", "option").all():
        values[value.attribute.slug] = _value_snapshot(value)
    for value in variant.attribute_values.select_related("attribute", "option").all():
        values[value.attribute.slug] = _value_snapshot(value)
    return values


def _lock_and_allocate_balances(items):
    warehouses = list(Warehouse.objects.select_for_update().filter(is_active=True).order_by("pk"))
    if not warehouses:
        raise ValidationError("هیچ انبار فعالی برای تأمین سفارش وجود ندارد.")
    variant_ids = sorted(item["variant"].pk for item in items)
    balances = {}
    for warehouse in warehouses:
        for variant_id in variant_ids:
            balance, _ = InventoryBalance.objects.get_or_create(warehouse=warehouse, product_variant_id=variant_id)
            balances[(warehouse.pk, variant_id)] = balance
    locked = {
        (balance.warehouse_id, balance.product_variant_id): balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(warehouse_id__in=[warehouse.pk for warehouse in warehouses], product_variant_id__in=variant_ids)
        .order_by("warehouse_id", "product_variant_id")
    }
    # Prefer the default warehouse, then the configured name order. A single
    # warehouse must satisfy every line; stock is never split across locations.
    candidates = sorted(warehouses, key=lambda warehouse: (not warehouse.is_default, warehouse.name.casefold(), str(warehouse.pk)))
    for warehouse in candidates:
        if all(locked[(warehouse.pk, item["variant"].pk)].available_quantity >= item["quantity"] for item in items):
            return warehouse, locked
    raise ValidationError("یک انبار واحد موجودی کافی برای همه اقلام سفارش ندارد.")


@transaction.atomic
def create_checkout_order(*, customer, address_id, payment_method, idempotency_key):
    if not is_active_customer(customer):
        raise ValidationError("ثبت سفارش فقط برای حساب مشتری فعال مجاز است.")
    if payment_method not in Order.PaymentMethod.values:
        raise ValidationError("روش پرداخت نامعتبر است.")
    if not isinstance(idempotency_key, uuid.UUID):
        raise ValidationError("کلید Idempotency باید UUID معتبر باشد.")
    fingerprint = _request_fingerprint(address_id=address_id, payment_method=payment_method)
    user = get_user_model().objects.select_for_update().filter(pk=customer.pk).first()
    if not is_active_customer(user):
        raise ValidationError("این حساب اجازه ثبت سفارش ندارد.")
    existing = Order.objects.filter(customer=user, idempotency_key=idempotency_key).first()
    if existing:
        if existing.request_fingerprint != fingerprint:
            raise ValidationError("این کلید قبلاً برای درخواست سفارش دیگری استفاده شده است.")
        current_cart = Cart.objects.select_for_update().filter(customer=user).first()
        current_lines = list(current_cart.items.order_by("variant_id").values("variant_id", "quantity")) if current_cart else []
        if current_lines and _cart_fingerprint(current_lines) != existing.cart_fingerprint:
            raise ValidationError("این کلید قبلاً برای سبد دیگری استفاده شده است.")
        return existing, existing.payments.order_by("attempt_number").first(), False

    try:
        address = CustomerAddress.objects.select_for_update().select_related("city__province").get(pk=address_id, user=user)
    except CustomerAddress.DoesNotExist:
        raise ValidationError("نشانی متعلق به این مشتری نیست یا پیدا نشد.") from None

    try:
        cart = Cart.objects.select_for_update().get(customer=user)
    except Cart.DoesNotExist:
        raise ValidationError("سبد سفارش خالی است.") from None
    cart_lines = list(CartItem.objects.select_for_update().filter(cart=cart).order_by("variant_id", "pk"))
    if not cart_lines:
        raise ValidationError("سبد سفارش خالی است.")
    normalized_items = [{"variant_id": line.variant_id, "quantity": line.quantity} for line in cart_lines]
    if len(normalized_items) > 30:
        raise ValidationError("سبد سفارش نمی‌تواند بیش از ۳۰ قلم داشته باشد.")
    seen = {item["variant_id"] for item in normalized_items}

    candidates = list(ProductVariant.objects.filter(pk__in=seen).values_list("product_id", flat=True))
    list(Product.objects.select_for_update().filter(pk__in=set(candidates)).order_by("pk"))
    variants = {
        variant.pk: variant
        for variant in ProductVariant.objects.select_for_update(of=("self",))
        .select_related("product", "product__brand")
        .filter(pk__in=seen, is_active=True, product__is_active=True, product__is_published=True)
        .order_by("pk")
    }
    if len(variants) != len(seen):
        raise ValidationError("یکی از کالاهای سبد دیگر قابل فروش نیست.")
    for item in normalized_items:
        item["variant"] = variants[item["variant_id"]]
    warehouse, balances = _lock_and_allocate_balances(normalized_items)
    subtotal = sum(item["variant"].effective_price_toman * item["quantity"] for item in normalized_items)
    if subtotal <= 0 or subtotal > 9_223_372_036_854_775_807:
        raise ValidationError("مبلغ کل سفارش باید در محدوده معتبر باشد.")
    order_number = connection.cursor()
    order_number.execute("SELECT nextval('orders_order_number_seq')")
    number = order_number.fetchone()[0]
    order_number.close()

    order = Order.objects.create(
        order_number=number,
        customer=user,
        warehouse=warehouse,
        payment_method=payment_method,
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
        cart_fingerprint=_cart_fingerprint(normalized_items),
        recipient_first_name=address.recipient_first_name,
        recipient_last_name=address.recipient_last_name,
        recipient_phone=address.recipient_phone or "",
        province_name=address.city.province.name,
        city_name=address.city.name,
        district=address.district or "",
        street=address.street,
        plaque=address.plaque,
        unit=address.unit or "",
        alley=address.alley or "",
        additional_info=address.additional_info or "",
        postal_code=address.postal_code,
        subtotal_toman=subtotal,
        discount_toman=0,
        shipping_toman=0,
        tax_toman=0,
        total_toman=subtotal,
    )

    expiry = reservation_expiry(payment_method)
    for item in normalized_items:
        variant = item["variant"]
        product = variant.product
        quantity = item["quantity"]
        unit_price = variant.effective_price_toman
        line_total = unit_price * quantity
        order_item = OrderItem.objects.create(
            order=order,
            product=product,
            variant=variant,
            product_name_snapshot=product.name,
            brand_name_snapshot=product.brand.name if product.brand_id else "",
            product_image_snapshot=_product_image(product, variant),
            sku_snapshot=variant.sku,
            variant_name_snapshot=variant.name,
            specifications_snapshot=_specifications(product, variant),
            quantity=quantity,
            unit_price_toman=unit_price,
            discount_toman=0,
            line_total_toman=line_total,
        )
        create_reservation(
            order_item=order_item,
            balance=balances[(warehouse.pk, variant.pk)],
            quantity=quantity,
            expires_at=expiry,
            actor=user,
        )

    payment = Payment.objects.create(
        order=order,
        attempt_number=1,
        amount_toman=order.total_toman,
        status=Payment.Status.PENDING,
        idempotency_key=uuid.uuid5(idempotency_key, "payment:1"),
    )
    PaymentEvent.objects.create(
        payment=payment,
        event_type=PaymentEvent.EventType.CREATED,
        idempotency_key=uuid.uuid5(payment.pk, "created"),
        actor=user,
    )
    OrderEvent.objects.create(order=order, event_type="placed", actor=user)
    CartItem.objects.filter(cart=cart).delete()
    return order, payment, True


@transaction.atomic
def cancel_order(*, order_id, actor, reason):
    try:
        order = Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise ValidationError("سفارش پیدا نشد.") from None
    if order.customer_id != actor.pk and not actor.has_perm("orders.cancel_preparing_order"):
        raise ValidationError("لغو فقط برای سفارش خود مشتری یا مدیر مجاز است.")
    if order.status == Order.Status.CANCELLED:
        return order, False
    if order.status != Order.Status.PLACED:
        if not actor.has_perm("orders.cancel_preparing_order"):
            raise ValidationError("این سفارش پس از تأیید برای لغو نیازمند بررسی مدیر است.")
    if not reason or len(reason.strip()) > 255:
        raise ValidationError("علت لغو الزامی است.")
    from inventory.reservations import release_order_reservations
    release_order_reservations(order.pk, actor=actor, reason=reason.strip())
    order.status = Order.Status.CANCELLED
    order.cancelled_at = timezone.now()
    order.cancelled_by = actor
    order.cancellation_reason = reason.strip()
    order.save(update_fields=("status", "cancelled_at", "cancelled_by", "cancellation_reason", "updated_at"))
    for payment in order.payments.select_for_update().exclude(status__in=(Payment.Status.CANCELLED, Payment.Status.EXPIRED)):
        if payment.status not in (Payment.Status.SUCCEEDED, Payment.Status.FAILED, Payment.Status.REJECTED):
            payment.status = Payment.Status.CANCELLED
            payment.save(update_fields=("status", "updated_at"))
            PaymentEvent.objects.get_or_create(
                idempotency_key=uuid.uuid5(payment.pk, "cancelled"),
                defaults={
                    "payment": payment,
                    "event_type": PaymentEvent.EventType.CANCELLED,
                    "outcome": "order_cancelled",
                    "reason": reason.strip(),
                    "actor": actor,
                },
            )
        elif payment.status == Payment.Status.SUCCEEDED:
            PaymentEvent.objects.get_or_create(
                idempotency_key=uuid.uuid5(payment.pk, "refund-required"),
                defaults={
                    "payment": payment,
                    "event_type": PaymentEvent.EventType.REFUND_REQUIRED,
                    "outcome": "refund_required",
                    "reason": reason.strip(),
                    "actor": actor,
                },
            )
    OrderEvent.objects.create(order=order, event_type="cancelled", reason=reason.strip(), actor=actor)
    return order, True
