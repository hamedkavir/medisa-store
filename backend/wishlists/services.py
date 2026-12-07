import hashlib

from django.core.exceptions import ValidationError
from django.db import transaction

from addresses.permissions import is_active_customer
from catalog.models import Product
from wishlists.models import Wishlist, WishlistItem


def _token_hash(token):
    if not isinstance(token, str) or len(token) < 40:
        raise ValidationError("شناسه سبد مهمان نامعتبر است.")
    return hashlib.sha256(token.encode()).hexdigest()


@transaction.atomic
def get_wishlist(*, user=None, guest_token=None, create=True):
    if user is not None and user.is_authenticated:
        if not is_active_customer(user):
            raise ValidationError("این حساب اجازه استفاده از علاقه‌مندی‌ها را ندارد.")
        wishlist, created = Wishlist.objects.get_or_create(customer=user)
        if created and guest_token:
            guest_hash = _token_hash(guest_token)
            guest = Wishlist.objects.select_for_update().filter(guest_token_hash=guest_hash).first()
            if guest:
                WishlistItem.objects.bulk_create([WishlistItem(wishlist=wishlist, product_id=pk) for pk in guest.items.values_list("product_id", flat=True).distinct()], ignore_conflicts=True)
                guest.delete()
        return wishlist
    if not guest_token:
        raise ValidationError("شناسه سبد مهمان لازم است.")
    token_hash = _token_hash(guest_token)
    if create:
        wishlist, _ = Wishlist.objects.get_or_create(guest_token_hash=token_hash)
        return wishlist
    wishlist = Wishlist.objects.filter(guest_token_hash=token_hash).first()
    if wishlist is None:
        raise ValidationError("فهرست مهمان پیدا نشد.")
    return wishlist


@transaction.atomic
def add_product(*, wishlist, product_id):
    product = Product.objects.filter(pk=product_id, is_active=True, is_published=True, variants__is_active=True).first()
    if product is None:
        raise ValidationError("این محصول در دسترس نیست.")
    item, _ = WishlistItem.objects.get_or_create(wishlist=wishlist, product=product)
    return item


@transaction.atomic
def merge_wishlist(*, user, guest_token):
    target = get_wishlist(user=user)
    guest = Wishlist.objects.select_for_update().filter(guest_token_hash=_token_hash(guest_token)).first()
    if guest:
        ids = guest.items.values_list("product_id", flat=True).distinct()
        WishlistItem.objects.bulk_create([WishlistItem(wishlist=target, product_id=pk) for pk in ids], ignore_conflicts=True)
        guest.delete()
    return target
