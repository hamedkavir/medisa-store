from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from accounts.phone_numbers import normalize_iranian_mobile


phone_number_validator = RegexValidator(
    regex=r"^\+[1-9]\d{7,14}$",
    message=_("شماره موبایل باید در قالب استاندارد E.164 باشد؛ برای مثال +989121234567."),
)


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

    def __str__(self):
        return self.phone_number