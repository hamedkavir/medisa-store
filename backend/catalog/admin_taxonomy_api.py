"""Staff-only collection and attribute administration API."""

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import generics, serializers, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import staff_permission
from catalog.models import (
    Attribute,
    AttributeOption,
    Category,
    CategoryAttribute,
    Collection,
    Product,
    ProductAttributeValue,
    ProductCollection,
    ProductVariant,
    VariantAttributeValue,
)


def _permission(codename):
    return [staff_permission(f"catalog.{codename}")()]


class CollectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Collection
        fields = ("id", "name", "slug", "description", "is_active", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class CollectionWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Collection
        fields = ("id", "name", "slug", "description", "is_active", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")


class CollectionListCreateView(generics.ListCreateAPIView):
    def get_permissions(self):
        return _permission("add_collection" if self.request.method == "POST" else "view_collection")

    def get_queryset(self):
        qs = Collection.objects.all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(slug__icontains=search))
        active = self.request.query_params.get("is_active")
        if active is not None:
            if active.lower() not in ("true", "false"):
                raise ValidationError({"is_active": "مقدار باید true یا false باشد."})
            qs = qs.filter(is_active=active.lower() == "true")
        return qs.order_by("name", "pk")

    def get_serializer_class(self):
        return CollectionWriteSerializer if self.request.method == "POST" else CollectionSerializer


class CollectionDetailView(generics.RetrieveUpdateAPIView):
    http_method_names = ("get", "patch", "head", "options")
    queryset = Collection.objects.all()

    def get_permissions(self):
        return _permission("change_collection" if self.request.method == "PATCH" else "view_collection")

    def get_serializer_class(self):
        return CollectionWriteSerializer if self.request.method == "PATCH" else CollectionSerializer


class CollectionDeactivateView(APIView):
    def get_permissions(self):
        return _permission("change_collection")

    def post(self, request, pk):
        collection = get_object_or_404(Collection, pk=pk)
        if collection.is_active:
            collection.is_active = False
            collection.save(update_fields=("is_active", "updated_at"))
        return Response(CollectionSerializer(collection).data)


class CollectionProductSerializer(serializers.ModelSerializer):
    product_id = serializers.UUIDField(source="product.pk", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)
    sku_list = serializers.SerializerMethodField()

    class Meta:
        model = ProductCollection
        fields = ("id", "product_id", "product_name", "product_slug", "position", "sku_list")

    def get_sku_list(self, obj):
        return [variant.sku for variant in obj.product.variants.all()]


class CollectionProductCreateSerializer(serializers.Serializer):
    product_id = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all(), source="product")
    position = serializers.IntegerField(min_value=0, required=False, default=0)

    def validate_product_id(self, product):
        collection = self.context["collection"]
        if ProductCollection.objects.filter(collection=collection, product=product).exists():
            raise serializers.ValidationError("این محصول قبلاً به مجموعه اضافه شده است.")
        return product


class CollectionProductsView(generics.ListCreateAPIView):
    def get_permissions(self):
        return _permission("add_productcollection" if self.request.method == "POST" else "view_collection")

    def get_collection(self):
        return get_object_or_404(Collection, pk=self.kwargs["pk"])

    def get_queryset(self):
        return ProductCollection.objects.filter(collection=self.get_collection()).select_related("product").prefetch_related("product__variants")

    def get_serializer_class(self):
        return CollectionProductCreateSerializer if self.request.method == "POST" else CollectionProductSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["collection"] = self.get_collection()
        return context

    @transaction.atomic
    def perform_create(self, serializer):
        serializer.save(collection=self.get_collection())


class PositionUpdateSerializer(serializers.Serializer):
    position = serializers.IntegerField(min_value=0)


class CollectionProductDetailView(APIView):
    def get_permissions(self):
        codename = "change_productcollection" if self.request.method == "PATCH" else "delete_productcollection"
        return _permission(codename)

    def get_link(self):
        return get_object_or_404(
            ProductCollection.objects.select_related("product"),
            collection_id=self.kwargs["pk"],
            product_id=self.kwargs["product_id"],
        )

    def patch(self, request, pk, product_id):
        link = self.get_link()
        serializer = PositionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link.position = serializer.validated_data["position"]
        link.save(update_fields=("position",))
        return Response(CollectionProductSerializer(link).data)

    def delete(self, request, pk, product_id):
        link = self.get_link()
        link.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AttributeReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attribute
        fields = ("id", "name", "slug", "data_type", "scope", "is_filterable", "is_displayable")


class AttributeWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attribute
        fields = ("id", "name", "slug", "data_type", "scope", "is_filterable", "is_displayable")
        read_only_fields = ("id",)

    def validate(self, attrs):
        if self.instance is not None:
            changed_type = attrs.get("data_type", self.instance.data_type) != self.instance.data_type
            changed_scope = attrs.get("scope", self.instance.scope) != self.instance.scope
            if changed_type or changed_scope:
                used = (
                    ProductAttributeValue.objects.filter(attribute=self.instance).exists()
                    or VariantAttributeValue.objects.filter(attribute=self.instance).exists()
                )
                if used:
                    raise serializers.ValidationError({
                        "data_type": "نوع داده یا دامنه ویژگی دارای مقدار ثبت‌شده است و قابل تغییر نیست."
                    })
        return attrs


class AttributeListCreateView(generics.ListCreateAPIView):
    def get_permissions(self):
        return _permission("add_attribute" if self.request.method == "POST" else "view_attribute")

    def get_queryset(self):
        qs = Attribute.objects.all()
        search = self.request.query_params.get("search", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(slug__icontains=search))
        return qs.order_by("name", "pk")

    def get_serializer_class(self):
        return AttributeWriteSerializer if self.request.method == "POST" else AttributeReadSerializer


class AttributeDetailView(generics.RetrieveUpdateAPIView):
    queryset = Attribute.objects.all()
    http_method_names = ("get", "patch", "head", "options")

    def get_permissions(self):
        return _permission("change_attribute" if self.request.method == "PATCH" else "view_attribute")

    def get_serializer_class(self):
        return AttributeWriteSerializer if self.request.method == "PATCH" else AttributeReadSerializer


class AttributeOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeOption
        fields = ("id", "value", "position", "is_active")
        read_only_fields = ("id",)


class AttributeOptionListCreateView(generics.ListCreateAPIView):
    def get_attribute(self):
        return get_object_or_404(Attribute, pk=self.kwargs["pk"])

    def get_permissions(self):
        return _permission("add_attributeoption" if self.request.method == "POST" else "view_attributeoption")

    def get_queryset(self):
        return AttributeOption.objects.filter(attribute_id=self.kwargs["pk"]).order_by("position", "value", "pk")

    def get_serializer_class(self):
        return AttributeOptionSerializer

    def perform_create(self, serializer):
        attribute = self.get_attribute()
        if attribute.data_type != Attribute.DataType.OPTION:
            raise ValidationError({"attribute": "فقط ویژگی‌های گزینه‌ای می‌توانند گزینه داشته باشند."})
        serializer.save(attribute=attribute)


class AttributeOptionDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = AttributeOptionSerializer
    http_method_names = ("get", "patch", "head", "options")

    def get_permissions(self):
        return _permission("change_attributeoption" if self.request.method == "PATCH" else "view_attributeoption")

    def get_queryset(self):
        return AttributeOption.objects.filter(attribute_id=self.kwargs["pk"])

    def get_object(self):
        return get_object_or_404(self.get_queryset(), pk=self.kwargs["option_id"])

    def perform_update(self, serializer):
        option = self.get_object()
        new_value = serializer.validated_data.get("value", option.value)
        if new_value != option.value:
            used = (
                ProductAttributeValue.objects.filter(option=option).exists()
                or VariantAttributeValue.objects.filter(option=option).exists()
            )
            if used:
                raise ValidationError({"value": "مقدار معنایی گزینه‌ای که استفاده شده قابل تغییر نیست."})
        serializer.save()


class AttributeOptionDeactivateView(APIView):
    def get_permissions(self):
        return _permission("change_attributeoption")

    def post(self, request, pk, option_id):
        option = get_object_or_404(AttributeOption, pk=option_id, attribute_id=pk)
        if option.is_active:
            option.is_active = False
            option.save(update_fields=("is_active",))
        return Response(AttributeOptionSerializer(option).data)


class CategoryAttributeSerializer(serializers.ModelSerializer):
    attribute_id = serializers.UUIDField(source="attribute.pk", read_only=True)
    attribute_name = serializers.CharField(source="attribute.name", read_only=True)
    attribute_slug = serializers.CharField(source="attribute.slug", read_only=True)
    data_type = serializers.CharField(source="attribute.data_type", read_only=True)
    scope = serializers.CharField(source="attribute.scope", read_only=True)

    class Meta:
        model = CategoryAttribute
        fields = ("attribute_id", "attribute_name", "attribute_slug", "data_type", "scope", "is_required", "position")


class CategoryAttributeCreateSerializer(serializers.Serializer):
    attribute_id = serializers.PrimaryKeyRelatedField(queryset=Attribute.objects.all(), source="attribute")
    is_required = serializers.BooleanField(required=False, default=False)
    position = serializers.IntegerField(min_value=0, required=False, default=0)

    def validate_attribute(self, attribute):
        category = self.context["category"]
        if CategoryAttribute.objects.filter(category=category, attribute=attribute).exists():
            raise serializers.ValidationError("این ویژگی قبلاً به دسته‌بندی متصل شده است.")
        return attribute


class CategoryAttributeListCreateView(generics.ListCreateAPIView):
    def get_category(self):
        return get_object_or_404(Category, pk=self.kwargs["category_id"])

    def get_permissions(self):
        return _permission("add_categoryattribute" if self.request.method == "POST" else "view_categoryattribute")

    def get_queryset(self):
        return CategoryAttribute.objects.filter(category_id=self.kwargs["category_id"]).select_related("attribute").order_by("position", "attribute__name")

    def get_serializer_class(self):
        return CategoryAttributeCreateSerializer if self.request.method == "POST" else CategoryAttributeSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["category"] = self.get_category()
        return context

    def perform_create(self, serializer):
        serializer.save(category=self.get_category())


def _attribute_has_values(attribute_id):
    return (
        ProductAttributeValue.objects.filter(attribute_id=attribute_id).exists()
        or VariantAttributeValue.objects.filter(attribute_id=attribute_id).exists()
    )


def _ensure_category_attribute_can_be_detached(category, attribute):
    affected = Product.objects.filter(
        category_links__category=category
    ).filter(
        Q(attribute_values__attribute=attribute)
        | Q(variants__attribute_values__attribute=attribute)
    )
    product_ids = list(affected.values_list("pk", flat=True).distinct())
    # Coordinate with the product-category update API, which takes the same
    # parent-row lock before changing category links.
    list(
        Product.objects.select_for_update()
        .filter(pk__in=product_ids)
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    product_ids = list(
        Product.objects.filter(
            pk__in=product_ids,
            category_links__category=category,
        ).filter(
            Q(attribute_values__attribute=attribute)
            | Q(variants__attribute_values__attribute=attribute)
        ).values_list("pk", flat=True).distinct()
    )

    for product_id in product_ids:
        other_category_supports_attribute = CategoryAttribute.objects.filter(
            attribute=attribute,
            category__product_links__product_id=product_id,
        ).exclude(category=category).exists()
        if not other_category_supports_attribute:
            raise ValidationError({
                "attribute": "این ویژگی را نمی‌توان جدا کرد؛ برای برخی محصولات تنها دسته‌بندی پشتیبان مقدار ویژگی است."
            })


class CategoryAttributeUpdateSerializer(serializers.Serializer):
    is_required = serializers.BooleanField(required=False)
    position = serializers.IntegerField(min_value=0, required=False)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("حداقل یک فیلد برای تغییر لازم است.")
        return attrs


class CategoryAttributeDetailView(APIView):
    def get_permissions(self):
        return _permission("change_categoryattribute" if self.request.method == "PATCH" else "delete_categoryattribute")

    def get_link(self):
        return get_object_or_404(
            CategoryAttribute.objects.select_related("category", "attribute"),
            category_id=self.kwargs["category_id"],
            attribute_id=self.kwargs["attribute_id"],
        )

    def patch(self, request, category_id, attribute_id):
        link = self.get_link()
        serializer = CategoryAttributeUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(link, field, value)
        link.save(update_fields=tuple(serializer.validated_data.keys()))
        return Response(CategoryAttributeSerializer(link).data)

    @transaction.atomic
    def delete(self, request, category_id, attribute_id):
        link = self.get_link()
        _ensure_category_attribute_can_be_detached(link.category, link.attribute)
        link.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
