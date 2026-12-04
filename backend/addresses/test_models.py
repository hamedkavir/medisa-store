from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from accounts.models import User
from addresses.models import CustomerAddress, normalize_address_text
from locations.models import City, Province


class CustomerAddressModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone_number="09121234567")
        self.other_user = User.objects.create_user(phone_number="09121234568")
        self.province = Province.objects.create(name="تهران")
        self.city = City.objects.create(name="تهران", province=self.province)

    def fields(self, **overrides):
        values = {
            "user": self.user,
            "recipient_first_name": "حامد",
            "recipient_last_name": "احمدی",
            "city": self.city,
            "postal_code": "0123456789",
            "street": "خیابان نمونه",
            "plaque": "۱۲",
        }
        values.update(overrides)
        return values

    def make(self, **overrides):
        return CustomerAddress.objects.create(**self.fields(**overrides))

    def test_creation_and_optional_fields(self):
        address = self.make()
        self.assertIsNone(address.title)
        self.assertIsNone(address.recipient_phone)
        self.assertIsNone(address.district)
        self.assertIsNone(address.unit)
        self.assertIsNone(address.alley)
        self.assertIsNone(address.additional_info)
        self.assertFalse(address.is_default)

    def test_user_cascade_and_city_protect(self):
        address = self.make()
        address_id = address.pk
        with self.assertRaises(ProtectedError):
            self.city.delete()
        self.user.delete()
        self.assertFalse(CustomerAddress.objects.filter(pk=address_id).exists())

    def test_postal_code_normalizes_persian_and_arabic_digits(self):
        address = CustomerAddress(**self.fields(postal_code="۰۱۲۳۴۵۶۷۸۹"))
        address.full_clean()
        self.assertEqual(address.postal_code, "0123456789")
        address.postal_code = "٠١٢٣٤٥٦٧٨٩"
        address.full_clean()
        self.assertEqual(address.postal_code, "0123456789")

    def test_postal_code_requires_ten_digits(self):
        for value in ("123456789", "12345678901", "12345-6789"):
            with self.subTest(value=value):
                address = CustomerAddress(**self.fields(postal_code=value))
                with self.assertRaises(ValidationError) as error:
                    address.full_clean()
                self.assertIn("postal_code", error.exception.message_dict)

    def test_recipient_phone_uses_shared_normalizer(self):
        address = CustomerAddress(
            **self.fields(recipient_phone="۰۹۱۲۱۲۳۴۵۶۷")
        )
        address.full_clean()
        self.assertEqual(address.recipient_phone, "+989121234567")

    def test_text_normalization(self):
        self.assertEqual(normalize_address_text("ي ى ك"), "ی ی ک")
        self.assertEqual(normalize_address_text("  خیابان   نمونه  "), "خیابان نمونه")
        self.assertEqual(normalize_address_text("می‌روم، پلاک ۱۲!"), "می‌روم، پلاک ۱۲!")
        self.assertEqual(normalize_address_text("Cafe\u0301"), "Café")
        for value in ("الف\x00ب", "الف\u200eب", "الف\u2066ب"):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    normalize_address_text(value)

    def test_optional_whitespace_fields_become_null_on_full_clean(self):
        address = CustomerAddress(**self.fields(
            title="  ", district=" ", unit=" ", alley=" ", additional_info=" "
        ))
        address.full_clean()
        self.assertIsNone(address.title)
        self.assertIsNone(address.district)
        self.assertIsNone(address.unit)
        self.assertIsNone(address.alley)
        self.assertIsNone(address.additional_info)

    def test_required_text_fields_reject_blank(self):
        for field in ("recipient_first_name", "recipient_last_name", "street", "plaque"):
            address = CustomerAddress(**self.fields(**{field: "  "}))
            with self.subTest(field=field):
                with self.assertRaises(ValidationError) as error:
                    address.full_clean()
                self.assertIn(field, error.exception.message_dict)

    def test_field_lengths_match_contract(self):
        expected = {
            "title": 50, "recipient_first_name": 100,
            "recipient_last_name": 100, "recipient_phone": 16,
            "postal_code": 10, "district": 100, "street": 200,
            "plaque": 20, "unit": 20, "alley": 200,
            "additional_info": 500,
        }
        for name, length in expected.items():
            self.assertEqual(CustomerAddress._meta.get_field(name).max_length, length)
        self.assertNotIn("address_line", {
            field.name for field in CustomerAddress._meta.get_fields()
        })

    def test_only_one_default_per_user_at_database_level(self):
        self.make(is_default=True)
        conflicting = CustomerAddress(**self.fields(
            postal_code="9876543210", is_default=True
        ))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                conflicting.save()

    def test_multiple_non_default_and_per_user_defaults_are_allowed(self):
        first = self.make(is_default=False)
        second = self.make(is_default=False, postal_code="9876543210")
        other = self.make(
            user=self.other_user, is_default=True, postal_code="1111111111"
        )
        self.assertNotEqual(first.pk, second.pk)
        self.assertTrue(other.is_default)
