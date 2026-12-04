"""Public serializers for geographic reference data."""

from rest_framework import serializers

from locations.models import City, Province


class ProvinceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Province
        fields = ("id", "name")


class CitySerializer(serializers.ModelSerializer):
    province_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = City
        fields = ("id", "name", "province_id")
