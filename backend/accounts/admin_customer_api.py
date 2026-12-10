"""Read-only customer administration API.

Sensitive customer fields are returned only after a durable audit record is
created. Any audit failure prevents the response from containing those fields.
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import staff_permission
from accounts.sensitive_data_audit import record_sensitive_data_access
from addresses.models import CustomerAddress
from orders.models import Order


User = get_user_model()


def _record_sensitive_read(*, request, customer, context, fields):
    reason = request.query_params.get("reason", "")
    try:
        record_sensitive_data_access(
            actor=request.user,
            customer=customer,
            context=context,
            reason=reason,
            fields=fields,
        )
    except DjangoPermissionDenied:
        raise PermissionDenied("اجازه مشاهده اطلاعات حساس مشتری را ندارید.")
    except DjangoValidationError as exc:
        raise ValidationError({"reason": exc.messages})
    except Exception as exc:
        # Fail closed: no sensitive serializer is evaluated after an audit error.
        error = APIException(
            "ثبت سوابق دسترسی به اطلاعات حساس انجام نشد؛ اطلاعات نمایش داده نشد."
        )
        error.status_code = 503
        raise error from exc


class AdminCustomerListSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "is_active",
            "date_joined",
            "phone_verified_at",
        )
        read_only_fields = fields


class AdminCustomerSafeDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "first_name", "last_name", "is_active", "date_joined", "last_login", "phone_verified_at")
        read_only_fields = fields


class AdminCustomerDetailSerializer(serializers.ModelSerializer):
    phone_number = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "first_name",
            "last_name",
            "is_active",
            "date_joined",
            "last_login",
            "phone_verified_at",
            "phone_number",
        )
        read_only_fields = fields


class AdminCustomerAddressSerializer(serializers.ModelSerializer):
    city_name = serializers.CharField(source="city.name", read_only=True)
    province_name = serializers.CharField(source="city.province.name", read_only=True)

    class Meta:
        model = CustomerAddress
        fields = (
            "id",
            "title",
            "recipient_first_name",
            "recipient_last_name",
            "recipient_phone",
            "province_name",
            "city_name",
            "postal_code",
            "district",
            "street",
            "plaque",
            "unit",
            "alley",
            "additional_info",
            "is_default",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class AdminCustomerListView(generics.ListAPIView):
    serializer_class = AdminCustomerListSerializer
    permission_classes = (staff_permission("accounts.view_user"),)

    def get_queryset(self):
        queryset = User.objects.filter(is_staff=False).order_by("-date_joined", "-pk")
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search) | Q(last_name__icontains=search)
            )
        active = self.request.query_params.get("is_active")
        if active is not None:
            if active.lower() not in ("true", "false"):
                raise ValidationError({"is_active": "مقدار باید true یا false باشد."})
            queryset = queryset.filter(is_active=(active.lower() == "true"))
        return queryset


class AdminCustomerDetailView(APIView):
    permission_classes = (staff_permission("accounts.view_user"),)

    def get(self, request, pk):
        customer = get_object_or_404(User, pk=pk, is_staff=False)
        include_sensitive = request.query_params.get("include_sensitive", "false").lower()
        if include_sensitive not in ("true", "false"):
            raise ValidationError({"include_sensitive": "مقدار باید true یا false باشد."})
        if include_sensitive == "true":
            # The audit helper independently enforces the sensitive-data permission.
            _record_sensitive_read(
                request=request,
                customer=customer,
                context="customer_lookup",
                fields=("phone_number",),
            )
            data = AdminCustomerDetailSerializer(customer).data
        else:
            data = AdminCustomerSafeDetailSerializer(customer).data
        return Response(data)


class AdminCustomerAddressListView(generics.ListAPIView):
    serializer_class = AdminCustomerAddressSerializer
    permission_classes = (
        staff_permission("addresses.view_customeraddress"),
        staff_permission("accounts.view_sensitive_customer_data"),
    )

    def get_queryset(self):
        return (
            CustomerAddress.objects.filter(user_id=self.kwargs["pk"])
            .select_related("city", "city__province")
            .order_by("-is_default", "-created_at", "-id")
        )

    def list(self, request, *args, **kwargs):
        customer = get_object_or_404(User, pk=self.kwargs["pk"], is_staff=False)
        _record_sensitive_read(
            request=request,
            customer=customer,
            context="address_review",
            fields=(
                "title",
                "recipient_first_name",
                "recipient_last_name",
                "recipient_phone",
                "province_name",
                "city_name",
                "postal_code",
                "district",
                "street",
                "plaque",
                "unit",
                "alley",
                "additional_info",
            ),
        )
        return super().list(request, *args, **kwargs)


class AdminCustomerOrderListView(generics.ListAPIView):
    permission_classes = (staff_permission("orders.view_order"),)

    def get_serializer_class(self):
        from orders.admin_api import AdminOrderListSerializer
        return AdminOrderListSerializer

    def get_queryset(self):
        get_object_or_404(User, pk=self.kwargs["pk"], is_staff=False)
        return (
            Order.objects.filter(customer_id=self.kwargs["pk"])
            .select_related("customer", "warehouse")
            .order_by("-created_at", "-order_number")
        )
