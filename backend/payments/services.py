import uuid
from datetime import timedelta
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from inventory.reservations import expire_order_if_due, secure_order_reservations
from orders.models import Order, OrderEvent
from payments.gateways import (
    DefiniteGatewayInitiationFailure,
    GatewayInitiationInProgress,
    GatewayInitiationUnknown,
    GatewayUnavailable,
    VerifiedCallback,
    get_gateway,
)
from payments.models import CODCollection, CardTransferSubmission, Payment, PaymentEvent


def _lock_order(order_id):
    try:
        return Order.objects.select_for_update().get(pk=order_id)
    except Order.DoesNotExist:
        raise ValidationError("سفارش پیدا نشد.") from None


def _event(payment, event_type, key, **kwargs):
    event, created = PaymentEvent.objects.get_or_create(
        idempotency_key=key,
        defaults={"payment": payment, "event_type": event_type, **kwargs},
    )
    if not created and (event.payment_id != payment.pk or event.event_type != event_type):
        raise ValidationError("کلید Idempotency رویداد پرداخت با رویداد دیگری مغایرت دارد.")
    return event


def _has_usable_redirect(url):
    try:
        parsed = urlsplit(url or "")
    except ValueError:
        return False
    return parsed.scheme == "https" and bool(parsed.netloc)


def safe_payment_redirect_url(order, payment):
    if not payment or payment.order_id != order.pk:
        return ""
    if order.status != Order.Status.PLACED or order.payment_method != Order.PaymentMethod.ONLINE:
        return ""
    if payment.status != Payment.Status.INITIATED:
        return ""
    if not _has_usable_redirect(payment.redirect_url):
        return ""
    return payment.redirect_url


def _initiation_stamp(payment):
    return payment.initiation_started_at.isoformat() if payment.initiation_started_at else "none"


def _initiation_started_key(payment):
    return uuid.uuid5(payment.pk, f"initiation-started:{_initiation_stamp(payment)}")


def _initiation_aborted_key(payment, outcome):
    return uuid.uuid5(payment.pk, f"initiation-aborted:{_initiation_stamp(payment)}:{outcome}")


def _initiation_unknown_key(payment):
    return uuid.uuid5(payment.pk, f"initiation-unknown:{_initiation_stamp(payment)}")


def _initiation_late_key(payment, transaction_id, *, conflict=False):
    outcome = "conflict" if conflict else "late"
    return uuid.uuid5(payment.pk, f"initiation-late-response:{outcome}:{transaction_id}")


def _initiated_key(payment):
    return uuid.uuid5(payment.pk, "initiated")


def _finish_initiation_failure(payment, *, status, event_type, key, outcome, reason="", provider_transaction_id=""):
    with transaction.atomic():
        locked_order = _lock_order(payment.order_id)
        expire_order_if_due(locked_order.pk)
        locked_order.refresh_from_db()
        current = Payment.objects.select_for_update().get(pk=payment.pk)
        if current.status == Payment.Status.INITIATING and locked_order.status == Order.Status.PLACED:
            current.status = status
            current.save(update_fields=("status", "updated_at"))
        _event(
            current,
            event_type,
            key,
            outcome=outcome,
            reason=reason[:255],
            provider_transaction_id=provider_transaction_id,
        )


def initiate_online_payment(payment_id):
    """Claim an attempt transactionally; perform provider I/O after releasing DB locks."""
    expired_order = None
    initiation_error = None
    with transaction.atomic():
        order_id = Payment.objects.filter(pk=payment_id).values_list("order_id", flat=True).first()
        if order_id is None:
            raise ValidationError("پرداخت پیدا نشد.")
        order = _lock_order(order_id)
        expire_order_if_due(order.pk)
        order.refresh_from_db()
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if order.status == Order.Status.CANCELLED:
            expired_order = order
        elif order.payment_method != Order.PaymentMethod.ONLINE or order.status != Order.Status.PLACED:
            raise ValidationError("این سفارش برای شروع پرداخت آنلاین آماده نیست.")
        elif payment.status == Payment.Status.INITIATED and _has_usable_redirect(payment.redirect_url):
            return payment
        elif payment.status == Payment.Status.INITIATING:
            if payment.initiation_started_at and payment.initiation_started_at <= timezone.now() - timedelta(minutes=2):
                payment.status = Payment.Status.INITIATION_UNKNOWN
                payment.save(update_fields=("status", "updated_at"))
                _event(payment, PaymentEvent.EventType.INITIATION_UNKNOWN, _initiation_unknown_key(payment), outcome="abandoned_claim")
                initiation_error = GatewayInitiationUnknown("درخواست اتصال به درگاه نیمه‌تمام مانده و باید دستی بررسی شود.")
            else:
                initiation_error = GatewayInitiationInProgress("درخواست اتصال به درگاه در حال انجام است.")
        elif payment.status == Payment.Status.INITIATED:
            payment.status = Payment.Status.INITIATION_UNKNOWN
            payment.save(update_fields=("status", "updated_at"))
            _event(payment, PaymentEvent.EventType.INITIATION_UNKNOWN, _initiation_unknown_key(payment), outcome="missing_redirect_txn")
            initiation_error = GatewayInitiationUnknown("اطلاعات بازگشت درگاه موجود نیست؛ درخواست مجدد امن نیست.")
        elif payment.status == Payment.Status.INITIATION_UNKNOWN:
            initiation_error = GatewayInitiationUnknown("نتیجه اتصال به درگاه نامشخص است و تلاش مجدد خودکار مجاز نیست.")
        elif payment.status != Payment.Status.PENDING:
            raise ValidationError("تلاش پرداخت در وضعیت قابل شروع نیست.")
        else:
            started_at = timezone.now()
            payment.status = Payment.Status.INITIATING
            payment.initiation_started_at = started_at
            payment.save(update_fields=("status", "initiation_started_at", "updated_at"))
            _event(payment, PaymentEvent.EventType.INITIATION_STARTED, _initiation_started_key(payment), outcome="claimed")
    if expired_order:
        raise ValidationError("مهلت رزرو موجودی به پایان رسیده است.")
    if initiation_error:
        raise initiation_error

    try:
        gateway = get_gateway()
    except GatewayUnavailable:
        _finish_initiation_failure(
            payment,
            status=Payment.Status.PENDING,
            event_type=PaymentEvent.EventType.INITIATION_ABORTED,
            key=_initiation_aborted_key(payment, "adapter_unavailable"),
            outcome="adapter_unavailable",
        )
        raise
    try:
        result = gateway.start_payment(payment=payment)
    except DefiniteGatewayInitiationFailure as error:
        _finish_initiation_failure(
            payment,
            status=Payment.Status.PENDING,
            event_type=PaymentEvent.EventType.INITIATION_ABORTED,
            key=_initiation_aborted_key(payment, "pre_submission_failure"),
            outcome="pre_submission_failure",
            reason=str(error),
        )
        raise GatewayUnavailable("درگاه پیش از ارسال درخواست در دسترس نبود؛ تلاش مجدد امن است.") from error
    except Exception as error:
        _finish_initiation_failure(
            payment,
            status=Payment.Status.INITIATION_UNKNOWN,
            event_type=PaymentEvent.EventType.INITIATION_UNKNOWN,
            key=_initiation_unknown_key(payment),
            outcome="ambiguous_outcome",
            reason=type(error).__name__,
        )
        raise GatewayInitiationUnknown("نتیجه درخواست درگاه نامشخص است؛ درخواست را دوباره ارسال نکنید.") from error

    required = {"gateway", "redirect_url", "transaction_id"}
    invalid_response = (
        not isinstance(result, dict)
        or not required.issubset(result)
        or not result.get("transaction_id")
        or len(str(result.get("transaction_id"))) > 160
        or not result.get("gateway")
        or len(str(result.get("gateway"))) > 80
        or not _has_usable_redirect(result.get("redirect_url"))
    )
    if invalid_response:
        evidence_txn = ""
        if isinstance(result, dict):
            candidate = result.get("transaction_id")
            if isinstance(candidate, str) and candidate and len(candidate) <= 160:
                evidence_txn = candidate
        _finish_initiation_failure(
            payment,
            status=Payment.Status.INITIATION_UNKNOWN,
            event_type=PaymentEvent.EventType.INITIATION_UNKNOWN,
            key=_initiation_unknown_key(payment),
            outcome="ambiguous_response",
            reason="provider_response_invalid",
            provider_transaction_id=evidence_txn,
        )
        raise GatewayInitiationUnknown("پاسخ درگاه مبهم است؛ درخواست را دوباره ارسال نکنید.")

    transaction_conflict = False
    with transaction.atomic():
        locked_order = _lock_order(payment.order_id)
        expire_order_if_due(locked_order.pk)
        locked_order.refresh_from_db()
        current = Payment.objects.select_for_update().get(pk=payment.pk)
        transaction_conflict = bool(
            current.gateway_transaction_id
            and current.gateway_transaction_id != result["transaction_id"]
        )
        if transaction_conflict:
            _event(
                current,
                PaymentEvent.EventType.INITIATION_LATE_RESPONSE,
                _initiation_late_key(current, result["transaction_id"], conflict=True),
                provider_transaction_id=result["transaction_id"],
                outcome="transaction_conflict",
                reason="Provider response transaction conflicts with the payment record.",
            )
            if current.status == Payment.Status.INITIATING and locked_order.status == Order.Status.PLACED:
                current.status = Payment.Status.INITIATION_UNKNOWN
                current.save(update_fields=("status", "updated_at"))
        else:
            current.gateway = current.gateway or result["gateway"]
            current.gateway_transaction_id = result["transaction_id"]
            current.redirect_url = result["redirect_url"]
        if (
            not transaction_conflict
            and current.status in (Payment.Status.INITIATING, Payment.Status.INITIATION_UNKNOWN)
            and locked_order.status == Order.Status.PLACED
        ):
            current.status = Payment.Status.INITIATED
            current.save(update_fields=("status", "gateway", "gateway_transaction_id", "redirect_url", "updated_at"))
            _event(
                current,
                PaymentEvent.EventType.INITIATED,
                _initiated_key(current),
                outcome="provider_accepted",
                provider_transaction_id=result["transaction_id"],
            )
        elif not transaction_conflict and (
            current.status in (Payment.Status.EXPIRED, Payment.Status.CANCELLED)
            or locked_order.status == Order.Status.CANCELLED
        ):
            current.redirect_url = ""
            if current.status in (
                Payment.Status.PENDING,
                Payment.Status.INITIATING,
                Payment.Status.INITIATION_UNKNOWN,
                Payment.Status.INITIATED,
                Payment.Status.PENDING_REVIEW,
            ):
                current.status = Payment.Status.CANCELLED
            current.save(update_fields=("status", "gateway", "gateway_transaction_id", "redirect_url", "updated_at"))
            _event(
                current,
                PaymentEvent.EventType.INITIATION_LATE_RESPONSE,
                _initiation_late_key(current, result["transaction_id"]),
                provider_transaction_id=result["transaction_id"],
                outcome="late_response",
                reason=f"order_status={locked_order.status}; payment_status={current.status}",
            )
        elif not transaction_conflict and current.status == Payment.Status.INITIATED:
            if locked_order.status != Order.Status.PLACED:
                current.redirect_url = ""
            current.save(update_fields=("gateway", "gateway_transaction_id", "redirect_url", "updated_at"))
        elif not transaction_conflict:
            current.redirect_url = ""
            current.save(update_fields=("gateway", "gateway_transaction_id", "redirect_url", "updated_at"))
            _event(
                current,
                PaymentEvent.EventType.INITIATION_LATE_RESPONSE,
                _initiation_late_key(current, result["transaction_id"]),
                provider_transaction_id=result["transaction_id"],
                outcome="late_response",
                reason=f"order_status={locked_order.status}; payment_status={current.status}",
            )
    if transaction_conflict:
        raise GatewayInitiationUnknown("شناسه تراکنش پاسخ درگاه با سابقه پرداخت مغایرت دارد و نیازمند بررسی است.")
    return current


def process_gateway_callback(payload):
    """Apply only an adapter-verified callback, once per provider event."""
    gateway = get_gateway()
    result = gateway.verify_callback(payload)
    if not isinstance(result, VerifiedCallback):
        raise ValidationError("پاسخ اعتبارسنجی درگاه نامعتبر است.")
    try:
        payment_id = uuid.UUID(result.payment_id)
    except (ValueError, TypeError):
        raise ValidationError("شناسه پرداخت نامعتبر است.") from None
    if (not result.event_id or len(result.event_id) > 160 or not result.transaction_id
            or len(result.transaction_id) > 160 or isinstance(result.amount_toman, bool)
            or not isinstance(result.amount_toman, int)):
        raise ValidationError("اطلاعات بازگشت درگاه ناقص است.")

    with transaction.atomic():
        payment_hint = Payment.objects.filter(pk=payment_id).values("order_id").first()
        if payment_hint is None:
            raise ValidationError("پرداخت پیدا نشد.")
        order = _lock_order(payment_hint["order_id"])
        expire_order_if_due(order.pk)
        order.refresh_from_db()
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        if order.payment_method != Order.PaymentMethod.ONLINE:
            raise ValidationError("این پرداخت از درگاه آنلاین نیست.")
        prior = PaymentEvent.objects.filter(payment=payment, provider_event_id=result.event_id).first()
        if prior:
            return payment, False
        if result.amount_toman != payment.amount_toman:
            raise ValidationError("مبلغ تأییدشده درگاه با مبلغ سفارش برابر نیست.")
        if payment.gateway_transaction_id and payment.gateway_transaction_id != result.transaction_id:
            raise ValidationError("شناسه تراکنش با تلاش پرداخت برابر نیست.")

        event_key = uuid.uuid5(payment.pk, f"gateway-event:{result.event_id}")
        now = timezone.now()

        if payment.status == Payment.Status.SUCCEEDED:
            _event(
                payment,
                PaymentEvent.EventType.CALLBACK,
                event_key,
                provider_event_id=result.event_id,
                provider_transaction_id=result.transaction_id,
                outcome="duplicate_verified",
            )
            return payment, False

        if result.succeeded:
            if payment.status == Payment.Status.PENDING:
                _event(
                    payment,
                    PaymentEvent.EventType.CALLBACK,
                    event_key,
                    provider_event_id=result.event_id,
                    provider_transaction_id=result.transaction_id,
                    outcome="verified_before_init",
                )
                return payment, False

            prior_status = payment.status
            payment.gateway_transaction_id = result.transaction_id
            payment.gateway_reference = result.reference
            payment.status = Payment.Status.SUCCEEDED
            payment.verified_at = now
            payment.redirect_url = ""
            payment.save(
                update_fields=(
                    "gateway_transaction_id",
                    "gateway_reference",
                    "status",
                    "verified_at",
                    "redirect_url",
                    "updated_at",
                )
            )

            if order.status == Order.Status.PLACED:
                _event(
                    payment,
                    PaymentEvent.EventType.CALLBACK,
                    event_key,
                    provider_event_id=result.event_id,
                    provider_transaction_id=result.transaction_id,
                    outcome="succeeded",
                )
                _event(
                    payment,
                    PaymentEvent.EventType.SUCCEEDED,
                    uuid.uuid5(payment.pk, f"result:{result.event_id}"),
                    provider_transaction_id=result.transaction_id,
                    outcome="succeeded",
                )
                order.status = Order.Status.CONFIRMED
                order.confirmed_at = now
                order.save(update_fields=("status", "confirmed_at", "updated_at"))
                secure_order_reservations(order.pk, reason="تأیید آنلاین درگاه")
                OrderEvent.objects.create(order=order, event_type="payment_confirmed")
                return payment, True

            outcome = (
                "verified_after_cancel"
                if order.status == Order.Status.CANCELLED
                else "duplicate_payment"
            )
            _event(
                payment,
                PaymentEvent.EventType.CALLBACK,
                event_key,
                provider_event_id=result.event_id,
                provider_transaction_id=result.transaction_id,
                outcome=outcome,
            )
            _event(
                payment,
                PaymentEvent.EventType.REFUND_REQUIRED,
                uuid.uuid5(payment.pk, "refund-required"),
                provider_transaction_id=result.transaction_id,
                outcome=outcome,
                reason=f"transaction:{result.transaction_id}; prior_status={prior_status}",
            )
            return payment, False

        if order.status != Order.Status.PLACED or payment.status not in (
            Payment.Status.INITIATED,
            Payment.Status.INITIATION_UNKNOWN,
            Payment.Status.INITIATING,
        ):
            _event(
                payment,
                PaymentEvent.EventType.CALLBACK,
                event_key,
                provider_event_id=result.event_id,
                provider_transaction_id=result.transaction_id,
                outcome="failed_after_terminal" if order.status == Order.Status.CANCELLED else "failed_ignored",
            )
            return payment, False

        payment.gateway_transaction_id = result.transaction_id
        payment.gateway_reference = result.reference
        payment.status = Payment.Status.FAILED
        payment.verified_at = now
        payment.redirect_url = ""
        payment.save(
            update_fields=(
                "gateway_transaction_id",
                "gateway_reference",
                "status",
                "verified_at",
                "redirect_url",
                "updated_at",
            )
        )
        _event(
            payment,
            PaymentEvent.EventType.CALLBACK,
            event_key,
            provider_event_id=result.event_id,
            provider_transaction_id=result.transaction_id,
            outcome="failed",
        )
        _event(
            payment,
            PaymentEvent.EventType.FAILED,
            uuid.uuid5(payment.pk, f"result:{result.event_id}"),
            provider_transaction_id=result.transaction_id,
            outcome="failed",
        )
        return payment, False


@transaction.atomic
def resolve_ambiguous_payment_without_transaction(*, payment_id, actor, reason, evidence_reference):
    """Staff may fail an ambiguous attempt only with traceable external evidence."""
    if not actor.has_perm("payments.reconcile_ambiguous_payment"):
        raise ValidationError("مجوز تطبیق پرداخت را ندارید.")
    reason = (reason or "").strip()
    evidence_reference = (evidence_reference or "").strip()
    if not reason or len(reason) > 255:
        raise ValidationError("ثبت علت تطبیق دستی الزامی است.")
    if not evidence_reference or len(evidence_reference) > 160:
        raise ValidationError("ثبت مرجع شواهد قابل ردیابی الزامی است.")
    hint = Payment.objects.filter(pk=payment_id).values("order_id").first()
    if hint is None:
        raise ValidationError("پرداخت پیدا نشد.")
    order = _lock_order(hint["order_id"])
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    key = uuid.uuid5(payment.pk, f"manual-reconciliation:{evidence_reference}")
    existing = PaymentEvent.objects.filter(idempotency_key=key).first()
    if existing:
        if existing.payment_id != payment.pk or existing.event_type != PaymentEvent.EventType.MANUAL_RECONCILIATION:
            raise ValidationError("کلید Idempotency تطبیق دستی با رویداد دیگری مغایرت دارد.")
        return payment, False
    if payment.status != Payment.Status.INITIATION_UNKNOWN or order.status != Order.Status.PLACED:
        raise ValidationError("این پرداخت در وضعیت قابل تطبیق دستی نیست.")
    if payment.gateway_transaction_id:
        raise ValidationError("شناسه تراکنش درگاه ثبت شده است؛ ابتدا باید همان تراکنش بررسی شود.")
    _event(
        payment,
        PaymentEvent.EventType.MANUAL_RECONCILIATION,
        key,
        actor=actor,
        outcome="external_evidence",
        reason=reason,
        evidence_reference=evidence_reference,
    )
    payment.status = Payment.Status.FAILED
    payment.save(update_fields=("status", "updated_at"))
    return payment, True


def mark_abandoned_payment_initiations(*, now=None, batch_size=200):
    """Convert stale initiation claims to an audited ambiguous state without retrying."""
    now = now or timezone.now()
    cutoff = now - timedelta(minutes=2)
    payment_ids = list(
        Payment.objects.filter(
            status=Payment.Status.INITIATING,
            initiation_started_at__lte=cutoff,
        ).order_by("initiation_started_at", "pk").values_list("pk", flat=True)[:batch_size]
    )
    changed = 0
    for payment_id in payment_ids:
        hint = Payment.objects.filter(pk=payment_id).values("order_id").first()
        if not hint:
            continue
        with transaction.atomic():
            _lock_order(hint["order_id"])
            payment = Payment.objects.select_for_update().get(pk=payment_id)
            if payment.status != Payment.Status.INITIATING or not payment.initiation_started_at or payment.initiation_started_at > cutoff:
                continue
            payment.status = Payment.Status.INITIATION_UNKNOWN
            payment.save(update_fields=("status", "updated_at"))
            _event(payment, PaymentEvent.EventType.INITIATION_UNKNOWN, _initiation_unknown_key(payment), outcome="abandoned_claim")
            changed += 1
    return changed


@transaction.atomic
def create_payment_retry(*, order_id, customer, idempotency_key):
    if not isinstance(idempotency_key, uuid.UUID):
        raise ValidationError("کلید Idempotency باید UUID معتبر باشد.")
    order = _lock_order(order_id)
    if order.customer_id != customer.pk or order.payment_method != Order.PaymentMethod.ONLINE:
        raise ValidationError("این سفارش پرداخت آنلاین قابل شروع مجدد ندارد.")
    if order.status != Order.Status.PLACED:
        raise ValidationError("وضعیت سفارش اجازه تلاش مجدد پرداخت نمی‌دهد.")
    request_event_key = uuid.uuid5(order.pk, f"payment-retry:{idempotency_key}")
    prior_request = PaymentEvent.objects.select_related("payment").filter(idempotency_key=request_event_key).first()
    if prior_request:
        if prior_request.payment.order_id != order.pk or prior_request.outcome != "retry_requested":
            raise ValidationError("این کلید قبلاً برای درخواست دیگری استفاده شده است.")
        return prior_request.payment

    existing = order.payments.filter(idempotency_key=idempotency_key).first()
    if existing:
        return existing

    open_attempt = order.payments.select_for_update().filter(
        status__in=(Payment.Status.PENDING, Payment.Status.INITIATING, Payment.Status.INITIATION_UNKNOWN, Payment.Status.INITIATED, Payment.Status.PENDING_REVIEW)
    ).order_by("-attempt_number").first()
    if open_attempt:
        if open_attempt.status == Payment.Status.PENDING_REVIEW:
            raise ValidationError("یک رسید پرداخت هنوز در انتظار بررسی است.")
        if open_attempt.status == Payment.Status.INITIATING:
            raise GatewayInitiationInProgress("درخواست اتصال به درگاه در حال انجام است.")
        if open_attempt.status == Payment.Status.INITIATION_UNKNOWN:
            raise GatewayInitiationUnknown("نتیجه اتصال به درگاه نامشخص است؛ تلاش تازه مجاز نیست.")
        _event(
            open_attempt,
            PaymentEvent.EventType.INITIATED,
            request_event_key,
            outcome="retry_requested",
            actor=customer,
        )
        return open_attempt

    attempt = (order.payments.order_by("-attempt_number").values_list("attempt_number", flat=True).first() or 0) + 1
    payment = Payment.objects.create(order=order, attempt_number=attempt, amount_toman=order.total_toman, status=Payment.Status.PENDING, idempotency_key=idempotency_key)
    _event(payment, PaymentEvent.EventType.CREATED, uuid.uuid5(payment.pk, "created"), actor=customer)
    return payment


@transaction.atomic
def submit_card_transfer(*, order_id, customer, image, source_card_last_four, amount_toman, transferred_at, idempotency_key, receipt_sha256):
    if not isinstance(idempotency_key, uuid.UUID):
        raise ValidationError("کلید Idempotency باید UUID معتبر باشد.")
    order = _lock_order(order_id)
    if order.customer_id != customer.pk or order.payment_method != Order.PaymentMethod.CARD_TO_CARD:
        raise ValidationError("این سفارش برای ارسال رسید کارت‌به‌کارت مجاز نیست.")
    duplicate = CardTransferSubmission.objects.select_related("payment").filter(idempotency_key=idempotency_key).first()
    if duplicate:
        matches = duplicate.payment.order_id == order.pk and duplicate.receipt_sha256 == receipt_sha256 and duplicate.source_card_last_four == source_card_last_four and duplicate.transferred_amount_toman == amount_toman and duplicate.transferred_at == transferred_at and duplicate.submitted_by_id == customer.pk
        if not matches:
            raise ValidationError("کلید Idempotency قبلاً با اطلاعات رسید دیگری استفاده شده است.")
        return duplicate, False
    if order.status != Order.Status.PLACED:
        raise ValidationError("سفارش دیگر در وضعیت ارسال رسید نیست.")
    payment = order.payments.select_for_update().order_by("-attempt_number").first()
    if payment is None or payment.status not in (Payment.Status.PENDING, Payment.Status.REJECTED, Payment.Status.FAILED):
        raise ValidationError("تلاش پرداخت قبلی هنوز قابل بررسی است.")
    if payment.status != Payment.Status.PENDING:
        attempt = payment.attempt_number + 1
        payment = Payment.objects.create(order=order, attempt_number=attempt, amount_toman=order.total_toman, status=Payment.Status.PENDING, idempotency_key=uuid.uuid5(idempotency_key, "card-transfer-payment"))
        _event(payment, PaymentEvent.EventType.CREATED, uuid.uuid5(payment.pk, "created"), actor=customer)
    submission = CardTransferSubmission(
        payment=payment,
        receipt_image=image,
        source_card_last_four=source_card_last_four,
        transferred_amount_toman=amount_toman,
        transferred_at=transferred_at,
        receipt_sha256=receipt_sha256,
        idempotency_key=idempotency_key,
        submitted_by=customer,
    )
    submission.full_clean()
    submission.save()
    payment.status = Payment.Status.PENDING_REVIEW
    payment.save(update_fields=("status", "updated_at"))
    _event(payment, PaymentEvent.EventType.RECEIPT_SUBMITTED, uuid.uuid5(submission.pk, "submitted"), actor=customer)
    return submission, True


@transaction.atomic
def review_card_transfer(*, submission_id, actor, approve, reason):
    if not actor.has_perm("payments.review_cardtransfersubmission"):
        raise ValidationError("مجوز بررسی رسید انتقال را ندارید.")
    hint = CardTransferSubmission.objects.filter(pk=submission_id).values("payment_id", "payment__order_id").first()
    if hint is None:
        raise ValidationError("رسید پیدا نشد.")
    order = _lock_order(hint["payment__order_id"])
    submission = CardTransferSubmission.objects.select_for_update().get(pk=submission_id)
    # A customer may later be promoted to staff. Never let that account review
    # a receipt for its own order, even if the review permission is granted.
    if order.customer_id == actor.pk or submission.submitted_by_id == actor.pk:
        raise ValidationError("بررسی رسید سفارش خودتان مجاز نیست.")
    expire_order_if_due(order.pk)
    order.refresh_from_db()
    if order.status == Order.Status.CANCELLED:
        return submission, False
    if approve:
        secure_order_reservations(order.pk, actor=actor, reason="تأیید رسید کارت‌به‌کارت")
    payment = Payment.objects.select_for_update().get(pk=hint["payment_id"])
    if submission.approved is not None:
        if submission.approved == approve and submission.review_reason == reason:
            return submission, False
        raise ValidationError("این رسید قبلاً بررسی شده است.")
    if payment.status != Payment.Status.PENDING_REVIEW or order.status != Order.Status.PLACED:
        raise ValidationError("رسید در وضعیت قابل بررسی نیست.")
    if approve and submission.transferred_amount_toman != payment.amount_toman:
        raise ValidationError("مبلغ رسید باید دقیقاً با مبلغ سفارش برابر باشد.")
    if not reason or not reason.strip():
        raise ValidationError("ثبت علت بررسی رسید الزامی است.")
    now = timezone.now()
    CardTransferSubmission.objects.filter(pk=submission.pk).update(approved=approve, reviewed_by=actor, review_reason=reason.strip(), reviewed_at=now)
    submission.refresh_from_db()
    payment.status = Payment.Status.SUCCEEDED if approve else Payment.Status.REJECTED
    payment.verified_at = now if approve else None
    payment.save(update_fields=("status", "verified_at", "updated_at"))
    event_type = PaymentEvent.EventType.APPROVED if approve else PaymentEvent.EventType.REJECTED
    _event(payment, event_type, uuid.uuid5(submission.pk, "approved" if approve else "rejected"), actor=actor, reason=reason.strip(), outcome=payment.status)
    if approve:
        order.status = Order.Status.CONFIRMED
        order.confirmed_at = now
        order.save(update_fields=("status", "confirmed_at", "updated_at"))
        OrderEvent.objects.create(order=order, event_type="payment_confirmed", actor=actor)
    return submission, True


@transaction.atomic
def confirm_cod_order(*, order_id, actor):
    if not actor.has_perm("orders.confirm_cod_order"):
        raise ValidationError("مجوز تأیید سفارش پرداخت هنگام تحویل را ندارید.")
    order = _lock_order(order_id)
    if order.payment_method != Order.PaymentMethod.COD:
        raise ValidationError("این سفارش روش پرداخت COD ندارد.")
    if order.status == Order.Status.CONFIRMED:
        return order, False
    if order.status != Order.Status.PLACED:
        raise ValidationError("سفارش در وضعیت تأیید COD نیست.")
    expire_order_if_due(order.pk)
    order.refresh_from_db()
    if order.status == Order.Status.CANCELLED:
        return order, False
    now = timezone.now()
    secure_order_reservations(order.pk, actor=actor, reason="تأیید سفارش COD")
    order.status = Order.Status.CONFIRMED
    order.confirmed_at = now
    order.save(update_fields=("status", "confirmed_at", "updated_at"))
    OrderEvent.objects.create(order=order, event_type="cod_confirmed", actor=actor)
    return order, True


@transaction.atomic
def record_cod_collection(*, payment_id, actor, amount_toman, collected_at, idempotency_key):
    if not actor.has_perm("payments.record_cod_collection"):
        raise ValidationError("مجوز ثبت وجه COD را ندارید.")
    hint = Payment.objects.filter(pk=payment_id).values("order_id").first()
    if hint is None:
        raise ValidationError("پرداخت پیدا نشد.")
    order = _lock_order(hint["order_id"])
    payment = Payment.objects.select_for_update().get(pk=payment_id)
    existing = CODCollection.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        if (existing.payment_id != payment.pk or existing.amount_toman != amount_toman
                or existing.recorded_by_id != actor.pk or existing.collected_at != collected_at):
            raise ValidationError("کلید Idempotency برای ثبت وجه دیگری استفاده شده است.")
        return existing, False
    if order.payment_method != Order.PaymentMethod.COD or order.status not in (Order.Status.CONFIRMED, Order.Status.PREPARING):
        raise ValidationError("دریافت وجه COD پس از تأیید سفارش مجاز است.")
    if payment.status == Payment.Status.SUCCEEDED:
        raise ValidationError("وجه کامل قبلاً ثبت شده است.")
    received = sum(payment.cod_collections.filter(voided_at__isnull=True).values_list("amount_toman", flat=True))
    if amount_toman <= 0 or received + amount_toman > payment.amount_toman:
        raise ValidationError("مبلغ دریافتی از مانده COD بیشتر است یا نامعتبر است.")
    collection = CODCollection.objects.create(payment=payment, amount_toman=amount_toman, idempotency_key=idempotency_key, collected_at=collected_at, recorded_by=actor)
    complete = received + amount_toman == payment.amount_toman
    if complete:
        payment.status = Payment.Status.SUCCEEDED
        payment.verified_at = timezone.now()
        payment.save(update_fields=("status", "verified_at", "updated_at"))
    _event(payment, PaymentEvent.EventType.COD_COLLECTED, uuid.uuid5(collection.pk, "collected"), actor=actor, outcome="complete" if complete else "partial", reason=f"CODCollection:{collection.pk}")
    return collection, True


@transaction.atomic
def void_cod_collection(*, collection_id, actor, reason):
    if not actor.has_perm("payments.void_codcollection"):
        raise ValidationError("مجوز اصلاح ثبت وجه COD را ندارید.")
    hint = CODCollection.objects.filter(pk=collection_id).values("payment_id", "payment__order_id").first()
    if hint is None:
        raise ValidationError("ثبت وجه پیدا نشد.")
    order = _lock_order(hint["payment__order_id"])
    payment = Payment.objects.select_for_update().get(pk=hint["payment_id"])
    collection = CODCollection.objects.select_for_update().get(pk=collection_id)
    if collection.voided_at:
        return collection, False
    if not reason.strip():
        raise ValidationError("علت اصلاح الزامی است.")
    CODCollection.objects.filter(pk=collection.pk).update(voided_at=timezone.now(), voided_by=actor, void_reason=reason.strip())
    remaining = sum(payment.cod_collections.filter(voided_at__isnull=True).values_list("amount_toman", flat=True)) - collection.amount_toman
    if payment.status == Payment.Status.SUCCEEDED and remaining < payment.amount_toman:
        payment.status = Payment.Status.PENDING
        payment.verified_at = None
        payment.save(update_fields=("status", "verified_at", "updated_at"))
    _event(payment, PaymentEvent.EventType.COLLECTION_VOIDED, uuid.uuid5(collection.pk, "void"), actor=actor, reason=reason.strip())
    return collection, True
