"""Staff APIs for product variants and catalog media."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import staff_permission
from catalog.models import (
    Product,
    ProductMedia,
    ProductPrimaryMedia,
    ProductVariant,
    VariantMedia,
)


def _raise_model_validation(exc):
    detail = getattr(exc, "message_dict", None)
    if detail is None:
        detail = {"detail": exc.messages}
    raise ValidationError(detail) from exc


class AdminVariantWriteSerializer(serializers.ModelSerializer):
    product_id = serializers.UUIDField(read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    effective_price_toman = serializers.IntegerField(read_only=True)

    class Meta:
        model = ProductVariant
        fields = (
            "id", "product_id", "product_name", "sku", "name",
            "price_override_toman", "effective_price_toman", "is_active",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "product_id", "product_name", "effective_price_toman",
            "is_active", "created_at", "updated_at",
        )

    def validate_sku(self, value):
        queryset = ProductVariant.objects.filter(sku__iexact=value)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("این SKU قبلاً ثبت شده است.")
        return value

    def create(self, validated_data):
        product = self.context["product"]
        try:
            with transaction.atomic():
                instance = ProductVariant(product=product, **validated_data)
                instance.full_clean()
                instance.save()
        except DjangoValidationError as exc:
            _raise_model_validation(exc)
        except IntegrityError as exc:
            raise ValidationError({"sku": "این SKU قبلاً ثبت شده است."}) from exc
        return instance


class AdminVariantUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        # SKU is immutable after creation; product ownership is never writable.
        fields = ("name", "price_override_toman")

    def to_internal_value(self, data):
        forbidden = {"sku", "product", "product_id"} & set(data.keys())
        if forbidden:
            raise serializers.ValidationError({
                field: "این فیلد پس از ایجاد مدل کالا قابل تغییر نیست."
                for field in sorted(forbidden)
            })
        return super().to_internal_value(data)

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            _raise_model_validation(exc)
        return instance


class AdminVariantReadSerializer(serializers.ModelSerializer):
    product_id = serializers.UUIDField(read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    effective_price_toman = serializers.IntegerField(read_only=True)

    class Meta:
        model = ProductVariant
        fields = (
            "id", "product_id", "product_name", "sku", "name",
            "price_override_toman", "effective_price_toman", "is_active",
            "created_at", "updated_at",
        )
        read_only_fields = fields


class AdminProductVariantListCreateView(generics.ListCreateAPIView):

    def get_permissions(self):
        codename = (
            "catalog.add_productvariant"
            if self.request.method == "POST"
            else "catalog.view_productvariant"
        )
        return [staff_permission(codename)()]

    def get_queryset(self):
        product = get_object_or_404(Product, pk=self.kwargs["product_id"])
        queryset = ProductVariant.objects.filter(product=product)
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(sku__icontains=search) | Q(name__icontains=search))
        active = self.request.query_params.get("is_active")
        if active is not None:
            if active.lower() not in ("true", "false"):
                raise ValidationError({"is_active": "مقدار باید true یا false باشد."})
            queryset = queryset.filter(is_active=(active.lower() == "true"))
        return queryset.select_related("product").order_by("sku", "pk")

    def get_serializer_class(self):
        return AdminVariantWriteSerializer if self.request.method == "POST" else AdminVariantReadSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.method == "POST":
            context["product"] = get_object_or_404(Product, pk=self.kwargs["product_id"])
        return context


class AdminProductVariantDetailView(generics.RetrieveUpdateAPIView):
    http_method_names = ("get", "patch", "head", "options")

    def get_queryset(self):
        return ProductVariant.objects.select_related("product")

    def get_permissions(self):
        codename = (
            "catalog.change_productvariant"
            if self.request.method == "PATCH"
            else "catalog.view_productvariant"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        return AdminVariantUpdateSerializer if self.request.method == "PATCH" else AdminVariantReadSerializer


class AdminProductVariantDeactivateView(APIView):
    permission_classes = (staff_permission("catalog.change_productvariant"),)

    def post(self, request, pk):
        with transaction.atomic():
            variant = get_object_or_404(
                ProductVariant.objects.select_related("product").select_for_update(),
                pk=pk,
            )
            Product.objects.select_for_update().get(pk=variant.product_id)
            if variant.is_active:
                another_active = ProductVariant.objects.filter(
                    product_id=variant.product_id,
                    is_active=True,
                ).exclude(pk=variant.pk).exists()
                if not another_active:
                    raise ValidationError(
                        "آخرین مدل فعال محصول قابل غیرفعال‌سازی نیست."
                    )
                variant.is_active = False
                variant.save(update_fields=("is_active", "updated_at"))
        return Response(AdminVariantReadSerializer(variant).data)


class _AdminMediaReadSerializer(serializers.ModelSerializer):
    image_url = serializers.ImageField(source="image", read_only=True)

    class Meta:
        fields = ("id", "image_url", "alt_text", "position", "is_primary", "created_at")
        read_only_fields = fields


class AdminProductMediaSerializer(_AdminMediaReadSerializer):
    class Meta(_AdminMediaReadSerializer.Meta):
        model = ProductMedia


class AdminVariantMediaSerializer(_AdminMediaReadSerializer):
    class Meta(_AdminMediaReadSerializer.Meta):
        model = VariantMedia


class AdminProductMediaUploadSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)

    class Meta:
        model = ProductMedia
        fields = ("id", "image", "alt_text", "position")

    def create(self, validated_data):
        product = self.context["product"]
        try:
            instance = ProductMedia(product=product, **validated_data)
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            _raise_model_validation(exc)
        return instance


class AdminVariantMediaUploadSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(read_only=True)

    class Meta:
        model = VariantMedia
        fields = ("id", "image", "alt_text", "position")

    def create(self, validated_data):
        variant = self.context["variant"]
        try:
            instance = VariantMedia(variant=variant, **validated_data)
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            _raise_model_validation(exc)
        return instance


class AdminProductMediaListCreateView(generics.ListCreateAPIView):
    parser_classes = (MultiPartParser, FormParser)

    def get_permissions(self):
        codename = "catalog.add_productmedia" if self.request.method == "POST" else "catalog.view_productmedia"
        return [staff_permission(codename)()]

    def get_queryset(self):
        product = get_object_or_404(Product, pk=self.kwargs["product_id"])
        return ProductMedia.objects.filter(product=product).order_by("position", "created_at", "pk")

    def get_serializer_class(self):
        return AdminProductMediaUploadSerializer if self.request.method == "POST" else AdminProductMediaSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.method == "POST":
            context["product"] = get_object_or_404(Product, pk=self.kwargs["product_id"])
        return context


class AdminVariantMediaListCreateView(generics.ListCreateAPIView):
    parser_classes = (MultiPartParser, FormParser)

    def get_permissions(self):
        codename = "catalog.add_variantmedia" if self.request.method == "POST" else "catalog.view_variantmedia"
        return [staff_permission(codename)()]

    def get_queryset(self):
        variant = get_object_or_404(ProductVariant, pk=self.kwargs["variant_id"])
        return VariantMedia.objects.filter(variant=variant).order_by("position", "created_at", "pk")

    def get_serializer_class(self):
        return AdminVariantMediaUploadSerializer if self.request.method == "POST" else AdminVariantMediaSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request.method == "POST":
            context["variant"] = get_object_or_404(ProductVariant, pk=self.kwargs["variant_id"])
        return context


def _set_primary_media(*, product, media, is_product_media):
    """Atomically enforce one primary image across product and all variant media."""
    with transaction.atomic():
        Product.objects.select_for_update().get(pk=product.pk)
        ProductMedia.objects.filter(product=product, is_primary=True).update(is_primary=False)
        VariantMedia.objects.filter(variant__product=product, is_primary=True).update(is_primary=False)

        media.is_primary = True
        media.save(update_fields=("is_primary",))

        registry, _created = ProductPrimaryMedia.objects.get_or_create(
            product=product,
            defaults={
                "product_media": media if is_product_media else None,
                "variant_media": None if is_product_media else media,
            },
        )
        registry.product_media = media if is_product_media else None
        registry.variant_media = None if is_product_media else media
        registry.save(update_fields=("product_media", "variant_media"))


class AdminProductMediaSetPrimaryView(APIView):
    permission_classes = (
        staff_permission("catalog.change_productmedia"),
        staff_permission("catalog.change_variantmedia"),
    )

    def post(self, request, product_id, media_id):
        product = get_object_or_404(Product, pk=product_id)
        media = get_object_or_404(ProductMedia, pk=media_id, product=product)
        _set_primary_media(product=product, media=media, is_product_media=True)
        return Response(AdminProductMediaSerializer(media).data)


class AdminVariantMediaSetPrimaryView(APIView):
    permission_classes = (
        staff_permission("catalog.change_productmedia"),
        staff_permission("catalog.change_variantmedia"),
    )

    def post(self, request, variant_id, media_id):
        variant = get_object_or_404(ProductVariant.objects.select_related("product"), pk=variant_id)
        media = get_object_or_404(VariantMedia, pk=media_id, variant=variant)
        _set_primary_media(product=variant.product, media=media, is_product_media=False)
        return Response(AdminVariantMediaSerializer(media).data)
