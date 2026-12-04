import unicodedata

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

from accounts.phone_numbers import normalize_iranian_mobile


_POSTAL_DIGIT_TRANSLATION = str.maketrans(
    {
        **{chr(0x06F0 + digit): str(digit) for digit in range(10)},
        **{chr(0x0660 + digit): str(digit) for digit in range(10)},
    }
)
_PERSIAN_TEXT_TRANSLATION = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک"})
_TEXT_FIELDS = (
    ("title", True),
    ("recipient_first_name", False),
    ("recipient_last_name", False),
    ("district", True),
    ("street", False),
    ("plaque", False),
    ("unit", True),
    ("alley", True),
    ("additional_info", True),
)


def normalize_postal_code(value):
    if not isinstance(value, str):
        raise ValidationError("Postal code must be a string.", code="invalid")
    return value.translate(_POSTAL_DIGIT_TRANSLATION).strip()


def normalize_address_text(value):
    """Normalize address text while preserving Persian ZWNJ characters."""
    if not isinstance(value, str):
        raise ValidationError("Address text must be a string.", code="invalid")

    normalized = unicodedata.normalize("NFC", value).translate(
        _PERSIAN_TEXT_TRANSLATION
    )
    prohibited = [
        character
        for character in normalized
        if unicodedata.category(character) == "Cc"
        or (
            unicodedata.category(character) == "Cf"
            and character != "\u200c"
        )
    ]
    if prohibited:
        raise ValidationError(
            "Address text contains a prohibited Unicode character.",
            code="invalid_character",
        )

    return " ".join(normalized.split())


class CustomerAddress(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="customer_addresses",
    )
    title = models.CharField(max_length=50, null=True, blank=True)
    recipient_first_name = models.CharField(max_length=100)
    recipient_last_name = models.CharField(max_length=100)
    recipient_phone = models.CharField(max_length=16, null=True, blank=True)
    city = models.ForeignKey(
        "locations.City",
        on_delete=models.PROTECT,
        related_name="customer_addresses",
    )
    postal_code = models.CharField(
        max_length=10,
        validators=[RegexValidator(r"\A[0-9]{10}\Z")],
    )
    district = models.CharField(max_length=100, null=True, blank=True)
    street = models.CharField(max_length=200)
    plaque = models.CharField(max_length=20)
    unit = models.CharField(max_length=20, null=True, blank=True)
    alley = models.CharField(max_length=200, null=True, blank=True)
    additional_info = models.CharField(max_length=500, null=True, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-is_default", "-created_at", "-id")
        constraints = [
            models.UniqueConstraint(
                fields=("user",),
                condition=Q(is_default=True),
                name="addr_user_default_uniq",
            ),
        ]

    def clean_fields(self, exclude=None):
        """Normalize address text, phone, and postal digits before validation."""
        excluded = set(exclude or ())

        if "postal_code" not in excluded and isinstance(self.postal_code, str):
            self.postal_code = normalize_postal_code(self.postal_code)

        if "recipient_phone" not in excluded and self.recipient_phone is not None:
            phone = self.recipient_phone
            if isinstance(phone, str):
                phone = phone.strip()
            if phone == "":
                self.recipient_phone = None
            else:
                try:
                    self.recipient_phone = normalize_iranian_mobile(phone)
                except ValidationError as error:
                    raise ValidationError({"recipient_phone": error}) from None

        for field_name, optional in _TEXT_FIELDS:
            if field_name in excluded:
                continue
            value = getattr(self, field_name)
            if value is None:
                continue
            if isinstance(value, str):
                try:
                    normalized = normalize_address_text(value)
                except ValidationError as error:
                    raise ValidationError({field_name: error}) from None
                setattr(
                    self,
                    field_name,
                    None if optional and not normalized else normalized,
                )

        super().clean_fields(exclude=exclude)

    def __str__(self):
        return f"{self.recipient_first_name} {self.recipient_last_name} — {self.city}"
