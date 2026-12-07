from django.contrib import admin

from .models import InventoryBalance, Warehouse


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "is_active",
        "is_default",
        "created_at",
    )
    list_filter = ("is_active", "is_default")
    search_fields = ("code", "name")
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(InventoryBalance)
class InventoryBalanceAdmin(admin.ModelAdmin):
    list_display = (
        "warehouse",
        "product_variant",
        "sellable_quantity",
        "reserved_quantity",
        "available_quantity_display",
        "quarantine_quantity",
        "damaged_quantity",
        "updated_at",
    )
    list_filter = ("warehouse",)
    search_fields = (
        "warehouse__code",
        "warehouse__name",
        "product_variant__sku",
    )

    # Every field is read-only to prevent balance changes outside
    # authorized inventory services and documents.
    readonly_fields = tuple(
        field.name for field in InventoryBalance._meta.fields
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="موجودی قابل سفارش")
    def available_quantity_display(self, obj):
        return obj.available_quantity
