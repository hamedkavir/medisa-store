from django.contrib import admin

from addresses.models import CustomerAddress


@admin.register(CustomerAddress)
class CustomerAddressAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "recipient_first_name",
        "recipient_last_name",
        "city",
        "is_default",
        "created_at",
    )
    list_filter = ("is_default", "city__province", "city")
    search_fields = (
        "user__phone_number",
        "recipient_first_name",
        "recipient_last_name",
        "recipient_phone",
        "postal_code",
        "district",
        "street",
    )
    list_select_related = ("user", "city", "city__province")
    readonly_fields = ("created_at", "updated_at")
