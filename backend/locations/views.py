"""Public, read-only geographic reference APIs."""

import re

from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny

from locations.models import City, Province
from locations.serializers import CityPublicSerializer, ProvincePublicSerializer

_MAX_BIGINT = 9_223_372_036_854_775_807
# ASCII digits only: int() would also accept Persian/Arabic-Indic digits.
_ASCII_ID_PATTERN = re.compile(r"\A[0-9]{1,19}\Z")


class ProvinceListView(ListAPIView):
    """List active provinces. Public; the global IsAuthenticated is overridden."""

    permission_classes = (AllowAny,)
    serializer_class = ProvincePublicSerializer

    def get_queryset(self):
        return Province.objects.filter(is_active=True).order_by("name", "id")


class CityListView(ListAPIView):
    """List active cities of active provinces, optionally for one province."""

    permission_classes = (AllowAny,)
    serializer_class = CityPublicSerializer

    def get_queryset(self):
        queryset = City.objects.filter(is_active=True, province__is_active=True)
        province_id = self._parse_province_id()
        if province_id is not None:
            queryset = queryset.filter(province_id=province_id)
        return queryset.order_by("name", "id")

    def _parse_province_id(self):
        values = self.request.query_params.getlist("province_id")
        if not values:
            return None

        error = ValidationError({"province_id": ["Enter a valid province ID."]})
        if len(values) != 1 or _ASCII_ID_PATTERN.fullmatch(values[0]) is None:
            raise error
        province_id = int(values[0])
        if not 1 <= province_id <= _MAX_BIGINT:
            raise error
        return province_id
