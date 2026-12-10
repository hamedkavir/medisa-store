
"""Business services for inventory operations."""

import uuid
from numbers import Integral

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from inventory.models import (
    InventoryBalance,
    StockMovement,
    Warehouse,
    WarehouseTransfer,
    WarehouseTransferLine,
    TransferReceipt,
    TransferReceiptLine,
    _STOCK_MOVEMENT_SERVICE_TOKEN,
)




def _require_positive_integer(value, field_name):
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ValidationError(f"{field_name} باید عدد صحیح باشد.")

    if value <= 0:
        raise ValidationError(f"{field_name} باید بزرگ‌تر از صفر باشد.")


def _require_uuid(value, field_name="کلید Idempotency"):
    if not isinstance(value, uuid.UUID):
        raise ValidationError(f"{field_name} باید UUID معتبر باشد.")


def _require_draft_transfer(transfer):
    if transfer.status != WarehouseTransfer.Status.DRAFT:
        raise ValidationError("فقط سند پیش‌نویس قابل ویرایش است.")


def _get_locked_transfer(transfer_id):
    try:
        return WarehouseTransfer.objects.select_for_update().get(
            pk=transfer_id
        )
    except WarehouseTransfer.DoesNotExist:
        raise ValidationError("سند انتقال پیدا نشد.")


def _movement_key(transfer_id, line_id):
    return uuid.uuid5(
        transfer_id,
        f"warehouse-transfer:{line_id}:dispatch",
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
    """Record a physical stock movement and update its balance atomically."""

    valid_conditions = {
        StockMovement.StockCondition.SELLABLE,
        StockMovement.StockCondition.QUARANTINE,
        StockMovement.StockCondition.DAMAGED,
    }
    valid_movement_types = {
        choice for choice, _label in StockMovement.MovementType.choices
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

    _require_uuid(idempotency_key)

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

    balance, _ = InventoryBalance.objects.get_or_create(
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
    new_quantity = getattr(balance, quantity_field) + quantity_delta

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

    _require_positive_integer(quantity, "مقدار انتقال")
    _require_uuid(idempotency_key)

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


@transaction.atomic
def create_warehouse_transfer(
    *,
    code,
    source_warehouse,
    destination_warehouse,
    created_by,
    notes="",
):
    """Create a draft warehouse transfer."""

    if not code or not code.strip():
        raise ValidationError("کد سند انتقال الزامی است.")

    code = code.strip()

    if source_warehouse.pk == destination_warehouse.pk:
        raise ValidationError("انبار مبدأ و مقصد باید متفاوت باشند.")

    warehouses = {
        warehouse.pk: warehouse
        for warehouse in Warehouse.objects.select_for_update()
        .filter(pk__in=[source_warehouse.pk, destination_warehouse.pk])
        .order_by("pk")
    }

    if len(warehouses) != 2:
        raise ValidationError("انبار مبدأ یا مقصد پیدا نشد.")

    source = warehouses[source_warehouse.pk]
    destination = warehouses[destination_warehouse.pk]

    if not source.is_active or not destination.is_active:
        raise ValidationError("انبار مبدأ و مقصد باید فعال باشند.")

    try:
        with transaction.atomic():
            transfer = WarehouseTransfer.objects.create(
                code=code,
                source_warehouse=source_warehouse,
                destination_warehouse=destination_warehouse,
                created_by=created_by,
                notes=notes,
            )
    except IntegrityError as exc:
        raise ValidationError(
            {"code": "کد انتقال قبلاً استفاده شده است."}
        ) from exc

    return transfer

@transaction.atomic
def update_warehouse_transfer(*, transfer_id, notes):
    """Update editable fields on a draft warehouse transfer."""
    if not isinstance(notes, str):
        raise ValidationError("یادداشت انتقال باید متن باشد.")
    transfer = _get_locked_transfer(transfer_id)
    _require_draft_transfer(transfer)
    transfer.notes = notes
    transfer.save(update_fields=["notes", "updated_at"])
    return transfer


@transaction.atomic
def add_transfer_line(
    *,
    transfer_id,
    product_variant,
    quantity,
):
    """Add a product variant to a draft transfer."""

    _require_positive_integer(quantity, "تعداد کالا")
    transfer = _get_locked_transfer(transfer_id)
    _require_draft_transfer(transfer)

    try:
        with transaction.atomic():
            line = WarehouseTransferLine.objects.create(
                transfer=transfer,
                product_variant=product_variant,
                quantity=quantity,
            )
    except IntegrityError as exc:
        raise ValidationError(
            {"product_variant": "این محصول قبلاً به انتقال اضافه شده است."}
        ) from exc

    return line


@transaction.atomic
def update_transfer_line(
    *,
    transfer_id,
    line_id,
    quantity,
):
    """Update a line quantity while its transfer is still a draft."""

    _require_positive_integer(quantity, "تعداد کالا")
    transfer = _get_locked_transfer(transfer_id)
    _require_draft_transfer(transfer)

    try:
        line = WarehouseTransferLine.objects.select_for_update().get(
            pk=line_id,
            transfer=transfer,
        )
    except WarehouseTransferLine.DoesNotExist:
        raise ValidationError("قلم انتقال پیدا نشد.")

    line.quantity = quantity
    line.save(update_fields=["quantity"])
    return line


@transaction.atomic
def remove_transfer_line(
    *,
    transfer_id,
    line_id,
):
    """Remove a line from a draft transfer."""

    transfer = _get_locked_transfer(transfer_id)
    _require_draft_transfer(transfer)

    try:
        line = WarehouseTransferLine.objects.select_for_update().get(
            pk=line_id,
            transfer=transfer,
        )
    except WarehouseTransferLine.DoesNotExist:
        raise ValidationError("قلم انتقال پیدا نشد.")

    line.delete()

@transaction.atomic
def dispatch_warehouse_transfer(
    *,
    transfer_id,
    actor,
):
    """
    Dispatch all transfer lines atomically.

    Returns:
        tuple: (transfer, created)
    """

    transfer = _get_locked_transfer(transfer_id)

    lines = list(
        WarehouseTransferLine.objects.select_for_update()
        .filter(transfer=transfer)
        .select_related("product_variant")
        .order_by("product_variant_id", "pk")
    )

    if not lines:
        raise ValidationError("سند انتقال باید حداقل یک قلم داشته باشد.")

    completed_statuses = {
        WarehouseTransfer.Status.DISPATCHED,
        WarehouseTransfer.Status.PARTIALLY_RECEIVED,
        WarehouseTransfer.Status.RECEIVED,
        WarehouseTransfer.Status.CLOSED_SHORTAGE,
    }

    if transfer.status in completed_statuses:
        if transfer.dispatched_at is None:
            raise ValidationError("زمان ارسال سند ثبت نشده است.")

        expected_reason = f"ارسال انتقال انبار {transfer.code}"

        for line in lines:
            if line.dispatched_quantity != line.quantity:
                raise ValidationError(
                    "تعداد ارسال‌شده با تعداد سند مطابقت ندارد."
                )

            movement = StockMovement.objects.filter(
                idempotency_key=_movement_key(transfer.pk, line.pk)
            ).first()

            if movement is None:
                raise ValidationError(
                    "گردش خروجی یکی از اقلام سند پیدا نشد."
                )

            matches = (
                movement.warehouse_id == transfer.source_warehouse_id
                and movement.product_variant_id == line.product_variant_id
                and movement.stock_condition
                == StockMovement.StockCondition.SELLABLE
                and movement.movement_type
                == StockMovement.MovementType.TRANSFER_OUT
                and movement.quantity_delta == -line.quantity
                and movement.reason == expected_reason
            )

            if not matches:
                raise ValidationError(
                    "گردش خروجی با اطلاعات سند انتقال مطابقت ندارد."
                )

        return transfer, False

    if transfer.status != WarehouseTransfer.Status.DRAFT:
        raise ValidationError("وضعیت سند برای ارسال معتبر نیست.")

    warehouses = {
        warehouse.pk: warehouse
        for warehouse in Warehouse.objects.select_for_update()
        .filter(
            pk__in=[
                transfer.source_warehouse_id,
                transfer.destination_warehouse_id,
            ]
        )
        .order_by("pk")
    }

    if len(warehouses) != 2:
        raise ValidationError("انبار مبدأ یا مقصد پیدا نشد.")

    source = warehouses[transfer.source_warehouse_id]
    destination = warehouses[transfer.destination_warehouse_id]

    if not source.is_active or not destination.is_active:
        raise ValidationError("انبار مبدأ و مقصد باید فعال باشند.")

    variant_ids = [line.product_variant_id for line in lines]

    balances = {
        balance.product_variant_id: balance
        for balance in InventoryBalance.objects.select_for_update()
        .filter(
            warehouse=source,
            product_variant_id__in=variant_ids,
        )
        .order_by("product_variant_id", "pk")
    }

    for line in lines:
        balance = balances.get(line.product_variant_id)

        if balance is None:
            raise ValidationError(
                f"برای کالای {line.product_variant} موجودی ثبت نشده است."
            )

        if balance.available_quantity < line.quantity:
            raise ValidationError(
                f"موجودی قابل ارسال برای کالای "
                f"{line.product_variant} کافی نیست."
            )

    for line in lines:
        movement, created = record_stock_movement(
            warehouse=source,
            product_variant=line.product_variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.TRANSFER_OUT,
            quantity_delta=-line.quantity,
            idempotency_key=_movement_key(transfer.pk, line.pk),
            reason=f"ارسال انتقال انبار {transfer.code}",
            actor=actor,
        )

        if not created:
            raise ValidationError(
                "گردش خروجی قبلاً ثبت شده ولی سند هنوز پیش‌نویس است."
            )

        line.dispatched_quantity = line.quantity
        line.save(update_fields=["dispatched_quantity"])

    transfer.status = WarehouseTransfer.Status.DISPATCHED
    transfer.dispatched_at = timezone.now()
    transfer.save(update_fields=["status", "dispatched_at", "updated_at"])

    return transfer, True


@transaction.atomic
def receive_transfer_batch(
    *,
    transfer_id,
    idempotency_key,
    received_by,
    lines,
    notes="",
):
    """
    Record one receipt batch for a dispatched warehouse transfer.

    Each line must contain:
        transfer_line_id
        stock_condition
        quantity_received

    Returns:
        tuple: (receipt, created)
    """

    _require_uuid(transfer_id, "شناسه انتقال")
    _require_uuid(idempotency_key, "کلید Idempotency")

    if (
        received_by is None
        or not getattr(received_by, "is_authenticated", False)
        or not getattr(received_by, "is_active", False)
    ):
        raise ValidationError("ثبت‌کننده رسید باید کاربر فعال و احراز هویت‌شده باشد.")

    if not isinstance(notes, str):
        raise ValidationError("یادداشت رسید باید متن باشد.")

    if not isinstance(lines, (list, tuple)) or not lines:
        raise ValidationError("رسید باید حداقل یک قلم داشته باشد.")

    valid_conditions = {
        StockMovement.StockCondition.SELLABLE,
        StockMovement.StockCondition.QUARANTINE,
        StockMovement.StockCondition.DAMAGED,
    }

    normalized_lines = []
    seen_pairs = set()

    for item in lines:
        if not isinstance(item, dict):
            raise ValidationError("ساختار اقلام رسید نامعتبر است.")

        required_keys = {
            "transfer_line_id",
            "stock_condition",
            "quantity_received",
        }

        if set(item) != required_keys:
            raise ValidationError("اطلاعات یکی از اقلام رسید ناقص یا نامعتبر است.")

        line_id = item["transfer_line_id"]
        condition = item["stock_condition"]
        quantity = item["quantity_received"]

        _require_uuid(line_id, "شناسه قلم انتقال")
        _require_positive_integer(quantity, "تعداد دریافتی")

        if condition not in valid_conditions:
            raise ValidationError("وضعیت موجودی دریافتی نامعتبر است.")

        pair = (line_id, condition)

        if pair in seen_pairs:
            raise ValidationError(
                "وضعیت موجودی تکراری برای یک قلم انتقال مجاز نیست."
            )

        seen_pairs.add(pair)

        normalized_lines.append({
            "transfer_line_id": line_id,
            "stock_condition": condition,
            "quantity_received": quantity,
        })

    normalized_lines.sort(
        key=lambda item: (
            str(item["transfer_line_id"]),
            item["stock_condition"],
        )
    )

    transfer = _get_locked_transfer(transfer_id)

    def verify_existing_receipt(receipt):
        if (
            receipt.transfer_id != transfer.pk
            or receipt.received_by_id != received_by.pk
            or receipt.notes != notes
        ):
            raise ValidationError(
                "کلید Idempotency قبلاً برای رسید دیگری استفاده شده است."
            )

        existing_lines = list(
            receipt.lines.order_by(
                "transfer_line_id",
                "stock_condition",
            ).values(
                "transfer_line_id",
                "stock_condition",
                "quantity_received",
            )
        )

        expected_lines = [
            {
                "transfer_line_id": item["transfer_line_id"],
                "stock_condition": item["stock_condition"],
                "quantity_received": item["quantity_received"],
            }
            for item in normalized_lines
        ]

        if existing_lines != expected_lines:
            raise ValidationError(
                "اطلاعات درخواست با رسید ثبت‌شده مطابقت ندارد."
            )

        reason = f"دریافت انتقال انبار {transfer.code} - رسید {receipt.pk}"

        for receipt_line in receipt.lines.select_related(
            "transfer_line"
        ).all():
            movement_key = uuid.uuid5(
                receipt.pk,
                f"transfer-receipt:{receipt_line.pk}",
            )

            movement = StockMovement.objects.filter(
                idempotency_key=movement_key
            ).first()

            if movement is None:
                raise ValidationError(
                    "گردش ورودی یکی از اقلام رسید پیدا نشد."
                )

            if not (
                movement.warehouse_id == transfer.destination_warehouse_id
                and movement.product_variant_id
                == receipt_line.transfer_line.product_variant_id
                and movement.stock_condition
                == receipt_line.stock_condition
                and movement.movement_type
                == StockMovement.MovementType.TRANSFER_IN
                and movement.quantity_delta
                == receipt_line.quantity_received
                and movement.reason == reason
                and movement.actor_id == receipt.received_by_id
            ):
                raise ValidationError(
                    "گردش ورودی با اطلاعات رسید مطابقت ندارد."
                )

        return receipt, False

    existing_receipt = TransferReceipt.objects.filter(
        idempotency_key=idempotency_key
    ).first()

    if existing_receipt is not None:
        return verify_existing_receipt(existing_receipt)

    if transfer.status not in {
        WarehouseTransfer.Status.DISPATCHED,
        WarehouseTransfer.Status.PARTIALLY_RECEIVED,
    }:
        raise ValidationError("این انتقال در وضعیت قابل دریافت نیست.")

    transfer_lines = list(
        WarehouseTransferLine.objects.select_for_update()
        .filter(transfer=transfer)
        .order_by("product_variant_id", "pk")
    )

    transfer_lines_by_id = {
        line.pk: line for line in transfer_lines
    }

    requested_totals = {}

    for item in normalized_lines:
        line = transfer_lines_by_id.get(item["transfer_line_id"])

        if line is None:
            raise ValidationError(
                "یکی از اقلام رسید متعلق به این انتقال نیست."
            )

        if line.dispatched_quantity <= 0:
            raise ValidationError("قلم انتقال هنوز ارسال نشده است.")

        requested_totals[line.pk] = (
            requested_totals.get(line.pk, 0)
            + item["quantity_received"]
        )

    for line_id, requested_quantity in requested_totals.items():
        transfer_line = transfer_lines_by_id[line_id]

        remaining_quantity = (
            transfer_line.dispatched_quantity
            - transfer_line.received_quantity
            - transfer_line.shortage_quantity
        )

        if requested_quantity > remaining_quantity:
            raise ValidationError(
                f"مقدار دریافتی کالای "
                f"{transfer_line.product_variant} بیشتر از مقدار باقی‌مانده است."
            )

    try:
        with transaction.atomic():
            receipt = TransferReceipt.objects.create(
                transfer=transfer,
                idempotency_key=idempotency_key,
                received_by=received_by,
                notes=notes,
            )
    except IntegrityError:
        receipt = TransferReceipt.objects.select_for_update().filter(
            idempotency_key=idempotency_key
        ).first()

        if receipt is None:
            raise

        return verify_existing_receipt(receipt)

    destination = transfer.destination_warehouse
    reason = f"دریافت انتقال انبار {transfer.code} - رسید {receipt.pk}"

    received_totals = {}

    for item in normalized_lines:
        transfer_line = transfer_lines_by_id[
            item["transfer_line_id"]
        ]

        receipt_line = TransferReceiptLine.objects.create(
            receipt=receipt,
            transfer_line=transfer_line,
            stock_condition=item["stock_condition"],
            quantity_received=item["quantity_received"],
        )

        movement_key = uuid.uuid5(
            receipt.pk,
            f"transfer-receipt:{receipt_line.pk}",
        )

        movement, created = record_stock_movement(
            warehouse=destination,
            product_variant=transfer_line.product_variant,
            stock_condition=item["stock_condition"],
            movement_type=StockMovement.MovementType.TRANSFER_IN,
            quantity_delta=item["quantity_received"],
            idempotency_key=movement_key,
            reason=reason,
            actor=received_by,
        )

        if not created:
            raise ValidationError(
                "کلید گردش ورودی قبلاً استفاده شده است."
            )

        received_totals[transfer_line.pk] = (
            received_totals.get(transfer_line.pk, 0)
            + item["quantity_received"]
        )

    for line_id, quantity in received_totals.items():
        transfer_line = transfer_lines_by_id[line_id]
        transfer_line.received_quantity += quantity
        transfer_line.save(update_fields=["received_quantity"])

    all_received = all(
        line.received_quantity + line.shortage_quantity
        == line.dispatched_quantity
        for line in transfer_lines
    )

    if all_received:
        if any(line.shortage_quantity for line in transfer_lines):
            raise ValidationError(
                "بستن انتقال دارای کسری باید از سرویس تأیید کسری انجام شود."
            )

        transfer.status = WarehouseTransfer.Status.RECEIVED
    else:
        transfer.status = WarehouseTransfer.Status.PARTIALLY_RECEIVED

    transfer.save(update_fields=["status", "updated_at"])

    return receipt, True


@transaction.atomic
def close_transfer_shortage(*, transfer_id, actor):
    """
    Close an open warehouse transfer by formally confirming
    all remaining quantities as shortages.

    Returns:
        tuple: (transfer, closed)
    """

    _require_uuid(transfer_id, "شناسه انتقال")

    if (
        actor is None
        or not getattr(actor, "is_authenticated", False)
        or not getattr(actor, "is_active", False)
        or not actor.has_perm(
            "inventory.close_warehousetransfer_shortage"
        )
    ):
        raise ValidationError(
            "مجوز لازم برای تأیید کسری انتقال انبار را ندارید."
        )

    transfer = _get_locked_transfer(transfer_id)

    transfer_lines = list(
        WarehouseTransferLine.objects.select_for_update()
        .filter(transfer=transfer)
        .order_by("product_variant_id", "pk")
    )

    if not transfer_lines:
        raise ValidationError("انتقال فاقد قلم است.")

    # An already closed transfer is an idempotent result.
    if transfer.status == WarehouseTransfer.Status.CLOSED_SHORTAGE:
        valid_closed_state = (
            transfer.closed_at is not None
            and transfer.closed_by_id is not None
            and any(line.shortage_quantity > 0 for line in transfer_lines)
            and all(
                line.received_quantity + line.shortage_quantity
                == line.dispatched_quantity
                for line in transfer_lines
            )
        )

        if not valid_closed_state:
            raise ValidationError(
                "وضعیت ثبت‌شده انتقال بسته‌شده معتبر نیست."
            )

        return transfer, False

    if transfer.status not in {
        WarehouseTransfer.Status.DISPATCHED,
        WarehouseTransfer.Status.PARTIALLY_RECEIVED,
    }:
        raise ValidationError(
            "این انتقال در وضعیت قابل تأیید کسری نیست."
        )

    remaining_by_line = {}
    has_shortage = False

    for line in transfer_lines:
        if line.dispatched_quantity <= 0:
            raise ValidationError(
                "تمام اقلام انتقال باید قبلاً ارسال شده باشند."
            )

        remaining = (
            line.dispatched_quantity
            - line.received_quantity
            - line.shortage_quantity
        )

        if remaining < 0:
            raise ValidationError(
                "مقادیر دریافت و کسری یکی از اقلام نامعتبر است."
            )

        remaining_by_line[line.pk] = remaining

        if remaining > 0:
            has_shortage = True

    if not has_shortage:
        raise ValidationError(
            "این انتقال کسری باز ندارد و نیازی به تأیید کسری نیست."
        )

    for line in transfer_lines:
        remaining = remaining_by_line[line.pk]

        if remaining:
            line.shortage_quantity += remaining
            line.save(update_fields=["shortage_quantity"])

    transfer.status = WarehouseTransfer.Status.CLOSED_SHORTAGE
    transfer.closed_at = timezone.now()
    transfer.closed_by = actor

    transfer.save(
        update_fields=[
            "status",
            "closed_at",
            "closed_by",
            "updated_at",
        ]
    )

    return transfer, True
