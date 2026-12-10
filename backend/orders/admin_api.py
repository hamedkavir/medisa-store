"""Read-only administration APIs for customer orders, order items and events."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError

from accounts.permissions import staff_permission
from orders.models import Order, OrderEvent, OrderItem


class AdminOrderListSerializer(serializers.ModelSerializer):
    customer_id = serializers.IntegerField(read_only=True)
    warehouse_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Order
        fields = (
            "id",
            "order_number",
            "customer_id",
            "warehouse_id",
            "payment_method",
            "status",
            "subtotal_toman",
            "discount_toman",
            "shipping_toman",
            "tax_toman",
            "total_toman",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AdminOrderDetailSerializer(AdminOrderListSerializer):
    cancelled_by_id = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta(AdminOrderListSerializer.Meta):
        fields = AdminOrderListSerializer.Meta.fields + (
            "confirmed_at",
            "cancelled_at",
            "cancellation_reason",
            "cancelled_by_id",
        )
        read_only_fields = fields


class AdminOrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.UUIDField(read_only=True)
    variant_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product_id",
            "variant_id",
            "product_name_snapshot",
            "brand_name_snapshot",
            "sku_snapshot",
            "variant_name_snapshot",
            "quantity",
            "unit_price_toman",
            "discount_toman",
            "line_total_toman",
            "created_at",
        )
        read_only_fields = fields


class AdminOrderEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrderEvent
        fields = ("id", "event_type", "reason", "actor_id", "created_at")
        read_only_fields = fields


class AdminOrderListView(generics.ListAPIView):
    serializer_class = AdminOrderListSerializer
    permission_classes = (staff_permission("orders.view_order"),)

    def get_queryset(self):
        queryset = Order.objects.select_related("customer", "warehouse").all()
        status_value = self.request.query_params.get("status")
        if status_value:
            valid = {choice for choice, _label in Order.Status.choices}
            if status_value not in valid:
                raise ValidationError({"status": "وضعیت سفارش نامعتبر است."})
            queryset = queryset.filter(status=status_value)
        method = self.request.query_params.get("payment_method")
        if method:
            valid = {choice for choice, _label in Order.PaymentMethod.choices}
            if method not in valid:
                raise ValidationError({"payment_method": "روش پرداخت نامعتبر است."})
            queryset = queryset.filter(payment_method=method)
        customer_id = self.request.query_params.get("customer_id")
        if customer_id:
            if not customer_id.isdecimal():
                raise ValidationError({"customer_id": "شناسه مشتری باید عددی باشد."})
            queryset = queryset.filter(customer_id=int(customer_id))
        order_number = self.request.query_params.get("order_number")
        if order_number:
            if not order_number.isdecimal():
                raise ValidationError({"order_number": "شماره سفارش باید عددی باشد."})
            queryset = queryset.filter(order_number=int(order_number))
        search = self.request.query_params.get("search", "").strip()
        if search:
            if not search.isdecimal():
                raise ValidationError({"search": "جست‌وجو فقط با شماره سفارش عددی پشتیبانی می‌شود."})
            queryset = queryset.filter(Q(order_number=int(search)))
        return queryset.order_by("-created_at", "-order_number")


class AdminOrderDetailView(generics.RetrieveAPIView):
    queryset = Order.objects.select_related("customer", "warehouse", "cancelled_by")
    serializer_class = AdminOrderDetailSerializer
    permission_classes = (staff_permission("orders.view_order"),)


class AdminOrderItemListView(generics.ListAPIView):
    serializer_class = AdminOrderItemSerializer
    permission_classes = (staff_permission("orders.view_orderitem"),)

    def get_queryset(self):
        get_object_or_404(Order, pk=self.kwargs["pk"])
        return OrderItem.objects.filter(order_id=self.kwargs["pk"]).order_by("created_at", "id")


class AdminOrderEventListView(generics.ListAPIView):
    serializer_class = AdminOrderEventSerializer
    permission_classes = (staff_permission("orders.view_orderevent"),)

    def get_queryset(self):
        get_object_or_404(Order, pk=self.kwargs["pk"])
        return (
            OrderEvent.objects.filter(order_id=self.kwargs["pk"])
            .select_related("actor")
            .order_by("created_at", "id")
        )
