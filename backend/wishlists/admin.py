from django.contrib import admin

from wishlists.models import Wishlist, WishlistItem


class WishlistItemInline(admin.TabularInline):
    model = WishlistItem
    extra = 0
    autocomplete_fields = ("product",)


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "created_at", "updated_at")
    search_fields = ("customer__phone_number", "guest_token_hash")
    inlines = (WishlistItemInline,)
