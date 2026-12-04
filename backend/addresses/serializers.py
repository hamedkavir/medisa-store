import re
from collections.abc import Mapping

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from addresses.models import CustomerAddress, normalize_address_text, normalize_postal_code
from locations.models import City, Province


_MAX_BIGINT = 9_223_372_036_854_775_807
_ASCII_ID = re.compile(r"\A[0-9]{1,19}\Z")
_POSTAL_CODE = re.compile(r"\A[0-9]{10}\Z")
_SERVER_CONTROLLED_FIELDS = {
    "id", "user", "user_id", "is_default", "created_at", "updated_at",
}


class IdentifierField(serializers.Field):
    default_error_messages = {"invalid": "Enter a valid positive integer ID."}

    def to_internal_value(self, data):
        if isinstance(data, bool):
            self.fail("invalid")
        if isinstance(data, int):
            value = data
        elif isinstance(data, str) and _ASCII_ID.fullmatch(data):
            value = int(data)
        else:
            self.fail("invalid")
        if not 1 <= value <= _MAX_BIGINT:
            self.fail("invalid")
        return value

    def to_representation(self, value):
        return value


class AddressTextField(serializers.Field):
    default_error_messages = {"invalid": "Expected a text value."}

    def __init__(self, *args, **kwargs):
        self.max_length = kwargs.pop("max_length", None)
        self.allow_blank = kwargs.pop("allow_blank", False)
        super().__init__(*args, **kwargs)

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        try:
            value = normalize_address_text(data)
        except DjangoValidationError:
            raise serializers.ValidationError("Contains prohibited characters.") from None
        if not value and self.allow_blank:
            return None
        if self.max_length is not None and len(value) > self.max_length:
            raise serializers.ValidationError(
                f"Ensure this field has no more than {self.max_length} characters."
            )
        if not value and not self.allow_blank:
            raise serializers.ValidationError("This field may not be blank.")
        return value


class PostalCodeField(serializers.Field):
    default_error_messages = {"invalid": "Enter exactly 10 digits."}

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        value = normalize_postal_code(data)
        if not _POSTAL_CODE.fullmatch(value):
            self.fail("invalid")
        return value

    def to_representation(self, value):
        return value


class RecipientPhoneField(serializers.Field):
    default_error_messages = {"invalid": "Expected a text value."}

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        if not data.strip():
            return None
        from accounts.phone_numbers import normalize_iranian_mobile
        try:
            return normalize_iranian_mobile(data)
        except DjangoValidationError:
            raise serializers.ValidationError("Enter a valid Iranian mobile number.") from None

    def to_representation(self, value):
        return value


class CustomerAddressWriteSerializer(serializers.ModelSerializer):
    city_id = IdentifierField(source="city")
    province_id = IdentifierField(required=False, write_only=True)
    title = AddressTextField(max_length=50, required=False, allow_null=True, allow_blank=True)
    recipient_first_name = AddressTextField(max_length=100)
    recipient_last_name = AddressTextField(max_length=100)
    recipient_phone = RecipientPhoneField(required=False, allow_null=True)
    district = AddressTextField(max_length=100, required=False, allow_null=True, allow_blank=True)
    street = AddressTextField(max_length=200)
    plaque = AddressTextField(max_length=20)
    unit = AddressTextField(max_length=20, required=False, allow_null=True, allow_blank=True)
    alley = AddressTextField(max_length=200, required=False, allow_null=True, allow_blank=True)
    postal_code = PostalCodeField()
    additional_info = AddressTextField(max_length=500, required=False, allow_null=True, allow_blank=True)

    class Meta:
        model = CustomerAddress
        fields = (
            "title", "recipient_first_name", "recipient_last_name",
            "recipient_phone", "city_id", "province_id", "district",
            "street", "alley", "plaque", "unit", "postal_code",
            "additional_info",
        )

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            if "province_id" in data and "city_id" not in data:
                raise serializers.ValidationError({
                    "province_id": ["province_id requires city_id."]
                })
            forbidden = sorted(_SERVER_CONTROLLED_FIELDS.intersection(data))
            if forbidden:
                raise serializers.ValidationError({
                    field: ["This field is server-controlled."]
                    for field in forbidden
                })
        return super().to_internal_value(data)

    def validate(self, attrs):
        raw = self.initial_data if isinstance(self.initial_data, dict) else {}
        has_city = "city_id" in raw
        has_province = "province_id" in raw
        if has_province and not has_city:
            raise serializers.ValidationError({
                "province_id": ["province_id requires city_id."]
            })
        if "city" in attrs:
            try:
                city = City.objects.select_related("province").get(
                    pk=attrs["city"], is_active=True, province__is_active=True
                )
            except City.DoesNotExist:
                raise serializers.ValidationError({
                    "city_id": ["Select an active city."]
                }) from None
            if has_province:
                province_id = attrs.pop("province_id")
                if not Province.objects.filter(pk=province_id, is_active=True).exists():
                    raise serializers.ValidationError({
                        "province_id": ["Select an active province."]
                    })
                if city.province_id != province_id:
                    raise serializers.ValidationError({
                        "city_id": ["The city does not belong to the selected province."]
                    })
            attrs["city"] = city
        return attrs


class AddressProvinceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Province
        fields = ("id", "name")


class AddressCitySerializer(serializers.ModelSerializer):
    province = AddressProvinceSerializer(read_only=True)

    class Meta:
        model = City
        fields = ("id", "name", "province")


class CustomerAddressSerializer(serializers.ModelSerializer):
    city = AddressCitySerializer(read_only=True)
    province = serializers.SerializerMethodField()
    recipient_phone = serializers.SerializerMethodField()

    class Meta:
        model = CustomerAddress
        fields = (
            "id", "title", "recipient_first_name", "recipient_last_name",
            "recipient_phone", "city", "province", "district", "street",
            "alley", "plaque", "unit", "postal_code", "additional_info",
            "is_default", "created_at", "updated_at",
        )
        read_only_fields = fields

    def get_province(self, obj):
        return AddressProvinceSerializer(obj.city.province).data

    def get_recipient_phone(self, obj):
        return obj.recipient_phone or obj.user.phone_number
