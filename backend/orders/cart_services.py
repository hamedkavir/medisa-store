import hashlib
import secrets
import uuid

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from addresses.permissions import is_active_customer
from catalog.models import ProductVariant
from inventory.models import InventoryBalance
from orders.models import Cart, CartItem


def _token_hash(token):
    if not isinstance(token, str) or len(token) < 40:
        raise ValidationError("شناسه سبد مهمان نامعتبر است.")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@transaction.atomic
def create_guest_cart():
    token = secrets.token_urlsafe(32)
    cart = Cart.objects.create(guest_token_hash=_token_hash(token))
    return cart, token


@transaction.atomic
def get_customer_cart(user):
    try:
        locked = get_user_model().objects.select_for_update().get(pk=user.pk)
    except get_user_model().DoesNotExist:
        raise ValidationError("حساب مشتری پیدا نشد.") from None
    if not is_active_customer(locked):
        raise ValidationError("این حساب اجازه استفاده از سبد خرید را ندارد.")
    cart, _ = Cart.objects.get_or_create(customer=locked)
    return Cart.objects.select_for_update().get(pk=cart.pk)


def get_guest_cart(token):
    try:
        return Cart.objects.get(guest_token_hash=_token_hash(token), customer__isnull=True)
    except Cart.DoesNotExist:
        raise ValidationError("سبد مهمان پیدا نشد.") from None


@transaction.atomic
def add_cart_item(*, cart_id, variant_id, quantity):
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1 or quantity > 100:
        raise ValidationError("تعداد باید بین ۱ تا ۱۰۰ باشد.")
    cart = Cart.objects.select_for_update().get(pk=cart_id)
    try:
        variant = ProductVariant.objects.select_related("product").get(pk=variant_id, is_active=True, product__is_active=True, product__is_published=True)
    except ProductVariant.DoesNotExist:
        raise ValidationError("این مدل در حال حاضر قابل افزودن به سبد نیست.") from None
    item = CartItem.objects.select_for_update().filter(cart=cart, variant=variant).first()
    new_quantity = quantity + (item.quantity if item else 0)
    if new_quantity > 100:
        raise ValidationError("تعداد این مدل در سبد نمی‌تواند از ۱۰۰ بیشتر شود.")
    available = sum(max(0, balance.sellable_quantity - balance.reserved_quantity) for balance in InventoryBalance.objects.filter(product_variant=variant, warehouse__is_active=True))
    if new_quantity > available:
        raise ValidationError("موجودی این مدل برای تعداد درخواستی کافی نیست.")
    if item:
        item.quantity = new_quantity
        item.save(update_fields=("quantity", "updated_at"))
    else:
        item = CartItem.objects.create(cart=cart, variant=variant, quantity=quantity)
    return item


@transaction.atomic
def set_cart_item_quantity(*, cart_id, item_id, quantity):
    if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 100:
        raise ValidationError("تعداد باید بین ۱ تا ۱۰۰ باشد.")
    Cart.objects.select_for_update().get(pk=cart_id)
    try:
        item = CartItem.objects.select_for_update().get(pk=item_id, cart_id=cart_id)
    except CartItem.DoesNotExist:
        raise ValidationError("قلم سبد پیدا نشد.") from None
    if not item.variant.is_active or not item.variant.product.is_active or not item.variant.product.is_published:
        raise ValidationError("این مدل در حال حاضر قابل خرید نیست.")
    available = sum(max(0, balance.sellable_quantity - balance.reserved_quantity) for balance in InventoryBalance.objects.filter(product_variant=item.variant_id, warehouse__is_active=True))
    if quantity > available:
        raise ValidationError("موجودی این مدل برای تعداد درخواستی کافی نیست.")
    item.quantity = quantity
    item.save(update_fields=("quantity", "updated_at"))
    return item


@transaction.atomic
def remove_cart_item(*, cart_id, item_id):
    Cart.objects.select_for_update().get(pk=cart_id)
    return CartItem.objects.filter(pk=item_id, cart_id=cart_id).delete()[0] > 0


@transaction.atomic
def merge_guest_cart(*, user, guest_token):
    try:
        locked_user = get_user_model().objects.select_for_update().get(pk=user.pk)
    except get_user_model().DoesNotExist:
        raise ValidationError("حساب مشتری پیدا نشد.") from None
    if not is_active_customer(locked_user):
        raise ValidationError("این حساب اجازه ادغام سبد را ندارد.")
    try:
        guest = Cart.objects.select_for_update().get(guest_token_hash=_token_hash(guest_token), customer__isnull=True)
    except Cart.DoesNotExist:
        # A retried merge after a lost response is safe: the guest cart has
        # already been consumed and the authenticated customer's cart is stable.
        target, _ = Cart.objects.get_or_create(customer=locked_user)
        return Cart.objects.select_for_update().get(pk=target.pk)
    target, _ = Cart.objects.get_or_create(customer=locked_user)
    target = Cart.objects.select_for_update().get(pk=target.pk)
    lines = list(CartItem.objects.select_for_update().filter(cart=guest).order_by("variant_id", "pk"))
    for line in lines:
        existing = CartItem.objects.select_for_update().filter(cart=target, variant_id=line.variant_id).first()
        if existing:
            existing.quantity = min(100, existing.quantity + line.quantity)
            existing.save(update_fields=("quantity", "updated_at"))
        else:
            CartItem.objects.create(cart=target, variant_id=line.variant_id, quantity=line.quantity)
    guest.delete()
    return target


def cart_fingerprint_items(cart):
    return list(cart.items.order_by("variant_id").values_list("variant_id", "quantity"))
