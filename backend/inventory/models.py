import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower


class UUIDModel(models.Model):
    """Abstract base model with UUID primary keys."""

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    class Meta:
        abstract = True


class Warehouse(UUIDModel):
    """A physical warehouse used to store and fulfill inventory."""

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)

    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "id")
        verbose_name = "انبار"
        verbose_name_plural = "انبارها"
        constraints = [
            models.UniqueConstraint(
                Lower("code"),
                name="inv_wh_code_ci_uniq",
            ),
            models.UniqueConstraint(
                fields=("is_default",),
                condition=Q(is_default=True, is_active=True),
                name="inv_wh_one_default",
            ),
            models.CheckConstraint(
                condition=Q(is_default=False) | Q(is_active=True),
                name="inv_wh_default_active",
            ),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class InventoryBalance(UUIDModel):
    """Current physical and reserved quantities for one variant in a warehouse."""

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="inventory_balances",
    )

    product_variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="inventory_balances",
    )

    sellable_quantity = models.BigIntegerField(default=0)
    quarantine_quantity = models.BigIntegerField(default=0)
    damaged_quantity = models.BigIntegerField(default=0)
    reserved_quantity = models.BigIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("warehouse", "product_variant")
        verbose_name = "موجودی انبار"
        verbose_name_plural = "موجودی انبارها"
        constraints = [
            models.UniqueConstraint(
                fields=("warehouse", "product_variant"),
                name="inv_bal_wh_variant_uniq",
            ),
            models.CheckConstraint(
                condition=Q(sellable_quantity__gte=0),
                name="inv_bal_sellable_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(quarantine_quantity__gte=0),
                name="inv_bal_quarantine_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(damaged_quantity__gte=0),
                name="inv_bal_damaged_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(reserved_quantity__gte=0),
                name="inv_bal_reserved_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(
                    reserved_quantity__lte=F("sellable_quantity")
                ),
                name="inv_bal_reserved_lte_sellable",
            ),
        ]
        indexes = [
            models.Index(
                fields=("product_variant", "warehouse"),
                name="inv_bal_variant_wh_idx",
            ),
        ]

    @property
    def available_quantity(self):
        return self.sellable_quantity - self.reserved_quantity

    @property
    def physical_quantity(self):
        return (
            self.sellable_quantity
            + self.quarantine_quantity
            + self.damaged_quantity
        )

    def __str__(self):
        return f"{self.product_variant} @ {self.warehouse}"


class InventoryReservation(UUIDModel):
    """Quantity held for a specific order item; does not reduce physical stock."""

    class Status(models.TextChoices):
        ACTIVE = "active", "رزروشده"
        SECURED = "secured", "قطعی‌شده"
        RELEASED = "released", "آزادشده"
        EXPIRED = "expired", "منقضی‌شده"

    order_item = models.OneToOneField("orders.OrderItem", on_delete=models.PROTECT, related_name="reservation")
    balance = models.ForeignKey(InventoryBalance, on_delete=models.PROTECT, related_name="reservations")
    quantity = models.PositiveBigIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    expires_at = models.DateTimeField()
    idempotency_key = models.UUIDField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("expires_at", "id")
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="inv_res_qty_positive"),
            models.CheckConstraint(condition=Q(status__in=("active", "secured", "released", "expired")), name="inv_res_status_valid"),
            models.CheckConstraint(condition=(Q(status__in=("active", "secured"), released_at__isnull=True) | Q(status__in=("released", "expired"), released_at__isnull=False)), name="inv_res_status_time_shape"),
        ]

    def __str__(self):
        return f"رزرو {self.order_item.order.order_number} / {self.quantity}"


class InventoryReservationEvent(UUIDModel):
    class EventType(models.TextChoices):
        RESERVED = "reserved", "رزرو"
        SECURED = "secured", "قطعی‌شدن"
        RELEASED = "released", "آزادسازی"
        EXPIRED = "expired", "انقضا"

    reservation = models.ForeignKey(InventoryReservation, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=10, choices=EventType.choices)
    quantity = models.PositiveBigIntegerField()
    reason = models.CharField(max_length=255, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="inventory_reservation_events")
    idempotency_key = models.UUIDField(unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="inv_res_event_qty_positive"),
            models.CheckConstraint(condition=Q(event_type__in=("reserved", "secured", "released", "expired")), name="inv_res_event_type_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("رویداد رزرو موجودی قابل ویرایش نیست.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("رویداد رزرو موجودی قابل حذف نیست.")


class ReservationPolicy(UUIDModel):
    """Manager-configurable defaults copied into each reservation at checkout."""

    payment_method = models.CharField(max_length=16, unique=True)
    duration_seconds = models.PositiveIntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "مهلت رزرو موجودی"
        verbose_name_plural = "مهلت‌های رزرو موجودی"
        permissions = [("change_reservation_policy", "Can change reservation durations")]
        constraints = [
            models.CheckConstraint(condition=Q(payment_method__in=("online", "card_to_card", "cod")), name="inv_res_policy_method_valid"),
            models.CheckConstraint(condition=Q(duration_seconds__gt=0), name="inv_res_policy_duration_positive"),
        ]

    def delete(self, *args, **kwargs):
        raise ValidationError("مهلت رزرو قابل حذف نیست.")


_STOCK_MOVEMENT_SERVICE_TOKEN = object()


class StockMovementQuerySet(models.QuerySet):
    """Prevent mutation of the stock movement ledger."""

    def update(self, **kwargs):
        raise ValidationError("گردش ثبت‌شده موجودی قابل ویرایش نیست.")

    def delete(self):
        raise ValidationError("گردش ثبت‌شده موجودی قابل حذف نیست.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("ویرایش گروهی گردش موجودی مجاز نیست.")

    def bulk_create(self, objs, **kwargs):
        raise ValidationError("ثبت گروهی گردش موجودی مجاز نیست.")

    def create(self, **kwargs):
        raise ValidationError("ثبت گردش موجودی فقط از طریق سرویس مجاز است.")


class StockMovementManager(
    models.Manager.from_queryset(StockMovementQuerySet)
):
    def create_from_service(self, *, _token, **kwargs):
        if _token is not _STOCK_MOVEMENT_SERVICE_TOKEN:
            raise ValidationError("مسیر ثبت گردش موجودی مجاز نیست.")

        movement = self.model(**kwargs)
        movement._stock_movement_write_token = _token
        movement.save(using=self.db, force_insert=True)
        return movement


class StockMovement(UUIDModel):
    """Immutable ledger entry for physical stock changes."""

    class StockCondition(models.TextChoices):
        SELLABLE = "sellable", "قابل فروش"
        QUARANTINE = "quarantine", "قرنطینه"
        DAMAGED = "damaged", "آسیب‌دیده"

    class MovementType(models.TextChoices):
        OPENING = "opening", "موجودی اولیه"
        RECEIPT = "receipt", "ورود کالا"
        SALE = "sale", "خروج بابت فروش"
        RETURN = "return", "برگشت کالا"
        TRANSFER_OUT = "transfer_out", "خروج انتقالی"
        TRANSFER_IN = "transfer_in", "ورود انتقالی"
        STATUS_CHANGE = "status_change", "تغییر وضعیت"
        ADJUSTMENT = "adjustment", "اصلاح موجودی"
        DISPOSAL = "disposal", "اسقاط کالا"

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )

    product_variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )

    stock_condition = models.CharField(
        max_length=12,
        choices=StockCondition.choices,
    )

    movement_type = models.CharField(
        max_length=20,
        choices=MovementType.choices,
    )

    quantity_delta = models.BigIntegerField()

    idempotency_key = models.UUIDField(
        unique=True,
        editable=False,
    )

    reason = models.CharField(max_length=255, blank=True)

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="stock_movements",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    objects = StockMovementManager()

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "گردش موجودی"
        verbose_name_plural = "گردش موجودی"
        permissions = [
            ("record_stock_movement", "Can record stock movements"),
            ("change_stock_condition", "Can change stock condition"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(quantity_delta=0),
                name="inv_move_delta_nonzero",
            ),
            models.CheckConstraint(
                condition=Q(
                    stock_condition__in=[
                        "sellable",
                        "quarantine",
                        "damaged",
                    ]
                ),
                name="inv_move_valid_condition",
            ),
            models.CheckConstraint(
                condition=Q(
                    movement_type__in=[
                        "opening",
                        "receipt",
                        "sale",
                        "return",
                        "transfer_out",
                        "transfer_in",
                        "status_change",
                        "adjustment",
                        "disposal",
                    ]
                ),
                name="inv_move_valid_type",
            ),
        ]
        indexes = [
            models.Index(
                fields=("warehouse", "product_variant", "created_at"),
                name="inv_move_wh_var_date_idx",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("گردش ثبت‌شده موجودی قابل ویرایش نیست.")

        token = getattr(self, "_stock_movement_write_token", None)

        if token is not _STOCK_MOVEMENT_SERVICE_TOKEN:
            raise ValidationError(
                "ثبت گردش موجودی فقط از طریق سرویس مجاز است."
            )

        del self._stock_movement_write_token
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("گردش ثبت‌شده موجودی قابل حذف نیست.")

    def __str__(self):
        return (
            f"{self.movement_type}: "
            f"{self.quantity_delta} - "
            f"{self.product_variant}"
        )


class WarehouseTransfer(UUIDModel):
    """A stock transfer document between two warehouses."""

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        DISPATCHED = "dispatched", "ارسال‌شده"
        PARTIALLY_RECEIVED = "partially_received", "دریافت جزئی"
        RECEIVED = "received", "دریافت کامل"
        CLOSED_SHORTAGE = "closed_shortage", "بسته‌شده با کسری"

    code = models.CharField(max_length=32)

    source_warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="outgoing_transfers",
    )

    destination_warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="incoming_transfers",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_warehouse_transfers",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="closed_shortage_transfers",
        null=True,
        blank=True,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "انتقال بین انبارها"
        verbose_name_plural = "انتقال‌های بین انبارها"
        permissions = [
            (
                "dispatch_warehousetransfer",
                "Can dispatch warehouse transfers",
            ),
            (
                "receive_warehousetransfer",
                "Can receive warehouse transfers",
            ),
            (
                "close_warehousetransfer_shortage",
                "Can close warehouse transfer with shortage",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                Lower("code"),
                name="inv_transfer_code_ci_uniq",
            ),
            models.CheckConstraint(
                condition=~Q(
                    source_warehouse=F("destination_warehouse")
                ),
                name="inv_transfer_different_wh",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=[
                        "draft",
                        "dispatched",
                        "partially_received",
                        "received",
                        "closed_shortage",
                    ]
                ),
                name="inv_transfer_valid_status",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.source_warehouse_id
            and self.destination_warehouse_id
            and self.source_warehouse_id == self.destination_warehouse_id
        ):
            raise ValidationError(
                "انبار مبدأ و مقصد باید متفاوت باشند."
            )

    def __str__(self):
        return self.code


class WarehouseTransferLine(UUIDModel):
    """One product variant and its quantities in a transfer document."""

    transfer = models.ForeignKey(
        WarehouseTransfer,
        on_delete=models.CASCADE,
        related_name="lines",
    )

    product_variant = models.ForeignKey(
        "catalog.ProductVariant",
        on_delete=models.PROTECT,
        related_name="warehouse_transfer_lines",
    )

    quantity = models.BigIntegerField()
    dispatched_quantity = models.BigIntegerField(default=0)
    received_quantity = models.BigIntegerField(default=0)
    shortage_quantity = models.BigIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("transfer", "product_variant")
        verbose_name = "قلم انتقال انبار"
        verbose_name_plural = "اقلام انتقال انبار"
        constraints = [
            models.UniqueConstraint(
                fields=("transfer", "product_variant"),
                name="inv_transfer_line_variant_uniq",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="inv_transfer_line_qty_positive",
            ),
            models.CheckConstraint(
                condition=Q(dispatched_quantity__gte=0),
                name="inv_transfer_line_dispatched_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(received_quantity__gte=0),
                name="inv_transfer_line_received_nonneg",
            ),
            models.CheckConstraint(
                condition=Q(shortage_quantity__gte=0),
                name="inv_transfer_line_shortage_nonneg",
            ),
            models.CheckConstraint(
                condition=(
                    Q(dispatched_quantity=0)
                    | Q(dispatched_quantity=F("quantity"))
                ),
                name="inv_transfer_line_all_or_none",
            ),
            models.CheckConstraint(
                condition=Q(
                    received_quantity__lte=F("dispatched_quantity")
                ),
                name="inv_transfer_line_received_lte_sent",
            ),
            models.CheckConstraint(
                condition=Q(
                    received_quantity__lte=F("dispatched_quantity")
                    - F("shortage_quantity")
                ),
                name="inv_transfer_line_received_shortage_valid",
            ),
        ]

    def __str__(self):
        return f"{self.transfer.code} - {self.product_variant}"


class TransferReceipt(UUIDModel):
    """One independently recorded receipt batch for a warehouse transfer."""

    transfer = models.ForeignKey(
        WarehouseTransfer,
        on_delete=models.PROTECT,
        related_name="receipts",
    )

    idempotency_key = models.UUIDField(
        unique=True,
        editable=False,
    )

    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="warehouse_transfer_receipts",
    )

    received_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ("-received_at", "-id")
        verbose_name = "رسید انتقال انبار"
        verbose_name_plural = "رسیدهای انتقال انبار"

    def __str__(self):
        return f"رسید {self.transfer.code} - {self.received_at:%Y-%m-%d %H:%M}"


class TransferReceiptLine(UUIDModel):
    """A received quantity for one transfer line and one stock condition."""

    receipt = models.ForeignKey(
        TransferReceipt,
        on_delete=models.CASCADE,
        related_name="lines",
    )

    transfer_line = models.ForeignKey(
        WarehouseTransferLine,
        on_delete=models.PROTECT,
        related_name="receipt_lines",
    )

    stock_condition = models.CharField(
        max_length=12,
        choices=StockMovement.StockCondition.choices,
    )

    quantity_received = models.BigIntegerField()

    class Meta:
        ordering = ("receipt", "transfer_line", "stock_condition")
        verbose_name = "قلم رسید انتقال"
        verbose_name_plural = "اقلام رسید انتقال"
        constraints = [
            models.UniqueConstraint(
                fields=("receipt", "transfer_line", "stock_condition"),
                name="inv_receipt_line_condition_uniq",
            ),
            models.CheckConstraint(
                condition=Q(quantity_received__gt=0),
                name="inv_receipt_line_qty_positive",
            ),
            models.CheckConstraint(
                condition=Q(
                    stock_condition__in=[
                        "sellable",
                        "quarantine",
                        "damaged",
                    ]
                ),
                name="inv_receipt_line_valid_condition",
            ),
        ]

    def __str__(self):
        return (
            f"{self.receipt.transfer.code} - "
            f"{self.transfer_line.product_variant} - "
            f"{self.quantity_received}"
        )
