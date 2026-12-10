"""Staff-only inventory and warehouse administration API."""

import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import staff_permission
from catalog.models import ProductVariant
from inventory.models import (
    InventoryBalance,
    StockMovement,
    TransferReceipt,
    Warehouse,
    WarehouseTransfer,
    WarehouseTransferLine,
)
from inventory.services import (
    add_transfer_line,
    change_stock_condition,
    close_transfer_shortage,
    create_warehouse_transfer,
    dispatch_warehouse_transfer,
    receive_transfer_batch,
    record_stock_movement,
    remove_transfer_line,
    update_transfer_line,
    update_warehouse_transfer,
)


def _service_call(function, **kwargs):
    try:
        return function(**kwargs)
    except DjangoValidationError as exc:
        detail = getattr(exc, "message_dict", None)
        if detail is None:
            detail = {"detail": exc.messages}
        raise ValidationError(detail) from exc


def _permission(codename):
    return (staff_permission(codename),)


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = (
            "id", "code", "name", "is_active", "is_default",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        is_active = attrs.get(
            "is_active",
            self.instance.is_active if self.instance else True,
        )
        is_default = attrs.get(
            "is_default",
            self.instance.is_default if self.instance else False,
        )
        if is_default and not is_active:
            raise serializers.ValidationError(
                {"is_default": "انبار پیش‌فرض باید فعال باشد."}
            )
        return attrs

    def create(self, validated_data):
        instance = Warehouse(**validated_data)
        try:
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", {"detail": exc.messages})
            raise serializers.ValidationError(detail) from exc
        return instance

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", {"detail": exc.messages})
            raise serializers.ValidationError(detail) from exc
        return instance


class WarehouseListCreateView(generics.ListCreateAPIView):
    serializer_class = WarehouseSerializer

    def get_queryset(self):
        queryset = Warehouse.objects.all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(code__icontains=search) | Q(name__icontains=search)
            )
        active = self.request.query_params.get("is_active")
        if active is not None:
            if active.lower() not in ("true", "false"):
                raise ValidationError(
                    {"is_active": "مقدار باید true یا false باشد."}
                )
            queryset = queryset.filter(is_active=active.lower() == "true")
        return queryset.order_by("name", "pk")

    def get_permissions(self):
        codename = (
            "inventory.add_warehouse"
            if self.request.method == "POST"
            else "inventory.view_warehouse"
        )
        return [permission() for permission in _permission(codename)]


class WarehouseDetailView(APIView):
    def get_permissions(self):
        codename = (
            "inventory.change_warehouse"
            if self.request.method in ("PATCH", "PUT")
            else "inventory.view_warehouse"
        )
        return [permission() for permission in _permission(codename)]

    def get(self, request, pk):
        warehouse = get_object_or_404(Warehouse, pk=pk)
        return Response(WarehouseSerializer(warehouse).data)

    def patch(self, request, pk):
        warehouse = get_object_or_404(Warehouse, pk=pk)
        serializer = WarehouseSerializer(
            warehouse, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        return Response(WarehouseSerializer(updated).data)


class InventoryBalanceSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    product_name = serializers.CharField(source="product_variant.product.name", read_only=True)
    sku = serializers.CharField(source="product_variant.sku", read_only=True)
    available_quantity = serializers.IntegerField(read_only=True)
    physical_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = InventoryBalance
        fields = (
            "id", "warehouse", "warehouse_code", "warehouse_name",
            "product_variant", "product_name", "sku",
            "sellable_quantity", "quarantine_quantity", "damaged_quantity",
            "reserved_quantity", "available_quantity", "physical_quantity",
            "updated_at",
        )
        read_only_fields = fields


class InventoryBalanceListView(generics.ListAPIView):
    serializer_class = InventoryBalanceSerializer
    permission_classes = _permission("inventory.view_inventorybalance")

    def get_queryset(self):
        queryset = InventoryBalance.objects.select_related(
            "warehouse", "product_variant", "product_variant__product"
        )
        params = self.request.query_params
        if params.get("warehouse"):
            queryset = queryset.filter(warehouse_id=params["warehouse"])
        if params.get("product_variant"):
            queryset = queryset.filter(product_variant_id=params["product_variant"])
        if params.get("sku"):
            queryset = queryset.filter(product_variant__sku__icontains=params["sku"])
        if params.get("search"):
            term = params["search"].strip()
            queryset = queryset.filter(
                Q(product_variant__sku__icontains=term)
                | Q(product_variant__product__name__icontains=term)
            )
        return queryset.order_by("warehouse__name", "product_variant__sku", "pk")


class StockMovementSerializer(serializers.ModelSerializer):
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    sku = serializers.CharField(source="product_variant.sku", read_only=True)

    class Meta:
        model = StockMovement
        fields = (
            "id", "warehouse", "warehouse_code", "product_variant", "sku",
            "stock_condition", "movement_type", "quantity_delta",
            "idempotency_key", "reason", "actor", "created_at",
        )
        read_only_fields = fields


class StockMovementListView(generics.ListAPIView):
    serializer_class = StockMovementSerializer
    permission_classes = _permission("inventory.view_stockmovement")

    def get_queryset(self):
        queryset = StockMovement.objects.select_related(
            "warehouse", "product_variant", "actor"
        )
        params = self.request.query_params
        for parameter, field in (
            ("warehouse", "warehouse_id"),
            ("product_variant", "product_variant_id"),
            ("movement_type", "movement_type"),
            ("stock_condition", "stock_condition"),
        ):
            if params.get(parameter):
                queryset = queryset.filter(**{field: params[parameter]})
        return queryset.order_by("-created_at", "-pk")


class RecordStockMovementSerializer(serializers.Serializer):
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    product_variant = serializers.PrimaryKeyRelatedField(queryset=ProductVariant.objects.filter(is_active=True))
    stock_condition = serializers.ChoiceField(choices=StockMovement.StockCondition.choices)
    movement_type = serializers.ChoiceField(choices=(
        (StockMovement.MovementType.RECEIPT, "ورود کالا"),
        (StockMovement.MovementType.RETURN, "برگشت کالا"),
        (StockMovement.MovementType.ADJUSTMENT, "اصلاح موجودی"),
        (StockMovement.MovementType.DISPOSAL, "اسقاط کالا"),
    ))
    quantity_delta = serializers.IntegerField()
    idempotency_key = serializers.UUIDField()
    reason = serializers.CharField(max_length=255, allow_blank=False, trim_whitespace=True)

    def validate_quantity_delta(self, value):
        if isinstance(value, bool) or value == 0:
            raise serializers.ValidationError("مقدار گردش موجودی نمی‌تواند صفر باشد.")
        movement_type = self.initial_data.get("movement_type")
        if movement_type in (
            StockMovement.MovementType.RECEIPT,
            StockMovement.MovementType.RETURN,
        ) and value < 0:
            raise serializers.ValidationError("ورود و برگشت کالا باید مقدار مثبت داشته باشد.")
        if movement_type == StockMovement.MovementType.DISPOSAL and value > 0:
            raise serializers.ValidationError("مقدار اسقاط کالا باید منفی باشد.")
        return value


class RecordStockMovementView(APIView):
    permission_classes = _permission("inventory.record_stock_movement")

    def post(self, request):
        serializer = RecordStockMovementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        movement, created = _service_call(
            record_stock_movement,
            **serializer.validated_data,
            actor=request.user,
        )
        return Response(
            {"movement": StockMovementSerializer(movement).data, "created": created},
            status=201 if created else 200,
        )


class ChangeStockConditionSerializer(serializers.Serializer):
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    product_variant = serializers.PrimaryKeyRelatedField(queryset=ProductVariant.objects.filter(is_active=True))
    source_condition = serializers.ChoiceField(choices=StockMovement.StockCondition.choices)
    destination_condition = serializers.ChoiceField(choices=StockMovement.StockCondition.choices)
    quantity = serializers.IntegerField(min_value=1)
    idempotency_key = serializers.UUIDField()
    reason = serializers.CharField(max_length=200, allow_blank=True, required=False, default="")


class ChangeStockConditionView(APIView):
    permission_classes = _permission("inventory.change_stock_condition")

    def post(self, request):
        serializer = ChangeStockConditionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = _service_call(
            change_stock_condition,
            **serializer.validated_data,
            actor=request.user,
        )
        source, destination, created = result
        return Response(
            {
                "source_movement": StockMovementSerializer(source).data,
                "destination_movement": StockMovementSerializer(destination).data,
                "created": created,
            },
            status=201 if created else 200,
        )


class WarehouseTransferLineReadSerializer(serializers.ModelSerializer):
    sku = serializers.CharField(source="product_variant.sku", read_only=True)
    product_name = serializers.CharField(source="product_variant.product.name", read_only=True)
    remaining_quantity = serializers.SerializerMethodField()

    class Meta:
        model = WarehouseTransferLine
        fields = (
            "id", "product_variant", "sku", "product_name", "quantity",
            "dispatched_quantity", "received_quantity", "shortage_quantity",
            "remaining_quantity",
        )

    def get_remaining_quantity(self, obj):
        return (
            obj.dispatched_quantity
            - obj.received_quantity
            - obj.shortage_quantity
        )


class TransferReceiptReadSerializer(serializers.ModelSerializer):
    lines = serializers.SerializerMethodField()
    class Meta:
        model = TransferReceipt
        fields = (
            "id", "idempotency_key", "received_by", "received_at", "notes", "lines",
        )

    def get_lines(self, obj):
        return [
            {
                "transfer_line": str(line.transfer_line_id),
                "sku": line.transfer_line.product_variant.sku,
                "stock_condition": line.stock_condition,
                "quantity_received": line.quantity_received,
            }
            for line in obj.lines.select_related(
                "transfer_line__product_variant"
            ).all()
        ]


class WarehouseTransferReadSerializer(serializers.ModelSerializer):
    source_warehouse_name = serializers.CharField(source="source_warehouse.name", read_only=True)
    destination_warehouse_name = serializers.CharField(source="destination_warehouse.name", read_only=True)
    lines = WarehouseTransferLineReadSerializer(many=True, read_only=True)
    receipts = TransferReceiptReadSerializer(many=True, read_only=True)

    class Meta:
        model = WarehouseTransfer
        fields = (
            "id", "code", "source_warehouse", "source_warehouse_name",
            "destination_warehouse", "destination_warehouse_name", "status",
            "created_by", "created_at", "updated_at", "dispatched_at",
            "closed_at", "closed_by", "notes", "lines", "receipts",
        )


class WarehouseTransferCreateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32, trim_whitespace=True)
    source_warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    destination_warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.filter(is_active=True))
    notes = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["source_warehouse"].pk == attrs["destination_warehouse"].pk:
            raise serializers.ValidationError(
                {"destination_warehouse": "انبار مبدأ و مقصد باید متفاوت باشند."}
            )
        return attrs


class WarehouseTransferListCreateView(generics.ListCreateAPIView):
    serializer_class = WarehouseTransferReadSerializer

    def get_queryset(self):
        queryset = WarehouseTransfer.objects.select_related(
            "source_warehouse", "destination_warehouse", "created_by", "closed_by"
        ).prefetch_related(
            "lines__product_variant__product",
            "receipts__received_by",
            "receipts__lines__transfer_line__product_variant",
        )
        params = self.request.query_params
        if params.get("status"):
            queryset = queryset.filter(status=params["status"])
        if params.get("warehouse"):
            queryset = queryset.filter(
                Q(source_warehouse_id=params["warehouse"])
                | Q(destination_warehouse_id=params["warehouse"])
            )
        if params.get("search"):
            queryset = queryset.filter(code__icontains=params["search"].strip())
        return queryset.order_by("-created_at", "-pk")

    def get_permissions(self):
        codename = (
            "inventory.add_warehousetransfer"
            if self.request.method == "POST"
            else "inventory.view_warehousetransfer"
        )
        return [permission() for permission in _permission(codename)]

    def create(self, request, *args, **kwargs):
        serializer = WarehouseTransferCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        transfer = _service_call(
            create_warehouse_transfer,
            **serializer.validated_data,
            created_by=request.user,
        )
        transfer = self.get_queryset().get(pk=transfer.pk)
        return Response(WarehouseTransferReadSerializer(transfer).data, status=201)


class WarehouseTransferDetailView(APIView):
    def get_permissions(self):
        codename = (
            "inventory.change_warehousetransfer"
            if self.request.method == "PATCH"
            else "inventory.view_warehousetransfer"
        )
        return [permission() for permission in _permission(codename)]

    def get_queryset(self):
        return WarehouseTransfer.objects.select_related(
            "source_warehouse", "destination_warehouse", "created_by", "closed_by"
        ).prefetch_related(
            "lines__product_variant__product",
            "receipts__received_by",
            "receipts__lines__transfer_line__product_variant",
        )

    def get(self, request, pk):
        transfer = get_object_or_404(self.get_queryset(), pk=pk)
        return Response(WarehouseTransferReadSerializer(transfer).data)

    def patch(self, request, pk):
        transfer = get_object_or_404(self.get_queryset(), pk=pk)
        if transfer.status != WarehouseTransfer.Status.DRAFT:
            raise ValidationError("فقط سند پیش‌نویس قابل ویرایش است.")
        if set(request.data.keys()) != {"notes"}:
            raise ValidationError({"detail": "فقط یادداشت سند پیش‌نویس قابل ویرایش است."})
        serializer = serializers.Serializer(data=request.data)
        serializer.fields["notes"] = serializers.CharField(
            allow_blank=True, max_length=5000
        )
        serializer.is_valid(raise_exception=True)
        transfer = _service_call(
            update_warehouse_transfer,
            transfer_id=transfer.pk,
            notes=serializer.validated_data["notes"],
        )
        return Response(WarehouseTransferReadSerializer(transfer).data)


class WarehouseTransferLineListCreateView(APIView):
    def get_permissions(self):
        codename = (
            "inventory.change_warehousetransfer"
            if self.request.method == "POST"
            else "inventory.view_warehousetransfer"
        )
        return [permission() for permission in _permission(codename)]

    def get(self, request, transfer_id):
        transfer = get_object_or_404(WarehouseTransfer, pk=transfer_id)
        lines = transfer.lines.select_related("product_variant__product")
        return Response(WarehouseTransferLineReadSerializer(lines, many=True).data)

    def post(self, request, transfer_id):
        serializer = serializers.Serializer(data=request.data)
        serializer.fields["product_variant"] = serializers.PrimaryKeyRelatedField(
            queryset=ProductVariant.objects.filter(is_active=True)
        )
        serializer.fields["quantity"] = serializers.IntegerField(min_value=1)
        serializer.is_valid(raise_exception=True)
        line = _service_call(
            add_transfer_line,
            transfer_id=transfer_id,
            **serializer.validated_data,
        )
        line = WarehouseTransferLine.objects.select_related(
            "product_variant__product"
        ).get(pk=line.pk)
        return Response(WarehouseTransferLineReadSerializer(line).data, status=201)


class WarehouseTransferLineDetailView(APIView):
    permission_classes = _permission("inventory.change_warehousetransfer")

    def patch(self, request, transfer_id, line_id):
        serializer = serializers.Serializer(data=request.data)
        serializer.fields["quantity"] = serializers.IntegerField(min_value=1)
        serializer.is_valid(raise_exception=True)
        line = _service_call(
            update_transfer_line,
            transfer_id=transfer_id,
            line_id=line_id,
            quantity=serializer.validated_data["quantity"],
        )
        line = WarehouseTransferLine.objects.select_related(
            "product_variant__product"
        ).get(pk=line.pk)
        return Response(WarehouseTransferLineReadSerializer(line).data)

    def delete(self, request, transfer_id, line_id):
        _service_call(
            remove_transfer_line,
            transfer_id=transfer_id,
            line_id=line_id,
        )
        return Response(status=204)


class WarehouseTransferDispatchView(APIView):
    permission_classes = _permission("inventory.dispatch_warehousetransfer")

    def post(self, request, transfer_id):
        transfer, created = _service_call(
            dispatch_warehouse_transfer,
            transfer_id=transfer_id,
            actor=request.user,
        )
        transfer = WarehouseTransfer.objects.select_related(
            "source_warehouse", "destination_warehouse", "created_by", "closed_by"
        ).prefetch_related("lines__product_variant__product").get(pk=transfer.pk)
        return Response(
            {"transfer": WarehouseTransferReadSerializer(transfer).data, "created": created},
            status=200,
        )


class TransferReceiptCreateSerializer(serializers.Serializer):
    idempotency_key = serializers.UUIDField()
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    lines = serializers.ListField(
        child=serializers.DictField(), allow_empty=False
    )

    def validate_lines(self, value):
        normalized = []
        required = {"transfer_line_id", "stock_condition", "quantity_received"}
        for item in value:
            if set(item) != required:
                raise serializers.ValidationError(
                    "هر قلم باید شناسه قلم انتقال، وضعیت و تعداد دریافتی داشته باشد."
                )
            try:
                line_id = uuid.UUID(str(item["transfer_line_id"]))
            except (TypeError, ValueError, AttributeError):
                raise serializers.ValidationError("شناسه قلم انتقال معتبر نیست.")
            condition = item["stock_condition"]
            if condition not in dict(StockMovement.StockCondition.choices):
                raise serializers.ValidationError("وضعیت موجودی دریافتی نامعتبر است.")
            quantity = item["quantity_received"]
            if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
                raise serializers.ValidationError("تعداد دریافتی باید عدد صحیح مثبت باشد.")
            normalized.append({
                "transfer_line_id": line_id,
                "stock_condition": condition,
                "quantity_received": quantity,
            })
        return normalized


class WarehouseTransferReceiptListCreateView(APIView):
    def get_permissions(self):
        codename = (
            "inventory.receive_warehousetransfer"
            if self.request.method == "POST"
            else "inventory.view_warehousetransfer"
        )
        return [permission() for permission in _permission(codename)]

    def get(self, request, transfer_id):
        transfer = get_object_or_404(WarehouseTransfer, pk=transfer_id)
        receipts = transfer.receipts.select_related("received_by").prefetch_related(
            "lines__transfer_line__product_variant"
        )
        return Response(TransferReceiptReadSerializer(receipts, many=True).data)

    def post(self, request, transfer_id):
        serializer = TransferReceiptCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt, created = _service_call(
            receive_transfer_batch,
            transfer_id=uuid.UUID(str(transfer_id)),
            idempotency_key=serializer.validated_data["idempotency_key"],
            received_by=request.user,
            lines=serializer.validated_data["lines"],
            notes=serializer.validated_data["notes"],
        )
        receipt = TransferReceipt.objects.select_related(
            "received_by"
        ).prefetch_related(
            "lines__transfer_line__product_variant"
        ).get(pk=receipt.pk)
        return Response(
            {"receipt": TransferReceiptReadSerializer(receipt).data, "created": created},
            status=201 if created else 200,
        )


class WarehouseTransferCloseShortageView(APIView):
    permission_classes = _permission("inventory.close_warehousetransfer_shortage")

    def post(self, request, transfer_id):
        transfer, closed = _service_call(
            close_transfer_shortage,
            transfer_id=uuid.UUID(str(transfer_id)),
            actor=request.user,
        )
        transfer = WarehouseTransfer.objects.select_related(
            "source_warehouse", "destination_warehouse", "created_by", "closed_by"
        ).prefetch_related("lines__product_variant__product").get(pk=transfer.pk)
        return Response(
            {"transfer": WarehouseTransferReadSerializer(transfer).data, "closed": closed}
        )
