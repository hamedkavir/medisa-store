import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from catalog.validators import validate_catalog_image


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class SluggedModel(UUIDModel):
    slug = models.SlugField(max_length=180, allow_unicode=True, verbose_name=_("شناسه نشانی"))

    class Meta:
        abstract = True
        constraints = [models.UniqueConstraint(Lower("slug"), name="%(app_label)s_%(class)s_slug_ci_uniq")]


class Brand(SluggedModel):
    name = models.CharField(max_length=160, verbose_name=_("نام برند"))
    description = models.TextField(blank=True, verbose_name=_("توضیحات"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(SluggedModel.Meta):
        verbose_name = _("برند")
        verbose_name_plural = _("برندها")
        ordering = ("name",)
        constraints = [*SluggedModel.Meta.constraints, models.UniqueConstraint(Lower("name"), name="cat_brand_name_ci_uniq")]

    def __str__(self):
        return self.name


class Category(SluggedModel):
    name = models.CharField(max_length=160, verbose_name=_("نام دسته‌بندی"))
    description = models.TextField(blank=True, verbose_name=_("توضیحات"))
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children", verbose_name=_("دسته‌بندی والد"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))
    position = models.PositiveIntegerField(default=0, verbose_name=_("ترتیب"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(SluggedModel.Meta):
        verbose_name = _("دسته‌بندی")
        verbose_name_plural = _("دسته‌بندی‌ها")
        ordering = ("position", "name")
        constraints = [*SluggedModel.Meta.constraints, models.UniqueConstraint(Lower("name"), "parent", nulls_distinct=False, name="cat_category_parent_name_ci_uniq")]

    def clean(self):
        super().clean()
        parent, visited = self.parent, set()
        while parent:
            if parent.pk == self.pk or parent.pk in visited:
                raise ValidationError({"parent": _("دسته‌بندی نمی‌تواند والد خودش یا یکی از زیرمجموعه‌هایش باشد.")})
            visited.add(parent.pk)
            parent = parent.parent

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Collection(SluggedModel):
    name = models.CharField(max_length=160, verbose_name=_("نام مجموعه"))
    description = models.TextField(blank=True, verbose_name=_("توضیحات"))
    is_active = models.BooleanField(default=True, verbose_name=_("فعال"))
    products = models.ManyToManyField("Product", through="ProductCollection", related_name="collections")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(SluggedModel.Meta):
        verbose_name = _("مجموعه")
        verbose_name_plural = _("مجموعه‌ها")
        ordering = ("name",)
        constraints = [*SluggedModel.Meta.constraints, models.UniqueConstraint(Lower("name"), name="cat_collection_name_ci_uniq")]

    def __str__(self):
        return self.name


class Attribute(UUIDModel):
    class DataType(models.TextChoices):
        TEXT = "text", _("متن")
        INTEGER = "integer", _("عدد صحیح")
        DECIMAL = "decimal", _("عدد اعشاری")
        BOOLEAN = "boolean", _("بله/خیر")
        OPTION = "option", _("گزینه")

    class Scope(models.TextChoices):
        PRODUCT = "product", _("محصول")
        VARIANT = "variant", _("مدل")

    name = models.CharField(max_length=120, verbose_name=_("نام ویژگی"))
    slug = models.SlugField(max_length=140, allow_unicode=True, verbose_name=_("شناسه نشانی"))
    data_type = models.CharField(max_length=10, choices=DataType.choices, verbose_name=_("نوع داده"))
    scope = models.CharField(max_length=8, choices=Scope.choices, verbose_name=_("دامنه"))
    is_filterable = models.BooleanField(default=False, verbose_name=_("قابل فیلتر"))
    is_displayable = models.BooleanField(default=True, verbose_name=_("قابل نمایش"))
    categories = models.ManyToManyField(Category, through="CategoryAttribute", related_name="attributes")

    class Meta:
        verbose_name = _("ویژگی")
        verbose_name_plural = _("ویژگی‌ها")
        ordering = ("name",)
        constraints = [models.UniqueConstraint(Lower("name"), name="cat_attr_name_ci_uniq"), models.UniqueConstraint(Lower("slug"), name="cat_attr_slug_ci_uniq"), models.CheckConstraint(condition=Q(data_type__in=("text", "integer", "decimal", "boolean", "option")), name="cat_attr_type_valid"), models.CheckConstraint(condition=Q(scope__in=("product", "variant")), name="cat_attr_scope_valid")]

    def __str__(self):
        return self.name


class AttributeOption(UUIDModel):
    attribute = models.ForeignKey(Attribute, on_delete=models.PROTECT, related_name="options")
    value = models.CharField(max_length=120)
    position = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ("position", "value")
        constraints = [models.UniqueConstraint(Lower("value"), "attribute", name="cat_attr_option_ci_uniq")]

    def clean(self):
        super().clean()
        if self.attribute_id and self.attribute.data_type != Attribute.DataType.OPTION:
            raise ValidationError({"attribute": _("گزینه فقط برای ویژگی از نوع گزینه‌ای مجاز است.")})

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class CategoryAttribute(UUIDModel):
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    attribute = models.ForeignKey(Attribute, on_delete=models.CASCADE)
    is_required = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("position",)
        constraints = [models.UniqueConstraint(fields=("category", "attribute"), name="cat_category_attr_uniq")]


class Product(SluggedModel):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    categories = models.ManyToManyField(Category, through="ProductCategory", related_name="products")
    brand = models.ForeignKey(Brand, null=True, blank=True, on_delete=models.PROTECT, related_name="products")
    base_price_toman = models.PositiveBigIntegerField(validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta(SluggedModel.Meta):
        ordering = ("-created_at",)
        constraints = [*SluggedModel.Meta.constraints, models.CheckConstraint(condition=Q(base_price_toman__gte=0), name="cat_product_price_nonnegative")]

    def delete(self, *args, **kwargs):
        self.is_active = False
        self.save(using=kwargs.get("using"), update_fields=("is_active", "updated_at"))
        return 0, {self._meta.label: 0}

    def __str__(self):
        return self.name


class ProductCategory(UUIDModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="category_links")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="product_links")

    class Meta:
        constraints = [models.UniqueConstraint(fields=("product", "category"), name="cat_product_category_uniq")]


class ProductCollection(UUIDModel):
    collection = models.ForeignKey(Collection, on_delete=models.CASCADE, related_name="product_links")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="collection_links")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("position",)
        constraints = [models.UniqueConstraint(fields=("collection", "product"), name="cat_collection_product_uniq")]


class ProductVariant(UUIDModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    sku = models.CharField(max_length=80)
    name = models.CharField(max_length=160, blank=True)
    price_override_toman = models.PositiveBigIntegerField(null=True, blank=True, validators=[MinValueValidator(0)])
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sku",)
        constraints = [models.UniqueConstraint(Lower("sku"), name="cat_variant_sku_ci_uniq"), models.CheckConstraint(condition=Q(price_override_toman__isnull=True) | Q(price_override_toman__gte=0), name="cat_variant_price_nonnegative")]

    def delete(self, *args, **kwargs):
        self.is_active = False
        self.save(using=kwargs.get("using"), update_fields=("is_active", "updated_at"))
        return 0, {self._meta.label: 0}

    @property
    def effective_price_toman(self):
        return self.price_override_toman if self.price_override_toman is not None else self.product.base_price_toman

    def __str__(self):
        return f"{self.sku} — {self.product}"


class VariantMedia(UUIDModel):
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="media")
    image = models.ImageField(upload_to="catalog/variants/%Y/%m/", validators=[validate_catalog_image])
    alt_text = models.CharField(max_length=240, blank=True)
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position", "created_at")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class _TypedAttributeValue(UUIDModel):
    text_value = models.TextField(null=True, blank=True)
    integer_value = models.BigIntegerField(null=True, blank=True)
    decimal_value = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    boolean_value = models.BooleanField(null=True, blank=True)
    option = models.ForeignKey(AttributeOption, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        _validate_typed_value(self)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


_ONE_VALUE = (Q(text_value__isnull=False, integer_value__isnull=True, decimal_value__isnull=True, boolean_value__isnull=True, option__isnull=True) | Q(text_value__isnull=True, integer_value__isnull=False, decimal_value__isnull=True, boolean_value__isnull=True, option__isnull=True) | Q(text_value__isnull=True, integer_value__isnull=True, decimal_value__isnull=False, boolean_value__isnull=True, option__isnull=True) | Q(text_value__isnull=True, integer_value__isnull=True, decimal_value__isnull=True, boolean_value__isnull=False, option__isnull=True) | Q(text_value__isnull=True, integer_value__isnull=True, decimal_value__isnull=True, boolean_value__isnull=True, option__isnull=False))


class ProductAttributeValue(_TypedAttributeValue):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="attribute_values")
    attribute = models.ForeignKey(Attribute, on_delete=models.PROTECT)

    class Meta(_TypedAttributeValue.Meta):
        abstract = False
        constraints = [models.UniqueConstraint(fields=("product", "attribute"), name="cat_product_attr_value_uniq"), models.CheckConstraint(condition=_ONE_VALUE, name="cat_product_attr_one_typed")]


class VariantAttributeValue(_TypedAttributeValue):
    variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE, related_name="attribute_values")
    attribute = models.ForeignKey(Attribute, on_delete=models.PROTECT)

    class Meta(_TypedAttributeValue.Meta):
        abstract = False
        constraints = [models.UniqueConstraint(fields=("variant", "attribute"), name="cat_variant_attr_value_uniq"), models.CheckConstraint(condition=_ONE_VALUE, name="cat_variant_attr_one_typed")]


def _validate_typed_value(value):
    attribute = value.attribute
    is_product = isinstance(value, ProductAttributeValue)
    if attribute.scope != (Attribute.Scope.PRODUCT if is_product else Attribute.Scope.VARIANT):
        raise ValidationError({"attribute": _("دامنه ویژگی با محل مقدار آن مطابقت ندارد.")})
    product_id = value.product_id if is_product else (value.variant.product_id if value.variant_id else None)
    if product_id and not CategoryAttribute.objects.filter(category__product_links__product_id=product_id, attribute_id=attribute.pk).exists():
        raise ValidationError({"attribute": _("ویژگی به هیچ‌یک از دسته‌بندی‌های این محصول اختصاص ندارد.")})
    fields = {Attribute.DataType.TEXT: "text_value", Attribute.DataType.INTEGER: "integer_value", Attribute.DataType.DECIMAL: "decimal_value", Attribute.DataType.BOOLEAN: "boolean_value", Attribute.DataType.OPTION: "option_id"}
    expected = fields[attribute.data_type]
    if getattr(value, expected) in (None, "") or any(getattr(value, f) is not None for f in set(fields.values()) - {expected}):
        raise ValidationError({"attribute": _("باید دقیقاً یک مقدار هم‌نوع با ویژگی ثبت شود.")})
    if attribute.data_type == Attribute.DataType.OPTION and value.option.attribute_id != attribute.pk:
        raise ValidationError({"option": _("این گزینه متعلق به ویژگی انتخاب‌شده نیست.")})


class ProductMedia(UUIDModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="media")
    image = models.ImageField(upload_to="catalog/products/%Y/%m/", validators=[validate_catalog_image])
    alt_text = models.CharField(max_length=240, blank=True)
    position = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position", "created_at")
        constraints = [models.UniqueConstraint(fields=("product",), condition=Q(is_primary=True), name="cat_product_one_primary_media")]

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ProductPrimaryMedia(UUIDModel):
    product = models.OneToOneField(Product, on_delete=models.CASCADE, related_name="primary_media")
    product_media = models.OneToOneField(
        ProductMedia,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="primary_registry",
    )
    variant_media = models.OneToOneField(
        VariantMedia,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="primary_registry",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(product_media__isnull=False, variant_media__isnull=True)
                    | Q(product_media__isnull=True, variant_media__isnull=False)
                ),
                name="cat_primary_media_exactly_one",
            )
        ]


@transaction.atomic
def create_product(*, product_data, first_variant_data, categories=None):
    """Create a product, its category links, and its first active variant atomically."""
    data = dict(product_data)
    data_categories = data.pop("categories", None)
    legacy_category = data.pop("category", None)

    if categories is None:
        categories = data_categories
    if categories is None:
        categories = [legacy_category] if legacy_category is not None else []
    else:
        categories = list(categories)
        if legacy_category is not None:
            categories.append(legacy_category)

    if not categories:
        raise ValidationError({"categories": _("حداقل یک دسته‌بندی لازم است.")})

    product = Product.objects.create(**data)
    ProductCategory.objects.bulk_create(
        [ProductCategory(product=product, category=category) for category in categories]
    )
    variant = ProductVariant.objects.create(product=product, **first_variant_data)
    if not variant.is_active:
        raise ValidationError({"first_variant_data": _("اولین مدل محصول باید فعال باشد.")})
    return product, variant
