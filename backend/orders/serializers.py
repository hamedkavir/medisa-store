from urllib.parse import urlsplit

from rest_framework import serializers

from orders.models import Order, OrderItem
from payments.models import Payment


class CheckoutSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(min_value=1)
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = (
            "id", "product", "variant", "product_name_snapshot", "brand_name_snapshot",
            "product_image_snapshot", "sku_snapshot", "variant_name_snapshot",
            "specifications_snapshot", "quantity", "unit_price_toman",
            "discount_toman", "line_total_toman",
        )
        read_only_fields = fields


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    address = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()
    card_transfer_submissions = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id", "order_number", "status", "payment_method", "warehouse",
            "items", "address", "subtotal_toman", "discount_toman",
            "shipping_toman", "tax_toman", "total_toman", "created_at",
            "confirmed_at", "cancelled_at", "payments", "card_transfer_submissions",
        )
        read_only_fields = fields

    def get_address(self, order):
        return {
            "recipient_first_name": order.recipient_first_name,
            "recipient_last_name": order.recipient_last_name,
            "recipient_phone": order.recipient_phone,
            "province": order.province_name,
            "city": order.city_name,
            "district": order.district,
            "street": order.street,
            "plaque": order.plaque,
            "unit": order.unit,
            "alley": order.alley,
            "additional_info": order.additional_info,
            "postal_code": order.postal_code,
        }

    def get_payments(self, order):
        return [
            {
                "id": str(payment.pk),
                "attempt_number": payment.attempt_number,
                "amount_toman": payment.amount_toman,
                "status": payment.status,
                "gateway_reference": payment.gateway_reference,
                "created_at": payment.created_at,
                "can_retry": self._payment_can_retry(order, payment),
            }
            for payment in order.payments.order_by("attempt_number")
        ]

    @staticmethod
    def _payment_can_retry(order, payment):
        if order.status != Order.Status.PLACED or order.payment_method != Order.PaymentMethod.ONLINE:
            return False
        if payment.status in (Payment.Status.FAILED, Payment.Status.REJECTED, Payment.Status.EXPIRED):
            return True
        try:
            parsed = urlsplit(payment.redirect_url or "")
        except ValueError:
            parsed = None
        usable_redirect = parsed is not None and parsed.scheme == "https" and bool(parsed.netloc)
        return payment.status == Payment.Status.PENDING or (payment.status == Payment.Status.INITIATED and usable_redirect)

    def get_card_transfer_submissions(self, order):
        return [
            {
                "id": str(submission.pk),
                "payment_id": str(submission.payment_id),
                "source_card_last_four": submission.source_card_last_four,
                "transferred_amount_toman": submission.transferred_amount_toman,
                "transferred_at": submission.transferred_at,
                "approved": submission.approved,
                "created_at": submission.created_at,
            }
            for payment in order.payments.all()
            for submission in payment.transfer_submissions.all()
        ]
