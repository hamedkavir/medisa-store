from decimal import Decimal, InvalidOperation

from django.db.models import Exists, F, Min, OuterRef, Prefetch, Q
from django.db.models.functions import Coalesce
from rest_framework import serializers
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny

from catalog.models import Attribute, AttributeOption, Brand, Category, Collection, Product, ProductAttributeValue, ProductVariant, VariantAttributeValue
from inventory.models import InventoryBalance


class CategorySerializer(serializers.ModelSerializer):
    filter_attributes = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ("id", "slug", "name", "description", "parent", "position", "filter_attributes")

    def get_filter_attributes(self, obj):
        return [{"slug": item.slug, "name": item.name, "data_type": item.data_type, "options": [option.value for option in item.options.all()]} for item in obj.attributes.all()]


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ("id", "slug", "name", "description")


class CollectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Collection
        fields = ("id", "slug", "name", "description")


class PublicVariantSerializer(serializers.ModelSerializer):
    price_toman = serializers.SerializerMethodField()
    available_quantity = serializers.SerializerMethodField()
    media = serializers.SerializerMethodField()

    class Meta:
        model = ProductVariant
        fields = ("id", "sku", "name", "price_toman", "available_quantity", "media")

    def get_price_toman(self, obj):
        return obj.effective_price_toman

    def get_available_quantity(self, obj):
        return sum(max(0, b.sellable_quantity - b.reserved_quantity) for b in obj.inventory_balances.all() if b.warehouse.is_active)

    def get_media(self, obj):
        return [{"id": str(m.pk), "url": m.image.url, "alt_text": m.alt_text, "position": m.position, "is_primary": m.is_primary} for m in obj.media.all()]


class PublicProductSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="name", read_only=True)
    price_toman = serializers.SerializerMethodField()
    is_available = serializers.SerializerMethodField()
    primary_image = serializers.SerializerMethodField()
    categories = CategorySerializer(many=True, read_only=True)
    brand = BrandSerializer(read_only=True)
    variants = PublicVariantSerializer(many=True, read_only=True)
    gallery = serializers.SerializerMethodField()
    specifications = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ("id", "slug", "title", "description", "price_toman", "is_available", "primary_image", "gallery", "categories", "brand", "variants", "specifications", "created_at")

    def get_price_toman(self, obj):
        return getattr(obj, "_price", obj.base_price_toman)

    def get_is_available(self, obj):
        return getattr(obj, "_in_stock", False)

    def get_primary_image(self, obj):
        registry = getattr(obj, "primary_media", None)
        if registry:
            selected = registry.product_media or registry.variant_media
            if selected:
                return {"url": selected.image.url, "alt_text": selected.alt_text}
        media = next((m for m in obj.media.all() if m.is_primary), None) or next(iter(obj.media.all()), None)
        if media:
            return {"url": media.image.url, "alt_text": media.alt_text}
        for variant in obj.variants.all():
            media = next((m for m in variant.media.all() if m.is_primary), None) or next(iter(variant.media.all()), None)
            if media:
                return {"url": media.image.url, "alt_text": media.alt_text}
        return None

    def get_gallery(self, obj):
        return [{"id": str(m.pk), "url": m.image.url, "alt_text": m.alt_text, "position": m.position} for m in obj.media.all()]

    def get_specifications(self, obj):
        rows = []
        for value in obj.attribute_values.all():
            val = value.option.value if value.option_id else next((getattr(value, f) for f in ("text_value", "integer_value", "decimal_value", "boolean_value") if getattr(value, f) is not None), None)
            if val is not None and value.attribute.is_displayable:
                rows.append({"label": value.attribute.name, "value": str(val)})
        return rows


def product_queryset():
    filterable_attributes = Attribute.objects.filter(is_filterable=True).prefetch_related(
        Prefetch("options", queryset=AttributeOption.objects.filter(is_active=True))
    )
    categories = Category.objects.filter(is_active=True).prefetch_related(
        Prefetch("attributes", queryset=filterable_attributes)
    )
    balance = InventoryBalance.objects.filter(
        product_variant__product_id=OuterRef("pk"),
        product_variant__is_active=True,
        warehouse__is_active=True,
        sellable_quantity__gt=F("reserved_quantity"),
    )
    return Product.objects.filter(is_active=True, is_published=True, variants__is_active=True).annotate(
        _price=Min(Coalesce("variants__price_override_toman", F("base_price_toman"))),
        _in_stock=Exists(balance),
    ).distinct().select_related("brand").prefetch_related(
        Prefetch("categories", queryset=categories), "media", "attribute_values__attribute", "attribute_values__option",
        Prefetch("variants", queryset=ProductVariant.objects.filter(is_active=True).select_related("product").prefetch_related("media", "inventory_balances__warehouse")),
    ).prefetch_related(
        "primary_media__product_media", "primary_media__variant_media",
    )


class PublicCategoryList(ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        filterable_attributes = Attribute.objects.filter(is_filterable=True).prefetch_related(
            Prefetch("options", queryset=AttributeOption.objects.filter(is_active=True))
        )
        return Category.objects.filter(is_active=True).select_related("parent").prefetch_related(
            Prefetch("attributes", queryset=filterable_attributes)
        )


class PublicBrandList(ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = BrandSerializer
    pagination_class = None

    def get_queryset(self):
        return Brand.objects.filter(is_active=True)


class PublicCollectionList(ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = CollectionSerializer
    pagination_class = None

    def get_queryset(self):
        return Collection.objects.filter(is_active=True)


class PublicProductList(ListAPIView):
    permission_classes = (AllowAny,)
    serializer_class = PublicProductSerializer

    def get_queryset(self):
        qs = product_queryset()
        params = self.request.query_params
        search = params.get("search", "").strip()
        if search:
            qs = qs.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
                | Q(brand__name__icontains=search) | Q(categories__name__icontains=search)
                | Q(variants__sku__icontains=search)
                | Q(attribute_values__text_value__icontains=search)
                | Q(attribute_values__option__value__icontains=search)
                | Q(variants__attribute_values__text_value__icontains=search)
                | Q(variants__attribute_values__option__value__icontains=search)
            )
        for param, relation in (("category", "categories__slug"), ("brand", "brand__slug"), ("collection", "collections__slug")):
            if params.get(param):
                qs = qs.filter(**{relation: params[param], f"{relation.split('__')[0]}__is_active": True})
        if params.get("min_price"):
            try:
                value = int(params["min_price"])
                if value < 0: raise ValueError
                qs = qs.filter(_price__gte=value)
            except ValueError: raise serializers.ValidationError({"min_price": "عدد معتبر لازم است."})
        if params.get("max_price"):
            try:
                value = int(params["max_price"])
                if value < 0: raise ValueError
                qs = qs.filter(_price__lte=value)
            except ValueError: raise serializers.ValidationError({"max_price": "عدد معتبر لازم است."})
        if params.get("in_stock") not in (None, "", "true", "false"):
            raise serializers.ValidationError({"in_stock": "مقدار باید true یا false باشد."})
        if params.get("in_stock") == "true":
            qs = qs.filter(_in_stock=True)
        elif params.get("in_stock") == "false":
            qs = qs.filter(_in_stock=False)
        for key in params.keys():
            if not key.startswith("attribute."):
                continue
            slug = key.removeprefix("attribute.")
            attribute = Attribute.objects.filter(slug__iexact=slug, is_filterable=True).first()
            if attribute is None:
                raise serializers.ValidationError({key: "ویژگی قابل فیلتر معتبر نیست."})
            values = params.getlist(key)
            try:
                if not values or any(not value for value in values):
                    raise ValueError
                if attribute.data_type == Attribute.DataType.INTEGER:
                    values = [int(value) for value in values]
                    if any(not -(2**63) <= value < 2**63 for value in values):
                        raise ValueError
                elif attribute.data_type == Attribute.DataType.DECIMAL:
                    values = [Decimal(value) for value in values]
                    if any(not value.is_finite() or abs(value) >= Decimal("1000000000000") or value.as_tuple().exponent < -6 for value in values):
                        raise ValueError
                elif attribute.data_type == Attribute.DataType.BOOLEAN:
                    bool_values = {"true": True, "false": False}
                    values = [bool_values[value.lower()] for value in values]
                elif attribute.data_type == Attribute.DataType.OPTION:
                    if not set(values).issubset(set(attribute.options.filter(is_active=True).values_list("value", flat=True))):
                        raise ValueError
                elif any(len(value) > 240 for value in values):
                    raise ValueError
            except (ValueError, InvalidOperation):
                raise serializers.ValidationError({key: "مقدار ویژگی معتبر نیست."}) from None
            if attribute.scope == Attribute.Scope.PRODUCT:
                matches = ProductAttributeValue.objects.filter(attribute=attribute)
                field = {"option": "option__value__in", "text": "text_value__in", "integer": "integer_value__in", "decimal": "decimal_value__in", "boolean": "boolean_value__in"}[attribute.data_type]
                matches = matches.filter(**{field: values})
                qs = qs.filter(pk__in=matches.values("product_id"))
            else:
                matches = VariantAttributeValue.objects.filter(attribute=attribute)
                field = {"option": "option__value__in", "text": "text_value__in", "integer": "integer_value__in", "decimal": "decimal_value__in", "boolean": "boolean_value__in"}[attribute.data_type]
                matches = matches.filter(**{field: values})
                qs = qs.filter(pk__in=matches.values("variant__product_id"))
        sort = params.get("sort", "newest")
        orderings = {"newest": "-created_at", "price_asc": "_price", "price_desc": "-_price", "name": "name"}
        if sort not in orderings: raise serializers.ValidationError({"sort": "مرتب‌سازی معتبر نیست."})
        return qs.order_by(orderings[sort], "pk")


class PublicProductDetail(RetrieveAPIView):
    permission_classes = (AllowAny,)
    serializer_class = PublicProductSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return product_queryset()
