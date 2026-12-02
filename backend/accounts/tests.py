"""Tests for Iranian mobile phone normalization and its UserManager integration.

Every test here is database-independent: all classes extend ``SimpleTestCase``
(which fails on any database query), and the manager tests patch out the two
operations that would touch PostgreSQL (``User.validate_unique`` and
``User.save``). ``manage.py test`` therefore does not create a test database
for this module.
"""

from unittest import mock

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from accounts.models import User, phone_number_validator
from accounts.phone_numbers import (
    PHONE_NUMBER_INVALID_CODE,
    PHONE_NUMBER_INVALID_MESSAGE,
    normalize_iranian_mobile,
)

CANONICAL = "+989121234567"

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
ARABIC_INDIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"


def _with_digits(ascii_text, digits):
    """Rewrite the ASCII digits of ``ascii_text`` using another digit system."""
    return "".join(
        digits[int(char)] if char.isascii() and char.isdigit() else char
        for char in ascii_text
    )


class NormalizeIranianMobileAcceptedInputTests(SimpleTestCase):
    def assertNormalizesTo(self, raw, expected=CANONICAL):
        self.assertEqual(normalize_iranian_mobile(raw), expected, msg=repr(raw))

    def test_digit_fixtures_use_the_intended_unicode_ranges(self):
        # Guards against an editor or copy/paste silently altering the literals.
        self.assertEqual(PERSIAN_DIGITS, "".join(chr(0x06F0 + i) for i in range(10)))
        self.assertEqual(
            ARABIC_INDIC_DIGITS, "".join(chr(0x0660 + i) for i in range(10))
        )

    def test_all_supported_prefix_formats_give_the_same_canonical_number(self):
        for raw in [
            "09121234567",
            "+989121234567",
            "00989121234567",
            "989121234567",
            "9121234567",
        ]:
            with self.subTest(raw=raw):
                self.assertNormalizesTo(raw)

    def test_persian_digits_from_the_requirements(self):
        self.assertNormalizesTo("۰۹۱۲۱۲۳۴۵۶۷")

    def test_arabic_indic_digits_from_the_requirements(self):
        self.assertNormalizesTo("٠٩١٢١٢٣٤٥٦٧")

    def test_persian_and_arabic_indic_digits_in_every_prefix_format(self):
        for digits in (PERSIAN_DIGITS, ARABIC_INDIC_DIGITS):
            for raw in [
                "09121234567",
                "+989121234567",
                "00989121234567",
                "989121234567",
                "9121234567",
            ]:
                converted = _with_digits(raw, digits)
                with self.subTest(raw=converted):
                    self.assertNormalizesTo(converted)

    def test_spaces_hyphens_and_parentheses_are_ignored(self):
        for raw in [
            "0912 123 4567",
            "0912-123-4567",
            "(0912) 123-4567",
            "(0912)1234567",
            "+98 912 123 4567",
            "+98-912-123-4567",
            "+98 (912) 123-4567",
            "0098 912 123 4567",
            "98 912 123 4567",
            "912 123 4567",
            "(0912)-123-4567",
            "  09121234567  ",
            "09121234567\n",
            "0912\u00a0123\u00a04567",  # no-break spaces
            "0912\u200c1234567",  # zero-width non-joiner
            "\u200f09121234567\u200f",  # RTL marks
        ]:
            with self.subTest(raw=raw):
                self.assertNormalizesTo(raw)

    def test_separators_combined_with_persian_digits(self):
        self.assertNormalizesTo("۰۹۱۲ ۱۲۳ ۴۵۶۷")
        self.assertNormalizesTo("(۰۹۱۲) ۱۲۳-۴۵۶۷")

    def test_other_valid_mobile_numbers_keep_their_digits(self):
        self.assertNormalizesTo("09351234567", "+989351234567")
        self.assertNormalizesTo("09901234567", "+989901234567")
        self.assertNormalizesTo("۰۹۳۵۱۲۳۴۵۶۷", "+989351234567")

    def test_listed_mobile_ndc_ranges_9981_and_99830_are_accepted(self):
        self.assertNormalizesTo("09981123456", "+989981123456")
        self.assertNormalizesTo("+989983012345", "+989983012345")

    def test_output_is_idempotent_and_passes_the_e164_field_validator(self):
        once = normalize_iranian_mobile("0912 123 4567")
        self.assertEqual(normalize_iranian_mobile(once), once)
        phone_number_validator(once)  # must not raise


class NormalizeIranianMobileRejectedInputTests(SimpleTestCase):
    REJECTED = {
        "non-string input": [None, 9121234567, 989121234567, b"09121234567", [], 9.12],
        "empty or blank": ["", " ", "   ", "\n", "\t"],
        "landline numbers": [
            "02112345678",
            "+982112345678",
            "00982112345678",
            "982112345678",
            "2112345678",
            "(021) 1234 5678",
            "03112345678",
        ],
        "foreign numbers": [
            "+14155552671",
            "+447911123456",
            "00447911123456",
            "+919121234567",
            "+90 532 123 4567",
        ],
        "too short": [
            "0912123456",
            "912123456",
            "+98912123456",
            "0098912123456",
            "98912123456",
            "09",
            "9",
            "+98",
            "+",
        ],
        "too long": [
            "091212345678",
            "91212345678",
            "+9891212345678",
            "0098912123456789",
            "0912123456789",
            "0" * 1000,
            "9" * 41,
        ],
        "letters and symbols": [
            "0912abc4567",
            "09121234567x",
            "x09121234567",
            "O9121234567",  # capital letter O, not zero
            "0912l234567",  # lowercase L, not one
            "phone",
            "0912#1234567",
            "0912.123.4567",
            "0912/123/4567",
            "0912,123,4567",
            "0912_1234567",
            "09121234567!",
        ],
        "misplaced plus sign": [
            "++989121234567",
            "98+9121234567",
            "0912+1234567",
            "09121234567+",
            "(+98)9121234567",
            "+ +989121234567",
        ],
        "plus combined with a local prefix": [
            "+09121234567",
            "+0098 9121234567",
            "+98 09121234567",  # trunk zero after the country code
            "0098 09121234567",
            "98 09121234567",
        ],
        "malformed parentheses": [
            "(0912 123-4567",
            "0912) 123-4567",
            ")0912(1234567",
            "((0912))1234567",
            "()09121234567",
            "(0912)(123)4567",
            "(-0912)1234567",
        ],
        "malformed hyphens": [
            "-09121234567",
            "09121234567-",
            "0912--1234567",
            "+-989121234567",
            "(0912)--1234567",
            "0912-",
        ],
        "other unicode digits and whitespace": [
            "０９１２１２３４５６７",  # fullwidth digits
            "०९१२१२३४५६७",  # Devanagari digits
            "0912\t1234567",
            "0912\n1234567",
            "0912\u2009123\u20094567",  # thin spaces are not whitelisted
        ],
        "ambiguous 98-prefixed national number": [
            "9891234567",
            "09891234567",
            "+989891234567",
            "989891234567",
        ],
        "not a mobile range": [
            "01121234567",
            "08121234567",
            "+988121234567",
        ],
    }

    def test_every_invalid_input_is_rejected(self):
        for category, values in self.REJECTED.items():
            for raw in values:
                with self.subTest(category=category, raw=raw):
                    with self.assertRaises(ValidationError):
                        normalize_iranian_mobile(raw)

    def test_all_rejections_use_one_consistent_error(self):
        for category, values in self.REJECTED.items():
            for raw in values:
                with self.subTest(category=category, raw=raw):
                    with self.assertRaises(ValidationError) as caught:
                        normalize_iranian_mobile(raw)
                    error = caught.exception
                    self.assertEqual(error.code, PHONE_NUMBER_INVALID_CODE)
                    self.assertEqual(
                        error.messages, [str(PHONE_NUMBER_INVALID_MESSAGE)]
                    )

    def test_error_message_does_not_echo_the_input(self):
        with self.assertRaises(ValidationError) as caught:
            normalize_iranian_mobile("0912-SECRET-4567")
        self.assertNotIn("SECRET", " ".join(caught.exception.messages))


def _fake_set_password(user, raw_password):
    """Cheap stand-in for hashing, used by tests that loop over many inputs."""
    user.password = "fake-hash-" + raw_password


class UserManagerPhoneNormalizationTests(SimpleTestCase):
    """UserManager must normalize through the shared function.

    ``validate_unique`` (a SELECT) and ``save`` (an INSERT) are patched out so
    nothing reaches PostgreSQL. ``full_clean`` still runs, so the E.164 field
    validator is exercised on the normalized value.
    """

    ACCEPTED_FORMATS = [
        "09121234567",
        "+989121234567",
        "00989121234567",
        "989121234567",
        "9121234567",
        "۰۹۱۲۱۲۳۴۵۶۷",
        "٠٩١٢١٢٣٤٥٦٧",
        "(0912) 123-4567",
    ]

    def setUp(self):
        self.validate_unique_mock = mock.patch.object(User, "validate_unique").start()
        self.save_mock = mock.patch.object(User, "save").start()
        self.addCleanup(mock.patch.stopall)

    def _cheap_hashing(self):
        return mock.patch.object(
            User, "set_password", autospec=True, side_effect=_fake_set_password
        )

    def test_create_user_normalizes_every_accepted_format(self):
        for raw in self.ACCEPTED_FORMATS:
            with self.subTest(raw=raw):
                user = User.objects.create_user(raw)
                self.assertEqual(user.phone_number, CANONICAL)

    def test_create_superuser_normalizes_every_accepted_format(self):
        with self._cheap_hashing():
            for raw in self.ACCEPTED_FORMATS:
                with self.subTest(raw=raw):
                    user = User.objects.create_superuser(raw, password="pw-12345678")
                    self.assertEqual(user.phone_number, CANONICAL)

    def test_create_user_defaults_are_preserved(self):
        user = User.objects.create_user("09121234567")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.validate_unique_mock.assert_called_once()  # full_clean ran
        self.save_mock.assert_called_once()

    def test_create_user_with_password_hashes_it(self):
        user = User.objects.create_user("09121234567", password="a-strong-pass-1")
        self.assertEqual(user.phone_number, CANONICAL)
        self.assertTrue(user.has_usable_password())
        self.assertNotEqual(user.password, "a-strong-pass-1")
        self.assertTrue(user.check_password("a-strong-pass-1"))

    def test_create_superuser_flags_are_preserved(self):
        user = User.objects.create_superuser("09121234567", password="a-strong-pass-1")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_active)
        self.save_mock.assert_called_once()
        self.assertTrue(user.check_password("a-strong-pass-1"))

    def test_both_creators_store_the_same_value_for_the_same_person(self):
        with self._cheap_hashing():
            regular = User.objects.create_user("۰۹۱۲۱۲۳۴۵۶۷")
            admin = User.objects.create_superuser(
                "+98 912 123 4567", password="pw-12345678"
            )
        self.assertEqual(regular.phone_number, admin.phone_number)

    def test_create_user_rejects_invalid_numbers_without_saving(self):
        for raw in ["02112345678", "+14155552671", "0912123456", "abc", "   "]:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError) as caught:
                    User.objects.create_user(raw)
                self.assertEqual(caught.exception.code, PHONE_NUMBER_INVALID_CODE)
        self.save_mock.assert_not_called()

    def test_create_superuser_rejects_invalid_numbers_without_saving(self):
        with self._cheap_hashing():
            with self.assertRaises(ValidationError) as caught:
                User.objects.create_superuser("02112345678", password="pw-12345678")
        self.assertEqual(caught.exception.code, PHONE_NUMBER_INVALID_CODE)
        self.save_mock.assert_not_called()

    def test_non_string_phone_numbers_are_rejected(self):
        with self.assertRaises(ValidationError):
            User.objects.create_user(9121234567)
        self.save_mock.assert_not_called()

    def test_missing_phone_number_keeps_the_existing_value_error(self):
        for raw in [None, ""]:
            with self.subTest(raw=raw):
                with self.assertRaisesMessage(
                    ValueError, "A phone number is required."
                ):
                    User.objects.create_user(raw)
        self.save_mock.assert_not_called()

    def test_superuser_without_password_keeps_the_existing_value_error(self):
        with self.assertRaisesMessage(ValueError, "Superusers must have a password."):
            User.objects.create_superuser("09121234567")
        self.save_mock.assert_not_called()


class UserModelContractTests(SimpleTestCase):
    """The schema-level rules must be untouched by this change."""

    def test_phone_number_field_is_still_unique_and_e164_validated(self):
        field = User._meta.get_field("phone_number")
        self.assertTrue(field.unique)
        self.assertEqual(field.max_length, 16)
        self.assertIn(phone_number_validator, field.validators)

    def test_e164_validator_still_rejects_non_canonical_input(self):
        phone_number_validator(CANONICAL)  # must not raise
        for raw in ["09121234567", "9121234567", "+0912", "989121234567"]:
            with self.subTest(raw=raw):
                with self.assertRaises(ValidationError):
                    phone_number_validator(raw)

    def test_username_field_is_still_phone_number(self):
        self.assertEqual(User.USERNAME_FIELD, "phone_number")