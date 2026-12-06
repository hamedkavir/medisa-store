from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from catalog.models import (
    Attribute,
    AttributeOption,
    Brand,
    Category,
    CategoryAttribute,
    Collection,
    Product,
    ProductAttributeValue,
    ProductCategory,
    ProductCollection,
    ProductMedia,
    ProductVariant,
    VariantAttributeValue,
    VariantMedia,
)


class CategoryAttributeInline(admin.TabularInline):
    model = CategoryAttribute
    extra = 0


class CategoryInline(admin.TabularInline):
    model = Category
    fk_name = "parent"
    extra = 0
    show_change_link = True


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent", "position", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (CategoryInline, CategoryAttributeInline)


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class AttributeOptionInline(admin.TabularInline):
    model = AttributeOption
    extra = 0


class AttributeCategoryInline(admin.TabularInline):
    model = CategoryAttribute
    extra = 0


@admin.register(Attribute)
class AttributeAdmin(admin.ModelAdmin):
    list_display = ("name", "data_type", "scope", "is_filterable", "is_displayable")
    list_filter = ("data_type", "scope", "is_filterable", "is_displayable")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (AttributeOptionInline, AttributeCategoryInline)


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 1
    min_num = 1
    validate_min = True


class ProductMediaInline(admin.TabularInline):
    model = ProductMedia
    extra = 0


class ProductAttributeValueInline(admin.TabularInline):
    model = ProductAttributeValue
    extra = 0


class ProductCategoryInline(admin.TabularInline):
    model = ProductCategory
    fk_name = "product"
    extra = 0
    min_num = 1
    validate_min = True


class ProductCollectionInline(admin.TabularInline):
    model = ProductCollection
    fk_name = "collection"
    extra = 0


class VariantMediaInline(admin.TabularInline):
    model = VariantMedia
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "categories_display", "brand", "base_price_toman", "is_active", "is_published")
    list_editable = ("is_active", "is_published")
    list_filter = ("categories", "brand", "is_active", "is_published")
    search_fields = ("name", "slug", "variants__sku", "categories__name")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (ProductVariantInline, ProductCategoryInline, ProductMediaInline, ProductAttributeValueInline)

    @admin.display(description=_("دسته‌بندی‌ها"))
    def categories_display(self, obj):
        return "، ".join(obj.categories.values_list("name", flat=True))

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("categories")

    def has_delete_permission(self, request, obj=None):
        return False


class VariantAttributeValueInline(admin.TabularInline):
    model = VariantAttributeValue
    extra = 0


@admin.register(ProductVariant)
class ProductVariantAdmin(admin.ModelAdmin):
    list_display = ("sku", "product", "price_override_toman", "is_active")
    list_filter = ("is_active",)
    search_fields = ("sku", "product__name")
    inlines = (VariantAttributeValueInline, VariantMediaInline)
    list_editable = ("is_active",)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Collection)
class CollectionAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (ProductCollectionInline,)
