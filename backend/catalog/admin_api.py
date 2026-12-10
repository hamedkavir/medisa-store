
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
from catalog.models import (\n    Attribute, Brand, Category, CategoryAttribute, Product, ProductAttributeValue,\n    ProductVariant, VariantAttributeValue, create_product,\n)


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
        instance = Product.objects.select_for_update().get(pk=instance.pk)
        if categories is not None:
            value_attribute_ids = set(
                ProductAttributeValue.objects.filter(product=instance)
                .values_list("attribute_id", flat=True)
            )
            value_attribute_ids.update(
                VariantAttributeValue.objects.filter(variant__product=instance)
                .values_list("attribute_id", flat=True)
            )
            supported_ids = set(
                CategoryAttribute.objects.filter(
                    category__in=categories,
                    attribute_id__in=value_attribute_ids,
                ).values_list("attribute_id", flat=True).distinct()
            )
            unsupported_ids = value_attribute_ids - supported_ids
            if unsupported_ids:
                raise serializers.ValidationError({
                    "categories": (
                        "تغییر دسته‌بندی مجاز نیست؛ برخی مقادیر ویژگی محصول یا مدل "
                        "پس از این تغییر دیگر دسته‌بندی پشتیبان نخواهند داشت."
                    )
                })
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


# ---------------------------------------------------------------------------
# Category and brand administration
# ---------------------------------------------------------------------------


def _raise_serializer_validation(exc):
    detail = getattr(exc, "message_dict", None)
    if detail is None:
        detail = {"detail": exc.messages}
    raise ValidationError(detail) from exc


def _validate_boolean_filter(params, queryset, field_name):
    value = params.get(field_name)
    if value is None:
        return queryset
    normalized = value.lower()
    if normalized not in ("true", "false"):
        raise ValidationError(
            {field_name: "مقدار باید true یا false باشد."}
        )
    return queryset.filter(**{field_name: normalized == "true"})


class AdminCategoryWriteSerializer(serializers.ModelSerializer):
    parent = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Category
        fields = (
            "name",
            "slug",
            "description",
            "parent",
            "position",
            "is_active",
        )

    def validate_parent(self, parent):
        if parent is None or self.instance is None:
            return parent

        ancestor = parent
        visited = set()
        while ancestor is not None:
            if ancestor.pk == self.instance.pk:
                raise serializers.ValidationError(
                    "دسته‌بندی نمی‌تواند والد خودش یا یکی از زیرمجموعه‌هایش باشد."
                )
            if ancestor.pk in visited:
                raise serializers.ValidationError(
                    "ساختار والدین دسته‌بندی دارای چرخه است."
                )
            visited.add(ancestor.pk)
            ancestor = ancestor.parent
        return parent

    def create(self, validated_data):
        try:
            return Category.objects.create(**validated_data)
        except DjangoValidationError as exc:
            _raise_serializer_validation(exc)

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.save()
        except DjangoValidationError as exc:
            _raise_serializer_validation(exc)
        return instance


class AdminCategoryReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "parent",
            "is_active",
            "position",
            "created_at",
            "updated_at",
        )


class AdminCategoryQuerysetMixin:
    def get_queryset(self):
        queryset = Category.objects.select_related("parent")
        params = self.request.query_params

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(slug__icontains=search)
            )

        parent = params.get("parent")
        if parent is not None:
            if parent.lower() in ("null", "root"):
                queryset = queryset.filter(parent__isnull=True)
            else:
                parent_id = serializers.UUIDField().run_validation(parent)
                queryset = queryset.filter(parent_id=parent_id)

        return _validate_boolean_filter(params, queryset, "is_active").order_by(
            "position", "name", "pk"
        )


class AdminCategoryListCreateView(
    AdminCategoryQuerysetMixin,
    generics.ListCreateAPIView,
):
    def get_permissions(self):
        codename = (
            "catalog.add_category"
            if self.request.method == "POST"
            else "catalog.view_category"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return AdminCategoryWriteSerializer
        return AdminCategoryReadSerializer


class AdminCategoryDetailView(
    AdminCategoryQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    http_method_names = ("get", "patch", "head", "options")

    def get_permissions(self):
        codename = (
            "catalog.change_category"
            if self.request.method == "PATCH"
            else "catalog.view_category"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return AdminCategoryWriteSerializer
        return AdminCategoryReadSerializer


class AdminCategoryDeactivateView(APIView):
    permission_classes = (staff_permission("catalog.change_category"),)

    def post(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        if category.is_active:
            category.is_active = False
            category.save(update_fields=("is_active", "updated_at"))
        return Response(AdminCategoryReadSerializer(category).data)


class AdminBrandWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ("name", "slug", "description", "is_active")

    def create(self, validated_data):
        instance = Brand(**validated_data)
        try:
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            _raise_serializer_validation(exc)
        return instance

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.full_clean()
            instance.save()
        except DjangoValidationError as exc:
            _raise_serializer_validation(exc)
        return instance


class AdminBrandReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "is_active",
            "created_at",
            "updated_at",
        )


class AdminBrandQuerysetMixin:
    def get_queryset(self):
        queryset = Brand.objects.all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(slug__icontains=search)
            )
        return _validate_boolean_filter(
            self.request.query_params, queryset, "is_active"
        ).order_by("name", "pk")


class AdminBrandListCreateView(
    AdminBrandQuerysetMixin,
    generics.ListCreateAPIView,
):
    def get_permissions(self):
        codename = (
            "catalog.add_brand"
            if self.request.method == "POST"
            else "catalog.view_brand"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return AdminBrandWriteSerializer
        return AdminBrandReadSerializer


class AdminBrandDetailView(
    AdminBrandQuerysetMixin,
    generics.RetrieveUpdateAPIView,
):
    http_method_names = ("get", "patch", "head", "options")

    def get_permissions(self):
        codename = (
            "catalog.change_brand"
            if self.request.method == "PATCH"
            else "catalog.view_brand"
        )
        return [staff_permission(codename)()]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return AdminBrandWriteSerializer
        return AdminBrandReadSerializer


class AdminBrandDeactivateView(APIView):
    permission_classes = (staff_permission("catalog.change_brand"),)

    def post(self, request, pk):
        brand = get_object_or_404(Brand, pk=pk)
        if brand.is_active:
            brand.is_active = False
            brand.save(update_fields=("is_active", "updated_at"))
        return Response(AdminBrandReadSerializer(brand).data)
