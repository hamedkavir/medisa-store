import uuid

from django.conf import settings
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from accounts.phone_numbers import normalize_iranian_mobile


phone_number_validator = RegexValidator(
    regex=r"^\+[1-9]\d{7,14}$",
    message=_("شماره موبایل باید در قالب استاندارد E.164 باشد؛ برای مثال +989121234567."),
)


class PhoneOTP(models.Model):
    """One OTP issuance attempt and its seven-day request-history record.

    State changes must go through ``transition_to`` from the OTP service layer.
    The code itself is never persisted; ``code_digest`` is a keyed HMAC.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending delivery"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        CONSUMED = "consumed", "Consumed"
        INVALIDATED = "invalidated", "Invalidated"
        EXPIRED = "expired", "Expired"

    class FailureReason(models.TextChoices):
        DELIVERY_FAILED = "delivery_failed", "Delivery failed"
        DELIVERY_TIMEOUT = "delivery_timeout", "Delivery timed out"
        ATTEMPTS_EXHAUSTED = "attempts_exhausted", "Attempts exhausted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(
        max_length=16,
        validators=[phone_number_validator],
    )
    request_ip_fingerprint = models.CharField(max_length=64)
    generation = models.PositiveBigIntegerField()
    code_digest = models.CharField(max_length=64)
    key_id = models.CharField(max_length=32)
    status = models.CharField(max_length=12, choices=Status.choices)
    failure_reason = models.CharField(
        max_length=24,
        choices=FailureReason.choices,
        null=True,
        blank=True,
    )
    requested_at = models.DateTimeField()
    sent_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(
                fields=("phone_number", "requested_at"),
                name="otp_phone_req_idx",
            ),
            models.Index(
                fields=("request_ip_fingerprint", "requested_at"),
                name="otp_ip_req_idx",
            ),
            models.Index(
                fields=("status", "requested_at"),
                name="otp_state_time_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("phone_number", "generation"),
                name="otp_phone_generation_uniq",
            ),
            models.UniqueConstraint(
                fields=("phone_number",),
                condition=Q(status="sent"),
                name="otp_one_sent_per_phone",
            ),
            models.CheckConstraint(
                condition=Q(failed_attempts__lte=5),
                name="otp_attempts_max_five",
            ),
            models.CheckConstraint(
                condition=Q(
                    status__in=(
                        "pending",
                        "sent",
                        "failed",
                        "consumed",
                        "invalidated",
                        "expired",
                    )
                ),
                name="otp_status_allowed_check",
            ),
            models.CheckConstraint(
                condition=Q(failure_reason__isnull=True)
                | Q(
                    failure_reason__in=(
                        "delivery_failed",
                        "delivery_timeout",
                        "attempts_exhausted",
                    )
                ),
                name="otp_failure_reason_check",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="pending",
                        failure_reason__isnull=True,
                        sent_at__isnull=True,
                        expires_at__isnull=True,
                        consumed_at__isnull=True,
                        failed_attempts=0,
                    )
                    | Q(
                        status="sent",
                        failure_reason__isnull=True,
                        sent_at__isnull=False,
                        expires_at__isnull=False,
                        consumed_at__isnull=True,
                        failed_attempts__lt=5,
                    )
                    | Q(
                        status="failed",
                        failure_reason__in=("delivery_failed", "delivery_timeout"),
                        sent_at__isnull=True,
                        expires_at__isnull=True,
                        failed_attempts=0,
                        consumed_at__isnull=True,
                    )
                    | Q(
                        status="failed",
                        failure_reason="attempts_exhausted",
                        sent_at__isnull=False,
                        expires_at__isnull=False,
                        failed_attempts=5,
                        consumed_at__isnull=True,
                    )
                    | Q(
                        status="consumed",
                        failure_reason__isnull=True,
                        sent_at__isnull=False,
                        expires_at__isnull=False,
                        consumed_at__isnull=False,
                        failed_attempts__lt=5,
                    )
                    | Q(
                        status="invalidated",
                        failure_reason__isnull=True,
                        consumed_at__isnull=True,
                        failed_attempts=0,
                        sent_at__isnull=True,
                        expires_at__isnull=True,
                    )
                    | Q(
                        status="invalidated",
                        failure_reason__isnull=True,
                        consumed_at__isnull=True,
                        failed_attempts__lt=5,
                        sent_at__isnull=False,
                        expires_at__isnull=False,
                    )
                    | Q(
                        status="expired",
                        failure_reason__isnull=True,
                        sent_at__isnull=False,
                        expires_at__isnull=False,
                        consumed_at__isnull=True,
                        failed_attempts__lt=5,
                    )
                ),
                name="otp_status_shape_check",
            ),
            models.CheckConstraint(
                condition=Q(expires_at__isnull=True)
                | Q(sent_at__isnull=False, expires_at__gt=F("sent_at")),
                name="otp_expiry_after_sent_check",
            ),
        ]

    _ALLOWED_TRANSITIONS = {
        Status.PENDING: {Status.SENT, Status.FAILED, Status.INVALIDATED},
        Status.SENT: {
            Status.FAILED,
            Status.CONSUMED,
            Status.INVALIDATED,
            Status.EXPIRED,
        },
        Status.FAILED: set(),
        Status.CONSUMED: set(),
        Status.INVALIDATED: set(),
        Status.EXPIRED: set(),
    }

    def transition_to(self, new_status, **changes):
        """Validate and apply an in-memory state transition.

        Callers persist it inside the OTP service transaction while holding
        the phone throttle row and this challenge row lock.
        """
        if new_status not in self._ALLOWED_TRANSITIONS.get(self.status, set()):
            raise ValueError(f"Invalid OTP state transition: {self.status} -> {new_status}")
        allowed_fields = {
            "failure_reason", "sent_at", "expires_at", "failed_attempts", "consumed_at"
        }
        if changes.keys() - allowed_fields:
            raise ValueError("Unsupported OTP transition field.")
        candidate = {
            field: getattr(self, field)
            for field in allowed_fields
        }
        candidate.update(changes)
        if type(candidate["failed_attempts"]) is not int or not 0 <= candidate["failed_attempts"] <= 5:
            raise ValueError("OTP failed attempt count must be between zero and five.")
        reason = candidate["failure_reason"]
        sent = candidate["sent_at"]
        expires = candidate["expires_at"]
        consumed = candidate["consumed_at"]
        attempts = candidate["failed_attempts"]
        if expires is not None and (sent is None or expires <= sent):
            raise ValueError("OTP expiry must follow its sent timestamp.")
        valid = (
            (new_status == self.Status.SENT and reason is None and sent is not None and expires is not None and consumed is None and attempts < 5)
            or (new_status == self.Status.FAILED and reason in {self.FailureReason.DELIVERY_FAILED, self.FailureReason.DELIVERY_TIMEOUT} and sent is None and expires is None and consumed is None and attempts == 0)
            or (new_status == self.Status.FAILED and reason == self.FailureReason.ATTEMPTS_EXHAUSTED and sent is not None and expires is not None and consumed is None and attempts == 5)
            or (new_status == self.Status.CONSUMED and reason is None and sent is not None and expires is not None and consumed is not None and attempts < 5)
            or (new_status == self.Status.EXPIRED and reason is None and sent is not None and expires is not None and consumed is None and attempts < 5)
            or (new_status == self.Status.INVALIDATED and reason is None and consumed is None and ((sent is None and expires is None and attempts == 0) or (sent is not None and expires is not None and attempts < 5)))
        )
        if not valid:
            raise ValueError(f"Invalid field combination for OTP state: {new_status}.")
        for field, value in candidate.items():
            setattr(self, field, value)
        self.status = new_status

    def __str__(self):
        return f"OTP challenge {self.pk} ({self.status})"


class PhoneOTPThrottle(models.Model):
    """Per-phone/IP mutex and bounded rolling-window event ledger."""

    class Scope(models.TextChoices):
        PHONE = "phone", "Phone issuance"
        REQUEST_IP = "request_ip", "Request IP issuance"
        VERIFY_IP = "verify_ip", "Verification IP"

    scope = models.CharField(max_length=10, choices=Scope.choices)
    phone_number = models.CharField(
        max_length=16,
        null=True,
        blank=True,
        validators=[phone_number_validator],
    )
    ip_fingerprint = models.CharField(max_length=64, null=True, blank=True)
    event_timestamps = models.JSONField(default=list)
    next_generation = models.PositiveBigIntegerField(null=True, blank=True)
    last_activated_generation = models.PositiveBigIntegerField(null=True, blank=True)
    active_generation = models.PositiveBigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_activity_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(fields=("last_activity_at",), name="otp_throttle_idle_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("phone_number",),
                condition=Q(scope="phone"),
                name="otp_throttle_phone_uniq",
            ),
            models.UniqueConstraint(
                fields=("scope", "ip_fingerprint"),
                condition=Q(scope__in=("request_ip", "verify_ip")),
                name="otp_throttle_ip_uniq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        scope="phone",
                        phone_number__isnull=False,
                        ip_fingerprint__isnull=True,
                        next_generation__isnull=False,
                        last_activated_generation__isnull=False,
                    )
                    | Q(
                        scope__in=("request_ip", "verify_ip"),
                        phone_number__isnull=True,
                        ip_fingerprint__isnull=False,
                        next_generation__isnull=True,
                        last_activated_generation__isnull=True,
                        active_generation__isnull=True,
                    )
                ),
                name="otp_throttle_scope_shape_check",
            ),
            models.CheckConstraint(
            condition=Q(active_generation__isnull=True)
            | Q(active_generation__gt=0, active_generation__lte=F("last_activated_generation")),
                name="otp_throttle_active_gen_check",
            ),
            models.CheckConstraint(
                condition=Q(last_activated_generation__isnull=True)
                | Q(last_activated_generation__lte=F("next_generation")),
                name="otp_throttle_gen_order_check",
            ),
        ]

    def __str__(self):
        return f"OTP throttle {self.scope}"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone_number, password=None, **extra_fields):
        if not phone_number:
            raise ValueError("A phone number is required.")

        phone_number = normalize_iranian_mobile(phone_number)

        user = self.model(
            phone_number=phone_number,
            **extra_fields,
        )

        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.full_clean()
        user.save(using=self._db)

        return user

    def create_user(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)

        return self._create_user(
            phone_number,
            password,
            **extra_fields,
        )

    def create_superuser(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if password is None or password == "":
            raise ValueError("Superusers must have a password.")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superusers must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusers must have is_superuser=True.")

        return self._create_user(
            phone_number,
            password,
            **extra_fields,
        )


class User(AbstractUser):
    username = None

    phone_number = models.CharField(
        max_length=16,
        unique=True,
        validators=[phone_number_validator],
        verbose_name="شماره موبایل",
    )

    phone_verified_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="زمان تأیید شماره موبایل",
    )

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = []

    class Meta(AbstractUser.Meta):
        permissions = [
            ("view_sensitive_customer_data", "Can view sensitive customer data"),
        ]

    def __str__(self):
        return self.phone_number


class StaffLoginThrottle(models.Model):
    """Rolling-window failed staff sign-in counter for one phone or client IP.

    Separate from PhoneOTPThrottle: different table, lock namespace and limits.
    Only failed credential attempts are recorded.
    """

    class Scope(models.TextChoices):
        PHONE = "phone", "Phone"
        IP = "ip", "Client IP fingerprint"

    scope = models.CharField(max_length=8, choices=Scope.choices)
    key = models.CharField(max_length=64)
    event_timestamps = models.JSONField(default=list)
    last_activity_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("scope", "key"), name="staff_login_throttle_uniq"),
            models.CheckConstraint(condition=Q(scope__in=("phone", "ip")), name="staff_login_scope_check"),
        ]


class SensitiveDataAccessAudit(models.Model):
    """Append-only record of one staff read of sensitive customer fields.

    Stores field names only, never the values. Immutability is enforced by a
    PostgreSQL trigger in the migration. Foreign keys use PROTECT.
    """

    class Context(models.TextChoices):
        CUSTOMER_LOOKUP = "customer_lookup", "Customer lookup"
        ORDER_SUPPORT = "order_support", "Order support"
        ADDRESS_REVIEW = "address_review", "Address review"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sensitive_data_accesses_performed",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sensitive_data_accesses_received",
    )
    context = models.CharField(max_length=32, choices=Context.choices)
    reason = models.CharField(max_length=255)
    accessed_fields = models.JSONField(default=list)
    accessed_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ("accessed_at", "id")
        indexes = [
            models.Index(fields=("customer", "accessed_at"), name="acc_sens_customer_time_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(context__in=("customer_lookup", "order_support", "address_review")), name="acc_sens_context_check"),
            models.CheckConstraint(condition=~Q(reason=""), name="acc_sens_reason_nonblank"),
        ]

    def delete(self, *args, **kwargs):
        raise ValidationError("رکورد دسترسی حساس قابل حذف نیست.")

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("رکورد دسترسی حساس قابل ویرایش نیست.")
        return super().save(*args, **kwargs)
