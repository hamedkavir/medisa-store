from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.models import Product
from catalog.public_api import PublicProductSerializer
from wishlists.models import WishlistItem
from wishlists.services import add_product, get_wishlist, merge_wishlist


def _wishlist(request, create=True):
    return get_wishlist(user=request.user, guest_token=request.headers.get("X-MEDISA-GUEST-CART"), create=create)


def _error(error):
    return serializers.ValidationError(getattr(error, "messages", [str(error)]))


class WishlistView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request):
        try:
            wishlist = _wishlist(request)
        except DjangoValidationError as error:
            raise _error(error) from None
        items = wishlist.items.filter(product__is_active=True, product__is_published=True).select_related("product__brand").prefetch_related("product__categories", "product__media", "product__variants__inventory_balances__warehouse", "product__variants__media")
        return Response({"items": [{"id": str(item.pk), "product": PublicProductSerializer(item.product, context={"request": request}).data} for item in items]})

    def post(self, request):
        try:
            wishlist = _wishlist(request)
            item = add_product(wishlist=wishlist, product_id=request.data.get("product_id"))
        except DjangoValidationError as error:
            raise _error(error) from None
        except (TypeError, ValueError):
            raise serializers.ValidationError({"product_id": "شناسه محصول معتبر نیست."}) from None
        return Response({"id": str(item.pk)}, status=status.HTTP_201_CREATED)


class WishlistItemDeleteView(APIView):
    permission_classes = (AllowAny,)

    def delete(self, request, pk):
        try:
            wishlist = _wishlist(request, create=True)
        except DjangoValidationError as error:
            raise _error(error) from None
        WishlistItem.objects.filter(wishlist=wishlist, pk=pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WishlistMergeView(APIView):
    def post(self, request):
        try:
            merge_wishlist(user=request.user, guest_token=request.headers.get("X-MEDISA-GUEST-CART"))
        except DjangoValidationError as error:
            raise _error(error) from None
        return Response({"merged": True})
