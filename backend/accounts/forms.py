"""Django admin forms for the phone-number-based MEDISA ``User`` model.

Authentication policy: customers sign in with a mobile OTP and never have a
usable password; only staff and administrators use passwords. The forms
enforce it like this:

* the add form creates customers with an unusable password;
* the change form never edits the password hash, and demoting a staff user
  (removing "staff status") removes their superuser status and makes their
  password unusable;
* invariant: a user saved with ``is_staff=False`` always has
  ``is_superuser=False`` (Django treats the two flags independently, and a
  non-staff superuser would still hold every permission);
* promoting a customer to staff does not assign a password: an administrator
  sets one afterwards through the admin's dedicated change-password page,
  which ``UserAdmin`` only allows for staff accounts.

Both forms normalize the phone number with ``normalize_iranian_mobile`` inside
``clean_phone_number``. That hook runs *before* the model's own field
validation (``ModelForm._post_clean`` -> ``Model.full_clean``), so Persian
digits and Iranian local formats such as ``۰۹۱۲۱۲۳۴۵۶۷`` or ``0912 123 4567``
are converted to ``+989121234567`` before the E.164 validator and the
uniqueness check see them.
"""

from django import forms
from django.contrib.auth.forms import UserChangeForm
from django.utils.translation import gettext_lazy as _

from accounts.models import User
from accounts.phone_numbers import normalize_iranian_mobile


def _phone_number_field():
    """Build the form field that receives the *raw* phone number input.

    It deliberately has no ``max_length``: the model field allows 16
    characters (canonical E.164), but valid raw input such as
    ``+98 (912) 123-4567`` is longer, and length is enforced by
    ``normalize_iranian_mobile`` instead.
    """
    return forms.CharField(
        label=User._meta.get_field("phone_number").verbose_name,
        strip=True,
        widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel"}),
    )


class NormalizedPhoneNumberMixin:
    """Normalize ``phone_number`` before the model validates it."""

    def clean_phone_number(self):
        return normalize_iranian_mobile(self.cleaned_data["phone_number"])


class MedisaUserCreationForm(NormalizedPhoneNumberMixin, forms.ModelForm):
    """Admin "add user" form: creates a regular customer from a phone number.

    The form has no password, staff, superuser or permission fields, so none of
    them can be supplied (or tampered with) through the POST data. ``save()``
    always stores an *unusable* password via ``set_unusable_password()`` and
    forces ``is_staff`` and ``is_superuser`` to ``False``.

    Staff members get a password afterwards, through the admin's dedicated
    "change password" page; administrators are created with
    ``createsuperuser``.
    """

    phone_number = _phone_number_field()

    class Meta:
        model = User
        fields = ("phone_number",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone_number"].widget.attrs["autofocus"] = True

    def save(self, commit=True):
        # super().save(commit=False) also provides self.save_m2m for the admin.
        user = super().save(commit=False)
        user.set_unusable_password()
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
            self.save_m2m()
        return user


CUSTOMER_PASSWORD_HELP_TEXT = _(
    "مشتریان با رمز یک‌بارمصرف (OTP) پیامکی وارد می‌شوند و نباید رمز عبور داشته باشند. "
    "برای فعال‌کردن ورود با رمز عبور، وضعیت کارمند را فعال و فرم را ذخیره کنید."
)


class MedisaUserChangeForm(NormalizedPhoneNumberMixin, UserChangeForm):
    """Admin "change user" form.

    The password is a read-only hash display (inherited from
    ``UserChangeForm``) and is changed only through the admin's dedicated
    "change password" page. As defense in depth, ``_post_clean`` restores the
    stored hash even if the field were ever made editable.

    MEDISA invariant: ``is_staff=False`` implies ``is_superuser=False``. It is
    applied to the submitted data in ``clean()`` and again to the saved
    instance in ``save()``, so manipulated POST data cannot keep or grant
    superuser status to a non-staff user.
    """

    phone_number = _phone_number_field()

    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        password_field = self.fields.get("password")
        if password_field is not None and not self.instance.is_staff:
            # Django's help text links to the change-password page, which is
            # closed to non-staff users. Explain instead of showing a dead link.
            password_field.help_text = CUSTOMER_PASSWORD_HELP_TEXT

    def clean(self):
        cleaned_data = super().clean()
        if (
            "is_staff" in self.fields
            and "is_superuser" in self.fields
            and not cleaned_data.get("is_staff")
        ):
            # A non-staff user can never be a superuser, whatever was posted.
            cleaned_data["is_superuser"] = False
        return cleaned_data

    def _post_clean(self):
        super()._post_clean()
        if "password" in self.initial:
            self.instance.password = self.initial["password"]

    def save(self, commit=True):
        user = super().save(commit=False)
        if not user.is_staff:
            # Invariant: no superuser without staff status.
            user.is_superuser = False
            # Demotion: a user who was staff and no longer is must not keep a
            # usable password. Promotion never assigns one.
            if self.initial.get("is_staff"):
                user.set_unusable_password()
        if commit:
            user.save()
            self.save_m2m()
        return user