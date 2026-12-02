from django.contrib import admin
from django.contrib.admin.utils import unquote
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils.decorators import method_decorator
from django.utils.translation import gettext_lazy as _
from django.views.decorators.debug import sensitive_post_parameters

from accounts.forms import MedisaUserChangeForm, MedisaUserCreationForm
from accounts.models import User
from accounts.phone_numbers import normalize_iranian_mobile


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Admin for the phone-number-based User model.

    Django's stock ``UserAdmin`` assumes a ``username`` field, so every option
    that mentions it (forms, fieldsets, list, search, ordering) is replaced.

    Customers authenticate with a mobile OTP, so the add form only asks for a
    phone number and creates a customer with an unusable password. Only staff
    may have a password: Django's dedicated change-password view is closed to
    non-staff users (see ``user_change_password``) and otherwise inherited
    unchanged, like password hashing and group/permission management.

    Invariant: a non-staff user is never a superuser. The change form enforces
    it; ``save_model`` repeats the check as a last line of defense.
    """

    form = MedisaUserChangeForm
    add_form = MedisaUserCreationForm

    ordering = ("-date_joined",)

    list_display = (
        "phone_number",
        "first_name",
        "last_name",
        "is_phone_verified",
        "is_staff",
        "is_active",
    )
    list_filter = ("is_staff", "is_superuser", "is_active", "groups")
    search_fields = ("phone_number", "first_name", "last_name", "email")

    fieldsets = (
        (None, {"fields": ("phone_number", "password")}),
        (_("اطلاعات شخصی"), {"fields": ("first_name", "last_name", "email")}),
        (_("تأیید شماره موبایل"), {"fields": ("phone_verified_at",)}),
        (
            _("مجوزها"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ),
            },
        ),
        (_("تاریخ‌های مهم"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone_number",),
            },
        ),
    )
    # System-maintained values: shown, but not editable by accident.
    readonly_fields = ("phone_verified_at", "last_login", "date_joined")
    filter_horizontal = ("groups", "user_permissions")

    @admin.display(
        description=_("شماره موبایل تأیید شده"),
        boolean=True,
        ordering="phone_verified_at",
    )
    def is_phone_verified(self, obj):
        return obj.phone_verified_at is not None

    def save_model(self, request, obj, form, change):
        # Last line of defense behind MedisaUserChangeForm: Django treats
        # is_superuser independently of is_staff, so never store the former
        # without the latter.
        if not obj.is_staff:
            obj.is_superuser = False
        super().save_model(request, obj, form, change)

    @method_decorator(sensitive_post_parameters())
    def user_change_password(self, request, id, *args, **kwargs):
        # Thin guard around Django's own view: it only decides whether the
        # request may proceed and then delegates, so none of Django's internals
        # are copied here. Customers authenticate with OTP and must not get a
        # password, so the dedicated password page is closed for non-staff
        # targets (for GET and POST alike). Unknown ids fall through to Django,
        # which answers 404.
        user = self.get_object(request, unquote(id))
        if user is not None and not user.is_staff:
            raise PermissionDenied(
                _("ورود با رمز عبور فقط برای حساب‌های کارمندی مجاز است.")
            )
        return super().user_change_password(request, id, *args, **kwargs)

    def get_search_results(self, request, queryset, search_term):
        # Stored numbers are canonical (+989121234567). If the search text is a
        # complete Iranian mobile number in any accepted format (for example
        # 09121234567 or ۰۹۱۲۱۲۳۴۵۶۷), search for its canonical form instead.
        try:
            search_term = normalize_iranian_mobile(search_term)
        except ValidationError:
            pass
        return super().get_search_results(request, queryset, search_term)