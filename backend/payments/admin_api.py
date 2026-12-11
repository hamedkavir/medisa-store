"""Read-only administration APIs for payments and payment event history.

Gateway credentials, redirect URLs, idempotency keys, provider references,
private receipt metadata and card-transfer details are intentionally omitted.
"""

from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError

from accounts.permissions import staff_permission
from payments.models import Payment, PaymentEvent


class AdminPaymentListSerializer(serializers.ModelSerializer):
    order_id = serializers.UUIDField(read_only=True)
    order_number = serializers.IntegerField(source="order.order_number", read_only=True)
    payment_method = serializers.CharField(source="order.payment_method", read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)

    class Meta:
        model = Payment
        fields = (
            "id",
            "order_id",
            "order_number",
            "payment_method",
            "order_status",
            "attempt_number",
            "amount_toman",
            "status",
            "gateway",
            "initiation_started_at",
            "verified_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AdminPaymentDetailSerializer(AdminPaymentListSerializer):
    class Meta(AdminPaymentListSerializer.Meta):
        fields = AdminPaymentListSerializer.Meta.fields
        read_only_fields = fields


class AdminPaymentEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = PaymentEvent
        fields = (
            "id",
            "event_type",
            "outcome",
            "reason",
            "actor_id",
            "created_at",
        )
        read_only_fields = fields


class AdminPaymentListView(generics.ListAPIView):
    serializer_class = AdminPaymentListSerializer
    permission_classes = (staff_permission("payments.view_payment"),)

    def get_queryset(self):
        queryset = Payment.objects.select_related("order").all()
        status_value = self.request.query_params.get("status")
        if status_value:
            valid = {choice for choice, _label in Payment.Status.choices}
            if status_value not in valid:
                raise ValidationError({"status": "وضعیت پرداخت نامعتبر است."})
            queryset = queryset.filter(status=status_value)
        order_number = self.request.query_params.get("order_number")
        if order_number:
            if not order_number.isdecimal():
                raise ValidationError({"order_number": "شماره سفارش باید عددی باشد."})
            queryset = queryset.filter(order__order_number=int(order_number))
        order_id = self.request.query_params.get("order_id")
        if order_id:
            try:
                order_id = serializers.UUIDField().run_validation(order_id)
            except ValidationError:
                raise ValidationError({"order_id": "شناسه سفارش نامعتبر است."})
            queryset = queryset.filter(order_id=order_id)
        return queryset.order_by("-created_at", "attempt_number")


class AdminPaymentDetailView(generics.RetrieveAPIView):
    queryset = Payment.objects.select_related("order")
    serializer_class = AdminPaymentDetailSerializer
    permission_classes = (staff_permission("payments.view_payment"),)


class AdminPaymentEventListView(generics.ListAPIView):
    serializer_class = AdminPaymentEventSerializer
    permission_classes = (staff_permission("payments.view_paymentevent"),)

    def get_queryset(self):
        get_object_or_404(Payment, pk=self.kwargs["pk"])
        return (
            PaymentEvent.objects.filter(payment_id=self.kwargs["pk"])
            .select_related("actor")
            .order_by("created_at", "id")
        )
