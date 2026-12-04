"""Read-only public API views for active provinces and cities."""

import re

from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny

from locations.models import City, Province
from locations.serializers import CitySerializer, ProvinceSerializer


_MAX_BIGINT = 9_223_372_036_854_775_807
_ASCII_POSITIVE_INTEGER = re.compile(r"[1-9][0-9]*", re.ASCII)


def _province_id_from_query(request):
    raw_value = request.query_params.get("province_id")
    if raw_value is None:
        return None
    if not _ASCII_POSITIVE_INTEGER.fullmatch(raw_value):
        raise ValidationError(
            {"province_id": "Enter a valid positive integer province ID."}
        )
    value = int(raw_value)
    if value > _MAX_BIGINT:
        raise ValidationError(
            {"province_id": "Enter a valid positive integer province ID."}
        )
    return value


class PublicProvinceListView(ListAPIView):
    """List active provinces without exposing source/import metadata."""

    permission_classes = (AllowAny,)
    serializer_class = ProvinceSerializer

    def get_queryset(self):
        return Province.objects.filter(is_active=True).order_by("name", "pk")


class PublicCityListView(ListAPIView):
    """List active cities belonging to active provinces."""

    permission_classes = (AllowAny,)
    serializer_class = CitySerializer

    def get_queryset(self):
        queryset = City.objects.filter(
            is_active=True,
            province__is_active=True,
        ).select_related("province")
        province_id = _province_id_from_query(self.request)
        if province_id is not None:
            queryset = queryset.filter(province_id=province_id)
        return queryset.order_by("name", "province__name", "pk")
