import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from catalog.validators import validate_catalog_image
from payments.private_media import private_receipt_storage, private_receipt_upload_to


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class Payment(UUIDModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("در انتظار پرداخت")
        INITIATING = "initiating", _("در حال اتصال به درگاه")
        INITIATION_UNKNOWN = "initiation_unknown", _("نتیجه اتصال نامشخص")
        INITIATED = "initiated", _("ارجاع به درگاه")
        PENDING_REVIEW = "pending_review", _("در انتظار بررسی")
        SUCCEEDED = "succeeded", _("پرداخت‌شده")
        FAILED = "failed", _("ناموفق")
        REJECTED = "rejected", _("ردشده")
        EXPIRED = "expired", _("منقضی")
        CANCELLED = "cancelled", _("لغوشده")

    order = models.ForeignKey("orders.Order", on_delete=models.PROTECT, related_name="payments")
    attempt_number = models.PositiveSmallIntegerField()
    amount_toman = models.PositiveBigIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    idempotency_key = models.UUIDField()
    gateway = models.CharField(max_length=80, blank=True)
    gateway_transaction_id = models.CharField(max_length=160, blank=True)
    gateway_reference = models.CharField(max_length=160, blank=True)
    redirect_url = models.URLField(max_length=1000, blank=True)
    initiation_started_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at", "attempt_number")
        constraints = [
            models.UniqueConstraint(fields=("order", "attempt_number"), name="pay_order_attempt_uniq"),
            models.UniqueConstraint(fields=("order", "idempotency_key"), name="pay_order_idem_uniq"),
            models.UniqueConstraint(fields=("gateway", "gateway_transaction_id"), condition=~Q(gateway_transaction_id=""), name="pay_gateway_txn_uniq"),
            models.CheckConstraint(condition=Q(amount_toman__gte=0), name="pay_amount_nonnegative"),
            models.CheckConstraint(condition=Q(status__in=("pending", "initiating", "initiation_unknown", "initiated", "pending_review", "succeeded", "failed", "rejected", "expired", "cancelled")), name="pay_status_valid"),
        ]
        permissions = [("reconcile_ambiguous_payment", "Can resolve an ambiguous gateway initiation after external verification")]

    def __str__(self):
        return f"پرداخت {self.order.order_number} ({self.attempt_number})"


class PaymentEvent(UUIDModel):
    class EventType(models.TextChoices):
        CREATED = "created", _("ایجاد")
        INITIATION_STARTED = "initiation_started", _("شروع درخواست درگاه")
        INITIATION_ABORTED = "initiation_aborted", _("توقف پیش از ارسال به درگاه")
        INITIATED = "initiated", _("ارجاع به درگاه")
        INITIATION_LATE_RESPONSE = "initiation_late_response", _("پاسخ دیرهنگام شروع درگاه")
        INITIATION_UNKNOWN = "initiation_unknown", _("نتیجه اتصال نامشخص")
        MANUAL_RECONCILIATION = "manual_reconciliation", _("تطبیق دستی پرداخت")
        CALLBACK = "callback", _("بازگشت درگاه")
        SUCCEEDED = "succeeded", _("پرداخت موفق")
        FAILED = "failed", _("پرداخت ناموفق")
        RECEIPT_SUBMITTED = "receipt_submitted", _("ارسال رسید")
        APPROVED = "approved", _("تأیید")
        REJECTED = "rejected", _("رد")
        COD_COLLECTED = "cod_collected", _("دریافت وجه هنگام تحویل")
        COLLECTION_VOIDED = "collection_voided", _("ابطال ثبت دریافت")
        CANCELLED = "cancelled", _("لغو پرداخت")
        EXPIRED = "expired", _("انقضای پرداخت")
        REFUND_REQUIRED = "refund_required", _("نیازمند بازپرداخت")

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=24, choices=EventType.choices)
    idempotency_key = models.UUIDField(unique=True)
    provider_event_id = models.CharField(max_length=160, blank=True)
    provider_transaction_id = models.CharField(max_length=160, blank=True)
    evidence_reference = models.CharField(max_length=160, blank=True)
    outcome = models.CharField(max_length=24, blank=True)
    reason = models.CharField(max_length=255, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="payment_events")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [models.UniqueConstraint(fields=("payment", "provider_event_id"), condition=~Q(provider_event_id=""), name="pay_provider_event_uniq")]


class CardTransferSubmission(UUIDModel):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="transfer_submissions")
    receipt_image = models.ImageField(storage=private_receipt_storage, upload_to=private_receipt_upload_to, validators=[validate_catalog_image])
    source_card_last_four = models.CharField(max_length=4, validators=[RegexValidator(r"\A[0-9]{4}\Z")])
    transferred_amount_toman = models.PositiveBigIntegerField()
    transferred_at = models.DateTimeField()
    receipt_sha256 = models.CharField(max_length=64)
    idempotency_key = models.UUIDField(unique=True)
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="card_transfer_submissions")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reviewed_card_transfers")
    review_reason = models.CharField(max_length=255, blank=True)
    approved = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [models.CheckConstraint(condition=Q(transferred_amount_toman__gt=0), name="pay_transfer_amount_positive")]
        permissions = [("review_cardtransfersubmission", "Can approve or reject a card transfer receipt")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("مدرک انتقال ثبت‌شده قابل ویرایش نیست؛ مدرک جایگزین ارسال کنید.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("مدرک انتقال قابل حذف نیست.")


class CODCollection(UUIDModel):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="cod_collections")
    amount_toman = models.PositiveBigIntegerField()
    idempotency_key = models.UUIDField(unique=True)
    collected_at = models.DateTimeField()
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cod_collections_recorded")
    created_at = models.DateTimeField(auto_now_add=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cod_collections_voided")
    void_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ("collected_at", "id")
        constraints = [models.CheckConstraint(condition=Q(amount_toman__gt=0), name="pay_cod_amount_positive"), models.CheckConstraint(condition=(Q(voided_at__isnull=True, voided_by__isnull=True, void_reason="") | Q(voided_at__isnull=False, voided_by__isnull=False, void_reason__gt="")), name="pay_cod_void_shape")]
        permissions = [("record_cod_collection", "Can record cash-on-delivery collections"), ("void_codcollection", "Can correct a cash-on-delivery collection")]
