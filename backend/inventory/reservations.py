import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from inventory.models import (
    InventoryBalance,
    InventoryReservation,
    InventoryReservationEvent,
    ReservationPolicy,
)
from orders.models import Order


_DEFAULT_DURATIONS = {"online": 900, "card_to_card": 7200, "cod": 1800}


def reservation_expiry(payment_method, *, now=None):
    now = now or timezone.now()
    try:
        duration = ReservationPolicy.objects.values_list("duration_seconds", flat=True).get(payment_method=payment_method)
    except ReservationPolicy.DoesNotExist:
        duration = _DEFAULT_DURATIONS[payment_method]
    return now + timedelta(seconds=duration)


@transaction.atomic
def create_reservation(*, order_item, balance, quantity, expires_at, actor=None):
    """Reserve against a caller-locked balance in the checkout transaction."""
    balance = InventoryBalance.objects.select_for_update().get(pk=balance.pk)
    if quantity <= 0 or balance.available_quantity < quantity:
        raise ValidationError("موجودی قابل فروش کافی نیست.")
    reservation_key = uuid.uuid5(order_item.pk, "inventory-reservation")
    reservation = InventoryReservation.objects.create(
        order_item=order_item,
        balance=balance,
        quantity=quantity,
        expires_at=expires_at,
        idempotency_key=reservation_key,
    )
    balance.reserved_quantity += quantity
    balance.save(update_fields=("reserved_quantity", "updated_at"))
    InventoryReservationEvent.objects.create(
        reservation=reservation,
        event_type=InventoryReservationEvent.EventType.RESERVED,
        quantity=quantity,
        reason=f"رزرو سفارش {order_item.order.order_number}",
        actor=actor,
        idempotency_key=uuid.uuid5(reservation.pk, "reserved"),
    )
    return reservation


def _lock_order(order_id):
    try:
        return Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise ValidationError("سفارش پیدا نشد.") from None


def _lock_reservations(order_id):
    return list(
        InventoryReservation.objects.select_for_update()
        .filter(order_item__order_id=order_id)
        .order_by("balance_id", "pk")
    )


@transaction.atomic
def secure_order_reservations(order_id, *, actor=None, reason=""):
    """Make active reservations non-expiring after the applicable confirmation."""
    order = _lock_order(order_id)
    reservations = _lock_reservations(order.pk)
    for reservation in reservations:
        if reservation.status == InventoryReservation.Status.ACTIVE:
            reservation.status = InventoryReservation.Status.SECURED
            reservation.save(update_fields=("status",))
            InventoryReservationEvent.objects.create(
                reservation=reservation,
                event_type=InventoryReservationEvent.EventType.SECURED,
                quantity=reservation.quantity,
                reason=reason,
                actor=actor,
                idempotency_key=uuid.uuid5(reservation.pk, "secured"),
            )
        elif reservation.status not in (InventoryReservation.Status.SECURED,):
            raise ValidationError("رزرو سفارش دیگر فعال نیست.")
    return len(reservations)


def _release_locked(reservation, *, terminal_status, actor=None, reason=""):
    if reservation.status in (InventoryReservation.Status.RELEASED, InventoryReservation.Status.EXPIRED):
        return False
    balance = InventoryBalance.objects.select_for_update().get(pk=reservation.balance_id)
    if balance.reserved_quantity < reservation.quantity:
        raise ValidationError("مانده رزروشده با سوابق رزرو سازگار نیست.")
    balance.reserved_quantity -= reservation.quantity
    balance.save(update_fields=("reserved_quantity", "updated_at"))
    reservation.status = terminal_status
    reservation.released_at = timezone.now()
    reservation.save(update_fields=("status", "released_at"))
    event_type = (
        InventoryReservationEvent.EventType.EXPIRED
        if terminal_status == InventoryReservation.Status.EXPIRED
        else InventoryReservationEvent.EventType.RELEASED
    )
    InventoryReservationEvent.objects.create(
        reservation=reservation,
        event_type=event_type,
        quantity=reservation.quantity,
        reason=reason,
        actor=actor,
        idempotency_key=uuid.uuid5(reservation.pk, terminal_status),
    )
    return True


@transaction.atomic
def release_reservation(reservation_id, *, actor=None, reason="لغو سفارش", expired=False):
    reservation_order_id = InventoryReservation.objects.filter(pk=reservation_id).values_list("order_item__order_id", flat=True).first()
    if reservation_order_id is None:
        raise ValidationError("رزرو پیدا نشد.")
    _lock_order(reservation_order_id)
    reservation = InventoryReservation.objects.select_for_update().get(pk=reservation_id)
    terminal = InventoryReservation.Status.EXPIRED if expired else InventoryReservation.Status.RELEASED
    return _release_locked(reservation, terminal_status=terminal, actor=actor, reason=reason)


@transaction.atomic
def release_order_reservations(order_id, *, actor=None, reason="لغو سفارش"):
    _lock_order(order_id)
    reservations = _lock_reservations(order_id)
    released = 0
    for reservation in reservations:
        released += _release_locked(reservation, terminal_status=InventoryReservation.Status.RELEASED, actor=actor, reason=reason)
    return released


@transaction.atomic
def expire_order_if_due(order_id, *, now=None):
    """Expire a pending order inline with a callback when its worker has not run yet."""
    now = now or timezone.now()
    order = _lock_order(order_id)
    if order.status in (Order.Status.CANCELLED, Order.Status.PREPARING):
        return False
    reservations = _lock_reservations(order.pk)
    due = [r for r in reservations if r.status == InventoryReservation.Status.ACTIVE and r.expires_at <= now]
    if not due:
        return False
    for reservation in reservations:
        terminal = InventoryReservation.Status.EXPIRED if reservation in due else InventoryReservation.Status.RELEASED
        _release_locked(reservation, terminal_status=terminal, reason="انقضای مهلت رزرو")
    order.status = Order.Status.CANCELLED
    order.cancelled_at = now
    order.cancellation_reason = "انقضای مهلت رزرو موجودی"
    order.save(update_fields=("status", "cancelled_at", "cancellation_reason", "updated_at"))
    from orders.models import OrderEvent
    from payments.models import Payment, PaymentEvent
    OrderEvent.objects.create(order=order, event_type="expired", reason=order.cancellation_reason)
    for payment in order.payments.select_for_update().filter(status__in=(Payment.Status.PENDING, Payment.Status.INITIATING, Payment.Status.INITIATION_UNKNOWN, Payment.Status.INITIATED, Payment.Status.PENDING_REVIEW)):
        payment.status = Payment.Status.EXPIRED
        payment.save(update_fields=("status", "updated_at"))
        PaymentEvent.objects.create(payment=payment, event_type=PaymentEvent.EventType.EXPIRED, outcome="reservation_expired", idempotency_key=uuid.uuid5(payment.pk, "reservation-expired"))
    return True


def expire_due_reservations(*, now=None, batch_size=200):
    """Expire placed orders in bounded, restart-safe batches."""
    now = now or timezone.now()
    order_ids = list(
        InventoryReservation.objects.filter(status=InventoryReservation.Status.ACTIVE, expires_at__lte=now)
        .order_by("expires_at", "pk")
        .values_list("order_item__order_id", flat=True)
        .distinct()[:batch_size]
    )
    expired_count = 0
    for order_id in order_ids:
        before = InventoryReservationEvent.objects.filter(
            reservation__order_item__order_id=order_id,
            event_type=InventoryReservationEvent.EventType.EXPIRED,
        ).count()
        expire_order_if_due(order_id, now=now)
        after = InventoryReservationEvent.objects.filter(
            reservation__order_item__order_id=order_id,
            event_type=InventoryReservationEvent.EventType.EXPIRED,
        ).count()
        expired_count += after - before
    return expired_count
