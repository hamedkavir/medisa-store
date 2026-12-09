
"""Staff-only product administration API."""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import generics, serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import staff_permission
from catalog.models import Brand, Category, Product, ProductVariant, create_product


class FirstVariantWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = ("sku", "name", "price_override_toman")

    def validate_sku(self, value):
        if ProductVariant.objects.filter(sku__iexact=value).exists():
            raise serializers.ValidationError("این SKU قبلاً ثبت شده است.")
        return value


class AdminProductWriteSerializer(serializers.ModelSerializer):
    categories = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.filter(is_active=True),
        required=True,
    )
    brand = serializers.PrimaryKeyRelatedField(
        queryset=Brand.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    first_variant = FirstVariantWriteSerializer(write_only=True, required=False)

    class Meta:
        model = Product
        fields = (
            "name",
            "slug",
            "description",
            "brand",
            "base_price_toman",
            "is_active",
            "is_published",
            "categories",
            "first_variant",
        )

    def validate(self, attrs):
        if self.instance is None and "first_variant" not in attrs:
            raise serializers.ValidationError(
                {"first_variant": "اطلاعات اولین مدل محصول الزامی است."}
            )
        if self.instance is not None and "first_variant" in attrs:
            raise serializers.ValidationError(
                {"first_variant": "ویرایش مدل محصول خارج از محدوده این API است."}
            )
        categories = attrs.get("categories")
        if categories is not None and not categories:
            raise serializers.ValidationError(
                {"categories": "حداقل یک دسته‌بندی لازم است."}
            )
        return attrs

    def create(self, validated_data):
        categories = validated_data.pop("categories")
        first_variant_data = validated_data.pop("first_variant")
        try:
            product, _ = create_product(
                product_data=validated_data,
                categories=categories,
                first_variant_data=first_variant_data,
            )
        except DjangoValidationError as exc:
            raise ValidationError(
                getattr(exc, "message_dict", {"detail": exc.messages})
            ) from exc
        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        categories = validated_data.pop("categories", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if categories is not None:
            instance.categories.set(categories)
        return instance


class AdminProductReadSerializer(serializers.ModelSerializer):
    categories = serializers.SerializerMethodField()
    brand = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "brand",
            "base_price_toman",
            "is_active",
            "is_published",
            "categories",
            "variants",
            "created_at",
            "updated_at",
        )

    def get_categories(self, obj):
        return [
            {"id": str(category.pk), "name": category.name, "slug": category.slug}
            for category in obj.categories.all()
        ]

    def get_brand(self, obj):
        if not obj.brand_id:
            return None
        return {
            "id": str(obj.brand_id),
            "name": obj.brand.name,
            "slug": obj.brand.slug,
        }

    def get_variants(self, obj):
        return [
            {
                "id": str(variant.pk),
                "sku": variant.sku,
                "name": variant.name,
                "price_override_toman": variant.price_override_toman,
                "effective_price_toman": variant.effective_price_toman,
                "is_active": variant.is_active,
            }
            for variant in obj.variants.all()
        ]


class AdminProductQuerysetMixin:
    def get_queryset(self):
        queryset = Product.objects.select_related("brand").prefetch_related(
            "categories",
            "variants",
        )
        params = self.request.query_params

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(slug__icontains=search)
                | Q(variants__sku__icontains=search)
            )

        if params.get("brand"):
            queryset = queryset.filter(
                Q(brand__slug=params["brand"])
                | Q(brand__pk=params["brand"])
            )

        if params.get("category"):
            queryset = queryset.filter(
                Q(categories__slug=params["category"])
                | Q(categories__pk=params["category"])
            )

        if params.get("sku"):
            queryset = queryset.filter(
                variants__sku__icontains=params["sku"]
            )

        for parameter in ("is_active", "is_published"):
            value = params.get(parameter)
            if value is not None:
                if value.lower() not in ("true", "false"):
                    raise ValidationError(
                        {parameter: "مقدار باید true یا false باشد."}
                    )
                queryset = queryset.filter(
                    **{parameter: value.lower() == "true"}
                )

        return queryset.distinct().order_by("-created_at", "pk")


class AdminProductListCreateView(
    AdminProductQuerysetMixin,
    generics.ListCreateAPIView,
):
    def get_permissions(self):
        codename = (
            "catalog.add_product"
            if self.request.method == "POST"
            else "catalog.view_product"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return AdminProductWriteSerializer
        return AdminProductReadSerializer

    def perform_create(self, serializer):
        serializer.save()


class AdminProductDetailView(
    AdminProductQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    lookup_field = "pk"
    http_method_names = ("get", "patch", "head", "options")

    def get_permissions(self):
        codename = (
            "catalog.change_product"
            if self.request.method == "PATCH"
            else "catalog.view_product"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return AdminProductWriteSerializer
        return AdminProductReadSerializer


class AdminProductDeactivateView(APIView):
    permission_classes = (staff_permission("catalog.change_product"),)

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)

        if not product.is_active:
            return Response(
                AdminProductReadSerializer(product).data
            )

        product.is_active = False
        product.save(update_fields=("is_active", "updated_at"))

        return Response(AdminProductReadSerializer(product).data)
