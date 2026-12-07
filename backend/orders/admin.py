from django.contrib import admin

from orders.models import Order, OrderEvent, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in OrderItem._meta.fields)

    def has_add_permission(self, request, obj=None):
        return False


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    can_delete = False
    readonly_fields = tuple(field.name for field in OrderEvent._meta.fields)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer", "status", "payment_method", "total_toman", "warehouse", "created_at")
    list_filter = ("status", "payment_method", "warehouse")
    search_fields = ("=order_number", "customer__phone_number", "items__sku_snapshot")
    readonly_fields = tuple(field.name for field in Order._meta.fields)
    inlines = (OrderItemInline, OrderEventInline)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("orders.view_order")

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("orders.view_order")
