import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class Cart(UUIDModel):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="carts")
    guest_token_hash = models.CharField(max_length=64, null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("customer",), condition=Q(customer__isnull=False), name="ord_cart_customer_uniq"),
            models.CheckConstraint(condition=(Q(customer__isnull=False, guest_token_hash__isnull=True) | Q(customer__isnull=True, guest_token_hash__isnull=False)), name="ord_cart_owner_shape"),
        ]


class CartItem(UUIDModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="cart_items")
    quantity = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.UniqueConstraint(fields=("cart", "variant"), name="ord_cart_variant_uniq"),
            models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=100), name="ord_cart_qty_range"),
        ]


class Order(UUIDModel):
    class PaymentMethod(models.TextChoices):
        ONLINE = "online", _("پرداخت آنلاین")
        CARD_TO_CARD = "card_to_card", _("کارت‌به‌کارت")
        COD = "cod", _("پرداخت هنگام تحویل")

    class Status(models.TextChoices):
        PLACED = "placed", _("ثبت‌شده")
        CONFIRMED = "confirmed", _("تأییدشده")
        PREPARING = "preparing", _("در حال آماده‌سازی")
        CANCELLED = "cancelled", _("لغوشده")

    order_number = models.BigIntegerField(unique=True, editable=False)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    warehouse = models.ForeignKey("inventory.Warehouse", on_delete=models.PROTECT, related_name="orders")
    payment_method = models.CharField(max_length=16, choices=PaymentMethod.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PLACED)
    idempotency_key = models.UUIDField()
    request_fingerprint = models.CharField(max_length=64, editable=False)
    cart_fingerprint = models.CharField(max_length=64, default="", editable=False)

    recipient_first_name = models.CharField(max_length=100)
    recipient_last_name = models.CharField(max_length=100)
    recipient_phone = models.CharField(max_length=16, blank=True)
    province_name = models.CharField(max_length=120)
    city_name = models.CharField(max_length=120)
    district = models.CharField(max_length=100, blank=True)
    street = models.CharField(max_length=200)
    plaque = models.CharField(max_length=20)
    unit = models.CharField(max_length=20, blank=True)
    alley = models.CharField(max_length=200, blank=True)
    additional_info = models.CharField(max_length=500, blank=True)
    postal_code = models.CharField(max_length=10)

    subtotal_toman = models.PositiveBigIntegerField()
    discount_toman = models.PositiveBigIntegerField(default=0)
    shipping_toman = models.PositiveBigIntegerField(default=0)
    tax_toman = models.PositiveBigIntegerField(default=0)
    total_toman = models.PositiveBigIntegerField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancellation_reason = models.CharField(max_length=255, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cancelled_orders")

    class Meta:
        ordering = ("-created_at", "-order_number")
        constraints = [
            models.UniqueConstraint(fields=("customer", "idempotency_key"), name="ord_customer_idem_uniq"),
            models.CheckConstraint(condition=Q(payment_method__in=("online", "card_to_card", "cod")), name="ord_payment_method_valid"),
            models.CheckConstraint(condition=Q(status__in=("placed", "confirmed", "preparing", "cancelled")), name="ord_status_valid"),
            models.CheckConstraint(condition=Q(total_toman= models.F("subtotal_toman") - models.F("discount_toman") + models.F("shipping_toman") + models.F("tax_toman")), name="ord_total_matches_components"),
            models.CheckConstraint(condition=Q(discount_toman__lte=models.F("subtotal_toman")), name="ord_discount_lte_subtotal"),
            models.CheckConstraint(condition=Q(discount_toman=0, shipping_toman=0, tax_toman=0, total_toman=models.F("subtotal_toman")), name="ord_v1_no_discount_shipping_tax"),
            models.CheckConstraint(condition=(Q(status="cancelled", cancelled_at__isnull=False) | ~Q(status="cancelled")), name="ord_cancel_time_shape"),
        ]
        permissions = [("confirm_cod_order", "Can confirm a cash-on-delivery order"), ("cancel_preparing_order", "Can approve cancellation of an order being prepared")]

    def __str__(self):
        return f"سفارش {self.order_number}"


class OrderItem(UUIDModel):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_items")
    variant = models.ForeignKey("catalog.ProductVariant", on_delete=models.PROTECT, related_name="order_items")
    product_name_snapshot = models.CharField(max_length=200)
    brand_name_snapshot = models.CharField(max_length=160, blank=True)
    product_image_snapshot = models.CharField(max_length=500, blank=True)
    sku_snapshot = models.CharField(max_length=80)
    variant_name_snapshot = models.CharField(max_length=160, blank=True)
    specifications_snapshot = models.JSONField(default=dict)
    quantity = models.PositiveIntegerField()
    unit_price_toman = models.PositiveBigIntegerField()
    discount_toman = models.PositiveBigIntegerField(default=0)
    line_total_toman = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="ord_item_qty_positive"),
            models.CheckConstraint(condition=Q(discount_toman__lte=models.F("unit_price_toman") * models.F("quantity")), name="ord_item_discount_lte_line"),
            models.CheckConstraint(condition=Q(line_total_toman=models.F("unit_price_toman") * models.F("quantity") - models.F("discount_toman")), name="ord_item_total_matches"),
            models.CheckConstraint(condition=Q(discount_toman=0, line_total_toman=models.F("unit_price_toman") * models.F("quantity")), name="ord_item_v1_no_discount"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("اقلام ثبت‌شده سفارش قابل ویرایش نیستند.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("اقلام سفارش قابل حذف نیستند.")


class OrderEvent(UUIDModel):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=40)
    reason = models.CharField(max_length=255, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="order_events")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("رویداد سفارش قابل ویرایش نیست.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("رویداد سفارش قابل حذف نیست.")
