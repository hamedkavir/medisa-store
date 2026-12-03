from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from unittest.mock import patch

from accounts.models import User
from addresses.models import CustomerAddress, normalize_address_text
from locations.models import City, Province


class CustomerAddressModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone_number="09121234567")
        self.other_user = User.objects.create_user(phone_number="09121234568")
        self.province = Province.objects.create(name="تهران")
        self.city = City.objects.create(name="تهران", province=self.province)

    def address_fields(self, **overrides):
        fields = {
            "user": self.user,
            "recipient_first_name": "هامد",
            "recipient_last_name": "احمدی",
            "city": self.city,
            "postal_code": "0123456789",
            "address_line": "خیابان نمونه",
            "plaque": "۱۲",
        }
        fields.update(overrides)
        return fields

    def make_unsaved_address(self, **overrides):
        return CustomerAddress(**self.address_fields(**overrides))

    def make_address(self, **overrides):
        return CustomerAddress.objects.create(**self.address_fields(**overrides))

    def test_address_creation_and_optional_fields(self):
        address = self.make_address()

        self.assertIsInstance(address.pk, int)
        self.assertFalse(address.is_default)
        self.assertIsNone(address.title)
        self.assertIsNone(address.recipient_phone)
        self.assertIsNone(address.unit)
        self.assertIsNone(address.alley)
        self.assertIsNone(address.additional_info)
        self.assertIsNotNone(address.created_at)
        self.assertIsNotNone(address.updated_at)

    def test_optional_fields_can_be_supplied(self):
        address = self.make_address(
            title="خانه",
            recipient_phone="09121234567",
            unit="۳",
            alley="کوچه نمونه",
            additional_info="طبقه دوم",
        )
        address.full_clean()
        address.save(update_fields=("recipient_phone",))

        self.assertEqual(address.title, "خانه")
        self.assertEqual(address.recipient_phone, "+989121234567")
        self.assertEqual(address.unit, "۳")
        self.assertEqual(address.alley, "کوچه نمونه")
        self.assertEqual(address.additional_info, "طبقه دوم")

    def test_user_relationship_and_cascade_delete(self):
        address = self.make_address()
        address_id = address.pk

        self.user.delete()

        self.assertFalse(CustomerAddress.objects.filter(pk=address_id).exists())

    def test_city_relationship_and_protect_delete(self):
        address = self.make_address()
        self.assertEqual(address.city, self.city)

        with self.assertRaises(ProtectedError):
            self.city.delete()

    def test_postal_code_normalizes_persian_and_arabic_indic_digits(self):
        address = self.make_address(postal_code="۰۱۲۳۴۵۶۷۸۹")
        address.full_clean()
        self.assertEqual(address.postal_code, "0123456789")

        address.postal_code = "٠١٢٣٤٥٦٧٨٩"
        address.full_clean()
        self.assertEqual(address.postal_code, "0123456789")

    def test_postal_code_requires_exactly_ten_ascii_digits_after_normalization(self):
        for invalid_code in ("123456789", "12345678901", "12345-6789", "1234 56789"):
            with self.subTest(invalid_code=invalid_code):
                address = self.make_unsaved_address(postal_code=invalid_code)
                with self.assertRaises(ValidationError) as error:
                    address.full_clean()
                self.assertIn("postal_code", error.exception.message_dict)

    def test_supplied_recipient_phone_uses_shared_iranian_normalizer(self):
        address = self.make_address(recipient_phone="۰۹۱۲۱۲۳۴۵۶۷")
        address.full_clean()
        self.assertEqual(address.recipient_phone, "+989121234567")

    def test_text_normalization_applies_unicode_nfc(self):
        self.assertEqual(normalize_address_text("Cafe\u0301"), "Café")

    def test_text_normalization_converts_arabic_letters(self):
        self.assertEqual(normalize_address_text("ي ى ك"), "ی ی ک")

    def test_text_normalization_trims_and_collapses_whitespace(self):
        self.assertEqual(
            normalize_address_text("  خیابان   نمونه　 اصلی  "),
            "خیابان نمونه اصلی",
        )

    def test_text_normalization_preserves_zwnj_and_punctuation(self):
        text = "می\u200cروم، پلاک ۱۲!"
        self.assertEqual(normalize_address_text(text), text)

    def test_text_normalization_rejects_cc_and_cf_except_zwnj(self):
        for prohibited in ("\x00", "\u200e", "\u2066"):
            with self.subTest(character=ord(prohibited)):
                with self.assertRaises(ValidationError):
                    normalize_address_text(f"نشانی{prohibited}نمونه")
        self.assertEqual(normalize_address_text("می\u200cروم"), "می\u200cروم")

    def test_optional_text_fields_become_null_when_empty_or_whitespace(self):
        optional_fields = ("title", "unit", "alley", "additional_info")
        for field_name in optional_fields:
            for empty_value in ("", "　  "):
                with self.subTest(field=field_name, value=empty_value):
                    address = self.make_address(**{field_name: empty_value})
                    address.full_clean()
                    address.save(update_fields=(field_name,))
                    address.refresh_from_db()
                    self.assertIsNone(getattr(address, field_name))

    def test_required_text_is_normalized_and_rejects_normalized_blank(self):
        address = self.make_address(
            recipient_first_name="  علي  ياسر ",
            address_line="  خیابان    نمونه  ",
        )
        address.full_clean()
        self.assertEqual(address.recipient_first_name, "علی یاسر")
        self.assertEqual(address.address_line, "خیابان نمونه")

        address.recipient_first_name = "　  "
        with self.assertRaises(ValidationError) as error:
            address.full_clean()
        self.assertIn("recipient_first_name", error.exception.message_dict)

    def test_phone_and_postal_code_are_not_passed_to_text_normalizer(self):
        address = self.make_address(
            recipient_phone="۰۹۱۲۱۲۳۴۵۶۷",
            postal_code="۰۱۲۳۴۵۶۷۸۹",
        )
        with patch(
            "addresses.models.normalize_address_text",
            wraps=normalize_address_text,
        ) as normalizer:
            address.full_clean()

        normalized_values = [call.args[0] for call in normalizer.call_args_list]
        self.assertNotIn(address.recipient_phone, normalized_values)
        self.assertNotIn(address.postal_code, normalized_values)
        self.assertEqual(address.recipient_phone, "+989121234567")
        self.assertEqual(address.postal_code, "0123456789")

    def test_excluded_optional_field_is_unchanged_during_partial_validation(self):
        address = self.make_address(alley="  Keep   unchanged  ")
        address.full_clean(exclude=("alley",))
        self.assertEqual(address.alley, "  Keep   unchanged  ")

    def test_blank_required_text_is_invalid(self):
        for field_name in (
            "recipient_first_name",
            "recipient_last_name",
            "address_line",
            "plaque",
        ):
            with self.subTest(field=field_name):
                address = self.make_address(**{field_name: "   "})
                with self.assertRaises(ValidationError) as error:
                    address.full_clean()
                self.assertIn(field_name, error.exception.message_dict)

    def test_field_lengths_match_the_approved_design(self):
        expected_lengths = {
            "title": 50,
            "recipient_first_name": 100,
            "recipient_last_name": 100,
            "recipient_phone": 16,
            "postal_code": 10,
            "address_line": 500,
            "plaque": 20,
            "unit": 20,
            "alley": 100,
            "additional_info": 500,
        }
        for field_name, expected_length in expected_lengths.items():
            with self.subTest(field=field_name):
                self.assertEqual(
                    CustomerAddress._meta.get_field(field_name).max_length,
                    expected_length,
                )

        address = self.make_unsaved_address(title="t" * 51)
        with self.assertRaises(ValidationError) as error:
            address.full_clean()
        self.assertIn("title", error.exception.message_dict)

    def test_database_allows_only_one_default_address_per_user(self):
        self.make_address(is_default=True)
        conflicting = CustomerAddress(
            user=self.user,
            recipient_first_name="مینا",
            recipient_last_name="رضایی",
            city=self.city,
            postal_code="9876543210",
            address_line="نشانی دوم",
            plaque="۲",
            is_default=True,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CustomerAddress.objects.bulk_create([conflicting])

    def test_multiple_non_default_addresses_are_allowed_for_one_user(self):
        first = self.make_address(is_default=False)
        second = self.make_address(
            is_default=False,
            recipient_first_name="مینا",
            postal_code="9876543210",
        )

        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(
            CustomerAddress.objects.filter(user=self.user, is_default=False).count(),
            2,
        )

    def test_different_users_may_each_have_a_default_address(self):
        first = self.make_address(is_default=True)
        second = self.make_address(user=self.other_user, is_default=True)

        self.assertTrue(first.is_default)
        self.assertTrue(second.is_default)
