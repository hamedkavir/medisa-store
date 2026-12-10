"""Read-only staff queue for card-transfer submissions.

Receipt files and card-transfer evidence remain available only through the
existing private, permission-gated receipt endpoint.
"""

from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError

from accounts.permissions import staff_permission
from payments.models import CardTransferSubmission


class AdminCardTransferQueueSerializer(serializers.ModelSerializer):
    payment_id = serializers.UUIDField(read_only=True)
    order_id = serializers.UUIDField(source="payment.order_id", read_only=True)
    order_number = serializers.IntegerField(source="payment.order.order_number", read_only=True)
    review_status = serializers.SerializerMethodField()

    class Meta:
        model = CardTransferSubmission
        fields = (
            "id", "payment_id", "order_id", "order_number",
            "review_status", "approved", "created_at", "reviewed_at",
        )
        read_only_fields = fields

    def get_review_status(self, obj):
        if obj.approved is None:
            return "pending"
        return "approved" if obj.approved else "rejected"


class AdminCardTransferQueueView(generics.ListAPIView):
    serializer_class = AdminCardTransferQueueSerializer
    permission_classes = (staff_permission("payments.view_cardtransfersubmission"),)

    def get_queryset(self):
        queryset = CardTransferSubmission.objects.select_related(
            "payment", "payment__order"
        )
        params = self.request.query_params

        review_status = params.get("review_status")
        if review_status:
            if review_status not in {"pending", "approved", "rejected"}:
                raise ValidationError({"review_status": "وضعیت بررسی نامعتبر است."})
            if review_status == "pending":
                queryset = queryset.filter(approved__isnull=True)
            elif review_status == "approved":
                queryset = queryset.filter(approved=True)
            else:
                queryset = queryset.filter(approved=False)

        order_number = params.get("order_number")
        if order_number:
            if not order_number.isdecimal():
                raise ValidationError({"order_number": "شماره سفارش باید عددی باشد."})
            queryset = queryset.filter(payment__order__order_number=int(order_number))

        parsed_bounds = {}
        for parameter, lookup in (
            ("created_after", "created_at__gte"),
            ("created_before", "created_at__lte"),
        ):
            raw = params.get(parameter)
            if raw:
                try:
                    value = serializers.DateTimeField().run_validation(raw)
                except ValidationError:
                    raise ValidationError({parameter: "تاریخ باید ISO 8601 معتبر باشد."})
                parsed_bounds[parameter] = value
                queryset = queryset.filter(**{lookup: value})

        if (
            "created_after" in parsed_bounds
            and "created_before" in parsed_bounds
            and parsed_bounds["created_after"] > parsed_bounds["created_before"]
        ):
            raise ValidationError({"created_before": "باید مساوی یا بعد از created_after باشد."})

        return queryset.order_by("-created_at", "-pk")
