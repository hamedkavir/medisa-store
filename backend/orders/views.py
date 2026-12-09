import hashlib
import mimetypes
import uuid
from pathlib import PurePosixPath

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import FileResponse
from rest_framework import generics, serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import staff_permission
from addresses.permissions import IsActiveCustomer
from orders.models import CartItem, Order
from orders.serializers import CheckoutSerializer, OrderSerializer
from orders.services import cancel_order, create_checkout_order
from orders.cart_services import (
    add_cart_item,
    create_guest_cart,
    get_customer_cart,
    get_guest_cart,
    merge_guest_cart,
    remove_cart_item,
    set_cart_item_quantity,
)
from payments.gateways import GatewayInitiationInProgress, GatewayInitiationUnknown, GatewayUnavailable
from payments.models import CardTransferSubmission, Payment
from payments.services import (
    confirm_cod_order,
    create_payment_retry,
    initiate_online_payment,
    process_gateway_callback,
    record_cod_collection,
    resolve_ambiguous_payment_without_transaction,
    review_card_transfer,
    safe_payment_redirect_url,
    submit_card_transfer,
    void_cod_collection,
)


def _django_error(error):
    return serializers.ValidationError(getattr(error, "messages", [str(error)]))


def _idempotency_key(request):
    raw = request.headers.get("Idempotency-Key", "")
    try:
        return uuid.UUID(raw)
    except (ValueError, TypeError, AttributeError):
        raise serializers.ValidationError({"Idempotency-Key": "A valid UUID header is required."}) from None


def _order_payload(order, payment, *, created, request):
    order.refresh_from_db(fields=("status", "confirmed_at", "cancelled_at"))
    if payment:
        payment.refresh_from_db(fields=("status", "redirect_url"))
    return {
        "order": OrderSerializer(order, context={"request": request}).data,
        "payment": {
            "id": str(payment.pk),
            "attempt_number": payment.attempt_number,
            "status": payment.status,
            "amount_toman": payment.amount_toman,
            "redirect_url": safe_payment_redirect_url(order, payment),
        } if payment else None,
        "created": created,
    }


def _request_cart(request):
    guest_token = request.headers.get("X-MEDISA-GUEST-CART")
    if request.user.is_authenticated:
        return get_customer_cart(request.user)
    if not guest_token:
        raise serializers.ValidationError({"X-MEDISA-GUEST-CART": "A guest cart token is required."})
    return get_guest_cart(guest_token)


def _cart_payload(cart):
    items = CartItem.objects.filter(cart=cart).select_related("variant__product", "variant__product__brand").prefetch_related("variant__inventory_balances__warehouse", "variant__product__media", "variant__media").order_by("created_at", "id")
    output = []
    subtotal = 0
    for item in items:
        variant, product = item.variant, item.variant.product
        price = variant.effective_price_toman
        balances = [balance for balance in variant.inventory_balances.all() if balance.warehouse.is_active]
        available_quantity = sum(max(0, balance.sellable_quantity - balance.reserved_quantity) for balance in balances) if variant.is_active and product.is_active and product.is_published else 0
        media = next((m for m in product.media.all() if m.is_primary), None) or next(iter(product.media.all()), None)
        if media is None:
            media = next((m for m in variant.media.all() if m.is_primary), None) or next(iter(variant.media.all()), None)
        line_total = price * item.quantity
        subtotal += line_total
        output.append({
            "id": str(item.pk),
            "variant_id": str(variant.pk),
            "sku": variant.sku,
            "variant_name": variant.name,
            "product_id": str(product.pk),
            "product_slug": product.slug,
            "product_name": product.name,
            "brand_name": product.brand.name if product.brand_id else "",
            "quantity": item.quantity,
            "unit_price_toman": price,
            "line_total_toman": line_total,
            "available_quantity": available_quantity,
            "image": media.image.url if media else None,
        })
    return {"id": str(cart.pk), "items": output, "subtotal_toman": subtotal, "discount_toman": 0, "total_toman": subtotal}


class GuestCartCreateView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        cart, token = create_guest_cart()
        return Response({"cart_id": cart.pk, "guest_token": token}, status=status.HTTP_201_CREATED)


class CartItemWriteSerializer(serializers.Serializer):
    variant_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class CartItemQuantitySerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=100)


class CartView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request):
        try:
            cart = _request_cart(request)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response(_cart_payload(cart))

    def post(self, request):
        serializer = CartItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            cart = _request_cart(request)
            item = add_cart_item(cart_id=cart.pk, **serializer.validated_data)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response(_cart_payload(item.cart), status=status.HTTP_200_OK)


class CartItemDetailView(APIView):
    permission_classes = (AllowAny,)

    def patch(self, request, pk):
        serializer = CartItemQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            cart = _request_cart(request)
            set_cart_item_quantity(cart_id=cart.pk, item_id=pk, **serializer.validated_data)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response(_cart_payload(cart))

    def delete(self, request, pk):
        try:
            cart = _request_cart(request)
            remove_cart_item(cart_id=cart.pk, item_id=pk)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response(_cart_payload(cart))


class CartMergeView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)

    def post(self, request):
        token = request.headers.get("X-MEDISA-GUEST-CART")
        try:
            cart = merge_guest_cart(user=request.user, guest_token=token)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response(_cart_payload(cart))


class CheckoutView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order, payment, created = create_checkout_order(
                customer=request.user,
                address_id=serializer.validated_data["address_id"],
                payment_method=serializer.validated_data["payment_method"],
                idempotency_key=_idempotency_key(request),
            )
        except DjangoValidationError as error:
            raise _django_error(error) from None

        if order.payment_method == Order.PaymentMethod.ONLINE and payment.status == Payment.Status.PENDING:
            try:
                payment = initiate_online_payment(payment.pk)
            except GatewayInitiationInProgress:
                return Response({**_order_payload(order, payment, created=created, request=request), "detail": "درخواست پرداخت در حال انجام است."}, status=status.HTTP_202_ACCEPTED)
            except GatewayInitiationUnknown:
                payment.refresh_from_db()
                return Response({**_order_payload(order, payment, created=created, request=request), "detail": "نتیجه پرداخت نامشخص است و نیازمند بررسی است."}, status=status.HTTP_409_CONFLICT)
            except GatewayUnavailable:
                return Response(
                    {**_order_payload(order, payment, created=created, request=request), "detail": "درگاه پرداخت آنلاین پیکربندی نشده است یا موقتاً در دسترس نیست."},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            except DjangoValidationError as error:
                raise _django_error(error) from None

        if order.payment_method == Order.PaymentMethod.ONLINE and payment.status == Payment.Status.INITIATING:
            return Response({**_order_payload(order, payment, created=created, request=request), "detail": "درخواست پرداخت در حال انجام است."}, status=status.HTTP_202_ACCEPTED)
        if order.payment_method == Order.PaymentMethod.ONLINE and payment.status == Payment.Status.INITIATION_UNKNOWN:
            return Response({**_order_payload(order, payment, created=created, request=request), "detail": "نتیجه پرداخت نامشخص است و نیازمند بررسی است."}, status=status.HTTP_409_CONFLICT)

        return Response(
            _order_payload(order, payment, created=created, request=request),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class OrderListView(generics.ListAPIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)
    serializer_class = OrderSerializer

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related("items", "payments", "payments__transfer_submissions").order_by("-created_at", "-order_number")


class OrderDetailView(generics.RetrieveAPIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)
    serializer_class = OrderSerializer
    lookup_field = "pk"

    def get_queryset(self):
        return Order.objects.filter(customer=self.request.user).prefetch_related("items", "payments", "payments__transfer_submissions")


class OrderCancelView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)

    def post(self, request, pk):
        serializer = CancelOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order, changed = cancel_order(order_id=pk, actor=request.user, reason=serializer.validated_data["reason"])
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"order": OrderSerializer(order).data, "changed": changed})


class StaffOrderCancelView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("orders.cancel_preparing_order"))

    def post(self, request, pk):
        serializer = CancelOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order, changed = cancel_order(order_id=pk, actor=request.user, reason=serializer.validated_data["reason"])
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"order": OrderSerializer(order).data, "changed": changed})


class OnlinePaymentRetryView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)

    def post(self, request, pk):
        try:
            payment = create_payment_retry(order_id=pk, customer=request.user, idempotency_key=_idempotency_key(request))
            payment = initiate_online_payment(payment.pk)
        except GatewayInitiationInProgress:
            return Response({"status": Payment.Status.INITIATING, "detail": "درخواست پرداخت در حال انجام است."}, status=status.HTTP_202_ACCEPTED)
        except GatewayInitiationUnknown:
            return Response({"status": Payment.Status.INITIATION_UNKNOWN, "detail": "نتیجه پرداخت نامشخص است و نیازمند بررسی است."}, status=status.HTTP_409_CONFLICT)
        except GatewayUnavailable:
            return Response({"detail": "درگاه پرداخت آنلاین در دسترس نیست."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        order = Order.objects.get(pk=pk)
        payment.refresh_from_db(fields=("status", "redirect_url"))
        order.refresh_from_db(fields=("status", "confirmed_at", "cancelled_at"))
        return Response({
            "payment_id": payment.pk,
            "status": payment.status,
            "redirect_url": safe_payment_redirect_url(order, payment),
        })


class AmbiguousPaymentReconciliationView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("payments.reconcile_ambiguous_payment"))

    def post(self, request, payment_id):
        serializer = AmbiguousPaymentReconciliationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payment, changed = resolve_ambiguous_payment_without_transaction(
                payment_id=payment_id,
                actor=request.user,
                reason=serializer.validated_data["reason"],
                evidence_reference=serializer.validated_data["evidence_reference"],
            )
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"payment_id": payment.pk, "status": payment.status, "changed": changed})


class AmbiguousPaymentReconciliationSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, allow_blank=False)
    evidence_reference = serializers.CharField(max_length=160, allow_blank=False)


class CancelOrderSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, default="درخواست مشتری")


class CardTransferSerializer(serializers.Serializer):
    receipt_image = serializers.ImageField()
    source_card_last_four = serializers.RegexField(r"\A[0-9]{4}\Z")
    transferred_amount_toman = serializers.IntegerField(min_value=1)
    transferred_at = serializers.DateTimeField()


class CardTransferSubmissionView(APIView):
    permission_classes = (IsAuthenticated, IsActiveCustomer)
    parser_classes = (MultiPartParser, FormParser)

    def post(self, request, pk):
        serializer = CardTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        image = serializer.validated_data["receipt_image"]
        digest = hashlib.sha256(image.read()).hexdigest()
        image.seek(0)
        try:
            submission, created = submit_card_transfer(
                order_id=pk,
                customer=request.user,
                image=image,
                source_card_last_four=serializer.validated_data["source_card_last_four"],
                amount_toman=serializer.validated_data["transferred_amount_toman"],
                transferred_at=serializer.validated_data["transferred_at"],
                idempotency_key=_idempotency_key(request),
                receipt_sha256=digest,
            )
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"submission_id": submission.pk, "status": submission.payment.status, "created": created}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class GatewayCallbackView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request):
        try:
            payment, changed = process_gateway_callback(request.data)
        except GatewayUnavailable:
            return Response({"detail": "درگاه پرداخت پیکربندی نشده است."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"payment_id": payment.pk, "status": payment.status, "changed": changed})


class CardTransferReviewSerializer(serializers.Serializer):
    approved = serializers.BooleanField()
    reason = serializers.CharField(max_length=255, allow_blank=False)


class CardTransferReviewView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("payments.review_cardtransfersubmission"))

    def post(self, request, pk):
        serializer = CardTransferReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            submission, changed = review_card_transfer(submission_id=pk, actor=request.user, **serializer.validated_data)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"submission_id": submission.pk, "approved": submission.approved, "changed": changed})


class CardTransferReceiptView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("payments.review_cardtransfersubmission"))

    def get(self, request, pk):
        if not request.user.has_perm("payments.review_cardtransfersubmission"):
            raise PermissionDenied
        try:
            submission = CardTransferSubmission.objects.get(pk=pk)
        except CardTransferSubmission.DoesNotExist:
            return Response({"detail": "رسید پیدا نشد."}, status=status.HTTP_404_NOT_FOUND)
        response = FileResponse(submission.receipt_image.open("rb"), content_type=mimetypes.guess_type(PurePosixPath(submission.receipt_image.name).name)[0] or "application/octet-stream")
        response["Content-Disposition"] = f'inline; filename="receipt-{submission.pk}.img"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class CODConfirmView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("orders.confirm_cod_order"))

    def post(self, request, pk):
        try:
            order, changed = confirm_cod_order(order_id=pk, actor=request.user)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"order": OrderSerializer(order).data, "changed": changed})


class CODCollectionSerializer(serializers.Serializer):
    amount_toman = serializers.IntegerField(min_value=1)
    collected_at = serializers.DateTimeField()


class CODCollectionView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("payments.record_cod_collection"))

    def post(self, request, pk):
        serializer = CODCollectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            collection, created = record_cod_collection(payment_id=pk, actor=request.user, idempotency_key=_idempotency_key(request), **serializer.validated_data)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"collection_id": collection.pk, "amount_toman": collection.amount_toman, "created": created}, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class CODCollectionVoidSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, allow_blank=False)


class CODCollectionVoidView(APIView):
    permission_classes = (IsAuthenticated, staff_permission("payments.void_codcollection"))

    def post(self, request, pk):
        serializer = CODCollectionVoidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            collection, changed = void_cod_collection(collection_id=pk, actor=request.user, **serializer.validated_data)
        except DjangoValidationError as error:
            raise _django_error(error) from None
        return Response({"collection_id": collection.pk, "voided_at": collection.voided_at, "changed": changed})
