"""Read-only public serializers for geographic reference data."""

from rest_framework import serializers

from locations.models import City, Province


class ProvincePublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Province
        fields = ("id", "name")
        read_only_fields = fields


class CityPublicSerializer(serializers.ModelSerializer):
    province_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = City
        fields = ("id", "name", "province_id")
        read_only_fields = fields
