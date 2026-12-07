
"""Business services for inventory operations."""

import uuid
from numbers import Integral

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from inventory.models import (
    InventoryBalance,
    StockMovement,
    _STOCK_MOVEMENT_SERVICE_TOKEN,
)


@transaction.atomic
def record_stock_movement(
    *,
    warehouse,
    product_variant,
    stock_condition,
    movement_type,
    quantity_delta,
    idempotency_key,
    reason="",
    actor=None,
):
    """
    Record a physical stock movement and update its balance atomically.

    Returns:
        tuple: (movement, created)
        created is False when an identical idempotent request already exists.
    """

    valid_conditions = {
        StockMovement.StockCondition.SELLABLE,
        StockMovement.StockCondition.QUARANTINE,
        StockMovement.StockCondition.DAMAGED,
    }
    valid_movement_types = {
        choice
        for choice, _label in StockMovement.MovementType.choices
    }

    if stock_condition not in valid_conditions:
        raise ValidationError("وضعیت موجودی نامعتبر است.")

    if movement_type not in valid_movement_types:
        raise ValidationError("نوع گردش موجودی نامعتبر است.")

    if isinstance(quantity_delta, bool) or not isinstance(
        quantity_delta, Integral
    ):
        raise ValidationError("مقدار گردش موجودی باید عدد صحیح باشد.")

    if quantity_delta == 0:
        raise ValidationError("مقدار گردش موجودی نمی‌تواند صفر باشد.")

    defaults = {
        "warehouse": warehouse,
        "product_variant": product_variant,
        "stock_condition": stock_condition,
        "movement_type": movement_type,
        "quantity_delta": quantity_delta,
        "reason": reason,
        "actor": actor,
    }

    try:
        movement = StockMovement.objects.get(
            idempotency_key=idempotency_key
        )
        created = False

    except StockMovement.DoesNotExist:
        try:
            with transaction.atomic():
                movement = StockMovement.objects.create_from_service(
                    _token=_STOCK_MOVEMENT_SERVICE_TOKEN,
                    idempotency_key=idempotency_key,
                    **defaults,
                )
                created = True

        except IntegrityError:
            movement = StockMovement.objects.get(
                idempotency_key=idempotency_key
            )
            created = False

    if not created:
        same_request = (
            movement.warehouse_id == warehouse.pk
            and movement.product_variant_id == product_variant.pk
            and movement.stock_condition == stock_condition
            and movement.movement_type == movement_type
            and movement.quantity_delta == quantity_delta
            and movement.reason == reason
            and movement.actor_id == (
                actor.pk if actor is not None else None
            )
        )

        if not same_request:
            raise ValidationError(
                "کلید Idempotency قبلاً برای درخواست دیگری استفاده شده است."
            )

        return movement, False

    balance, _balance_created = InventoryBalance.objects.get_or_create(
        warehouse=warehouse,
        product_variant=product_variant,
    )

    balance = InventoryBalance.objects.select_for_update().get(
        pk=balance.pk
    )

    quantity_fields = {
        StockMovement.StockCondition.SELLABLE: "sellable_quantity",
        StockMovement.StockCondition.QUARANTINE: "quarantine_quantity",
        StockMovement.StockCondition.DAMAGED: "damaged_quantity",
    }

    quantity_field = quantity_fields[stock_condition]
    current_quantity = getattr(balance, quantity_field)
    new_quantity = current_quantity + quantity_delta

    if new_quantity < 0:
        raise ValidationError("موجودی کافی نیست.")

    if (
        stock_condition == StockMovement.StockCondition.SELLABLE
        and new_quantity < balance.reserved_quantity
    ):
        raise ValidationError(
            "موجودی قابل فروش نمی‌تواند کمتر از موجودی رزروشده شود."
        )

    setattr(balance, quantity_field, new_quantity)
    balance.save(update_fields=[quantity_field, "updated_at"])

    return movement, True


@transaction.atomic
def change_stock_condition(
    *,
    warehouse,
    product_variant,
    source_condition,
    destination_condition,
    quantity,
    idempotency_key,
    reason="",
    actor=None,
):
    """Atomically transfer stock between two conditions in one warehouse."""

    valid_conditions = {
        StockMovement.StockCondition.SELLABLE,
        StockMovement.StockCondition.QUARANTINE,
        StockMovement.StockCondition.DAMAGED,
    }

    if source_condition not in valid_conditions:
        raise ValidationError("وضعیت مبدأ نامعتبر است.")

    if destination_condition not in valid_conditions:
        raise ValidationError("وضعیت مقصد نامعتبر است.")

    if source_condition == destination_condition:
        raise ValidationError("وضعیت مبدأ و مقصد نباید یکسان باشند.")

    if isinstance(quantity, bool) or not isinstance(quantity, Integral):
        raise ValidationError("مقدار انتقال باید عدد صحیح باشد.")

    if quantity <= 0:
        raise ValidationError("مقدار انتقال باید بزرگ‌تر از صفر باشد.")

    if not isinstance(idempotency_key, uuid.UUID):
        raise ValidationError("کلید Idempotency باید UUID معتبر باشد.")

    movement_reason = (
        f"تغییر وضعیت {source_condition} به {destination_condition}"
    )
    if reason:
        movement_reason += f": {reason}"

    if len(movement_reason) > 255:
        raise ValidationError("شرح تغییر وضعیت بیش از حد مجاز است.")

    source_key = uuid.uuid5(idempotency_key, "source")
    destination_key = uuid.uuid5(idempotency_key, "destination")

    source_movement, source_created = record_stock_movement(
        warehouse=warehouse,
        product_variant=product_variant,
        stock_condition=source_condition,
        movement_type=StockMovement.MovementType.STATUS_CHANGE,
        quantity_delta=-quantity,
        idempotency_key=source_key,
        reason=movement_reason,
        actor=actor,
    )

    destination_movement, destination_created = record_stock_movement(
        warehouse=warehouse,
        product_variant=product_variant,
        stock_condition=destination_condition,
        movement_type=StockMovement.MovementType.STATUS_CHANGE,
        quantity_delta=quantity,
        idempotency_key=destination_key,
        reason=movement_reason,
        actor=actor,
    )

    if source_created != destination_created:
        raise ValidationError(
            "وضعیت ثبت دو گردش با یکدیگر سازگار نیست."
        )

    return source_movement, destination_movement, source_created
