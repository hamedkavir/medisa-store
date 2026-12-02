"""Tests for Iranian mobile phone normalization, UserManager and the admin.

Every test here is database-independent: all classes extend ``SimpleTestCase``
(which fails on any database query), and tests that would touch PostgreSQL
patch out the operations that do (``User.validate_unique``, ``User.save``).
``manage.py test`` therefore does not create a test database for this module.
"""

from unittest import mock

from django.contrib import admin
from django.contrib.admin.utils import flatten_fieldsets
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.hashers import is_password_usable
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import RequestFactory, SimpleTestCase
from django.utils import timezone

from accounts.admin import UserAdmin
from accounts.forms import MedisaUserChangeForm, MedisaUserCreationForm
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


# ---------------------------------------------------------------------------
# Admin forms and ModelAdmin
# ---------------------------------------------------------------------------

STRONG_PASSWORD = "Tehran-Store-2026!x"
# Looks like a stored hash. It is only compared for equality, never verified.
FAKE_PASSWORD_HASH = "pbkdf2_sha256$1000000$fakesalt$fakehashvalue"

ADMIN_PHONE_FORMATS = [
    "09121234567",
    "+989121234567",
    "00989121234567",
    "989121234567",
    "9121234567",
    "۰۹۱۲۱۲۳۴۵۶۷",
    "٠٩١٢١٢٣٤٥٦٧",
    "0912 123 4567",
    "(0912) 123-4567",
    "+98 (912) 123-4567",  # 18 characters: longer than the model's max_length
]

ADMIN_INVALID_PHONES = [
    "02112345678",  # landline
    "+14155552671",  # foreign number
    "0912123456",  # too short
    "091212345678",  # too long
    "abc",
    "09121234567x",
    "09891234567",  # ambiguous 98-prefixed number
]


class _NoUniqueQueryMixin:
    """Patch out the uniqueness SELECT that ``ModelForm`` would run."""

    def setUp(self):
        super().setUp()
        self.validate_unique_mock = mock.patch.object(User, "validate_unique").start()
        self.addCleanup(mock.patch.stopall)


class UserCreationFormTests(_NoUniqueQueryMixin, SimpleTestCase):
    """The add form creates customers: phone number only, unusable password."""

    def _form(self, phone, **extra):
        return MedisaUserCreationForm(data={"phone_number": phone, **extra})

    def test_form_only_asks_for_the_phone_number(self):
        self.assertEqual(list(self._form(CANONICAL).fields), ["phone_number"])

    def test_form_has_no_password_or_privilege_fields(self):
        form = self._form(CANONICAL)
        for name in [
            "password",
            "password1",
            "password2",
            "usable_password",
            "is_staff",
            "is_superuser",
            "is_active",
            "groups",
            "user_permissions",
        ]:
            with self.subTest(field=name):
                self.assertNotIn(name, form.fields)

    def test_phone_number_is_normalized_for_every_accepted_format(self):
        for raw in ADMIN_PHONE_FORMATS:
            with self.subTest(raw=raw):
                form = self._form(raw)
                self.assertTrue(form.is_valid(), msg=form.errors.as_text())
                self.assertEqual(form.cleaned_data["phone_number"], CANONICAL)
                self.assertEqual(form.instance.phone_number, CANONICAL)

    def test_new_user_is_a_regular_customer_with_an_unusable_password(self):
        form = self._form("۰۹۱۲۱۲۳۴۵۶۷")
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertEqual(user.phone_number, CANONICAL)
        self.assertFalse(user.has_usable_password())
        self.assertFalse(is_password_usable(user.password))
        self.assertFalse(user.check_password("any-password-at-all"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.is_active)

    def test_saving_with_commit_stores_the_user_once_with_an_unusable_password(self):
        form = self._form("09121234567")
        with mock.patch.object(User, "save") as save_mock:
            user = form.save()
        save_mock.assert_called_once()
        self.assertEqual(user.phone_number, CANONICAL)
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_privileges_and_passwords_in_the_post_data_are_ignored(self):
        form = self._form(
            CANONICAL,
            is_staff="on",
            is_superuser="on",
            password="Sneaky-Pass-2026!z",
            password1=STRONG_PASSWORD,
            password2=STRONG_PASSWORD,
            groups="1",
            user_permissions="1",
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.has_usable_password())

    def test_invalid_phone_numbers_are_rejected_with_the_shared_error(self):
        for raw in ADMIN_INVALID_PHONES:
            with self.subTest(raw=raw):
                form = self._form(raw)
                self.assertFalse(form.is_valid())
                errors = form.errors.as_data()["phone_number"]
                self.assertEqual(errors[0].code, PHONE_NUMBER_INVALID_CODE)

    def test_blank_phone_number_is_required(self):
        form = self._form("   ")
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors.as_data()["phone_number"][0].code, "required")


class UserChangeFormTests(_NoUniqueQueryMixin, SimpleTestCase):
    OLD_PHONE = "+989351234567"

    def _user(self, **overrides):
        values = {
            "phone_number": self.OLD_PHONE,
            "first_name": "Sara",
            "last_name": "Ahmadi",
            "email": "sara@example.com",
            "password": FAKE_PASSWORD_HASH,
            "is_active": True,
            "is_staff": True,
            "is_superuser": False,
        }
        values.update(overrides)
        return User(**values)

    def _data(self, phone, **overrides):
        data = {
            "phone_number": phone,
            "first_name": "Sara",
            "last_name": "Ahmadi",
            "email": "sara@example.com",
            "is_active": "on",
            "is_staff": "on",
            "date_joined": "2026-01-01 10:00:00",
        }
        data.update(overrides)
        return data

    def _form(self, phone, user=None, **overrides):
        return MedisaUserChangeForm(
            data=self._data(phone, **overrides),
            instance=user if user is not None else self._user(),
        )

    def test_phone_number_is_normalized_for_every_accepted_format(self):
        for raw in ADMIN_PHONE_FORMATS:
            with self.subTest(raw=raw):
                form = self._form(raw)
                self.assertTrue(form.is_valid(), msg=form.errors.as_text())
                self.assertEqual(form.cleaned_data["phone_number"], CANONICAL)
                self.assertEqual(form.instance.phone_number, CANONICAL)

    def test_invalid_phone_numbers_are_rejected_and_the_old_value_is_kept(self):
        for raw in ADMIN_INVALID_PHONES:
            with self.subTest(raw=raw):
                form = self._form(raw)
                self.assertFalse(form.is_valid())
                errors = form.errors.as_data()["phone_number"]
                self.assertEqual(errors[0].code, PHONE_NUMBER_INVALID_CODE)
                self.assertEqual(form.instance.phone_number, self.OLD_PHONE)

    def test_resubmitting_the_same_canonical_number_changes_nothing(self):
        form = self._form(self.OLD_PHONE)
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.phone_number, self.OLD_PHONE)

    def test_password_is_read_only_and_never_reset_by_an_edit(self):
        # A tampered "password" value in the POST data must be ignored.
        form = self._form("09121234567", password="tampered-value")
        self.assertTrue(form.fields["password"].disabled)
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.password, FAKE_PASSWORD_HASH)
        self.assertTrue(form.instance.has_usable_password())

    def test_unusable_password_stays_unusable(self):
        user = self._user()
        user.set_unusable_password()
        original = user.password
        form = self._form("09121234567", user=user)
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.password, original)
        self.assertFalse(form.instance.has_usable_password())

    def test_permission_flags_follow_the_submitted_checkboxes(self):
        form = self._form(
            "09121234567",
            user=self._user(is_staff=True, is_superuser=True, is_active=True),
            is_superuser="on",
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertTrue(form.instance.is_staff)
        self.assertTrue(form.instance.is_superuser)
        self.assertTrue(form.instance.is_active)

    def test_unchecking_a_flag_is_the_only_way_it_changes(self):
        data = self._data("09121234567")
        del data["is_staff"]  # browsers omit unchecked checkboxes
        form = MedisaUserChangeForm(data=data, instance=self._user())
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertFalse(form.instance.is_staff)
        self.assertTrue(form.instance.is_active)
        self.assertFalse(form.instance.is_superuser)

    def test_group_and_permission_fields_are_still_offered(self):
        form = self._form("09121234567")
        self.assertIn("groups", form.fields)
        self.assertIn("user_permissions", form.fields)

    def test_other_profile_fields_are_saved(self):
        form = self._form("09121234567", first_name="Mina", email="mina@example.com")
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.first_name, "Mina")
        self.assertEqual(form.instance.email, "mina@example.com")

    # -- password policy: only staff may have a usable password ---------------

    def _customer(self):
        customer = self._user(is_staff=False)
        customer.set_unusable_password()
        return customer

    def test_demoting_staff_makes_the_password_unusable(self):
        data = self._data("09121234567")
        del data["is_staff"]  # browsers omit unchecked checkboxes
        form = MedisaUserChangeForm(data=data, instance=self._user())
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_usable_password())
        self.assertNotEqual(user.password, FAKE_PASSWORD_HASH)

    def test_profile_only_edit_preserves_the_staff_password(self):
        form = self._form("09121234567", first_name="Mina", last_name="Karimi")
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertEqual(user.first_name, "Mina")
        self.assertTrue(user.is_staff)
        self.assertEqual(user.password, FAKE_PASSWORD_HASH)
        self.assertTrue(user.has_usable_password())

    def test_promoting_a_customer_does_not_assign_a_password(self):
        customer = self._customer()
        original = customer.password
        form = self._form("09121234567", user=customer)  # data ticks is_staff
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertTrue(user.is_staff)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.password, original)

    def test_editing_a_customer_keeps_the_unusable_password(self):
        customer = self._customer()
        original = customer.password
        data = self._data("09121234567", first_name="Mina")
        del data["is_staff"]
        form = MedisaUserChangeForm(data=data, instance=customer)
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.password, original)

    def test_password_hash_cannot_be_changed_even_if_the_field_were_enabled(self):
        form = self._form("09121234567", password="pbkdf2_sha256$1$evil$evilhash")
        form.fields["password"].disabled = False  # simulate a regression
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.password, FAKE_PASSWORD_HASH)
        self.assertEqual(form.save(commit=False).password, FAKE_PASSWORD_HASH)

    def test_password_help_text_has_no_dead_link_for_customers(self):
        customer_form = MedisaUserChangeForm(instance=self._customer())
        staff_form = MedisaUserChangeForm(instance=self._user())
        self.assertIn("OTP", str(customer_form.fields["password"].help_text))
        self.assertNotIn("OTP", str(staff_form.fields["password"].help_text))

    # -- invariant: is_staff=False implies is_superuser=False -------------------

    def _superuser(self):
        return self._user(is_staff=True, is_superuser=True)

    def test_demoting_a_superuser_clears_both_flags_and_the_password(self):
        # The superuser box may still be ticked or not; either way both go.
        for posted in [{"is_superuser": "on"}, {}]:
            with self.subTest(posted=posted):
                data = self._data("09121234567", **posted)
                del data["is_staff"]  # staff status unchecked
                form = MedisaUserChangeForm(data=data, instance=self._superuser())
                self.assertTrue(form.is_valid(), msg=form.errors.as_text())
                user = form.save(commit=False)
                self.assertFalse(user.is_staff)
                self.assertFalse(user.is_superuser)
                self.assertFalse(user.has_usable_password())
                self.assertNotEqual(user.password, FAKE_PASSWORD_HASH)

    def test_a_non_staff_submission_cannot_keep_or_gain_superuser_status(self):
        cases = {
            "customer tampers with the superuser box": self._customer(),
            "existing non-staff superuser": self._user(
                is_staff=False, is_superuser=True
            ),
        }
        for label, user in cases.items():
            with self.subTest(case=label):
                data = self._data("09121234567", is_superuser="on")
                del data["is_staff"]
                form = MedisaUserChangeForm(data=data, instance=user)
                self.assertTrue(form.is_valid(), msg=form.errors.as_text())
                self.assertFalse(form.cleaned_data["is_superuser"])
                self.assertFalse(form.instance.is_superuser)
                saved = form.save(commit=False)
                self.assertFalse(saved.is_staff)
                self.assertFalse(saved.is_superuser)

    def test_normal_staff_edit_preserves_password_and_permissions(self):
        for is_superuser in (False, True):
            with self.subTest(is_superuser=is_superuser):
                extra = {"is_superuser": "on"} if is_superuser else {}
                form = self._form(
                    "09121234567",
                    user=self._user(is_staff=True, is_superuser=is_superuser),
                    first_name="Mina",
                    **extra,
                )
                self.assertTrue(form.is_valid(), msg=form.errors.as_text())
                saved = form.save(commit=False)
                self.assertEqual(saved.first_name, "Mina")
                self.assertTrue(saved.is_staff)
                self.assertEqual(saved.is_superuser, is_superuser)
                self.assertTrue(saved.is_active)
                self.assertEqual(saved.password, FAKE_PASSWORD_HASH)
                self.assertTrue(saved.has_usable_password())

    def test_promoting_a_customer_to_staff_superuser_assigns_no_password(self):
        customer = self._customer()
        original = customer.password
        form = self._form("09121234567", user=customer, is_superuser="on")
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        saved = form.save(commit=False)
        self.assertTrue(saved.is_staff)
        self.assertTrue(saved.is_superuser)  # allowed once staff status is on
        self.assertFalse(saved.has_usable_password())
        self.assertEqual(saved.password, original)


class UserAdminTests(_NoUniqueQueryMixin, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.user_admin = admin.site._registry[User]
        self.request = RequestFactory().get("/admin/accounts/user/")
        # An unsaved superuser answers permission checks without any query.
        self.request.user = User(
            phone_number="+989000000000",
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )

    def test_user_model_is_registered_with_the_custom_admin(self):
        self.assertIsInstance(self.user_admin, UserAdmin)
        self.assertIs(self.user_admin.form, MedisaUserChangeForm)
        self.assertIs(self.user_admin.add_form, MedisaUserCreationForm)

    def test_admin_system_checks_report_no_problems(self):
        self.assertEqual(self.user_admin.check(), [])

    def test_changelist_columns(self):
        self.assertEqual(
            self.user_admin.list_display,
            (
                "phone_number",
                "first_name",
                "last_name",
                "is_phone_verified",
                "is_staff",
                "is_active",
            ),
        )

    def test_search_fields(self):
        self.assertEqual(
            self.user_admin.search_fields,
            ("phone_number", "first_name", "last_name", "email"),
        )

    def test_nothing_refers_to_a_username_field(self):
        all_options = [
            self.user_admin.ordering,
            self.user_admin.list_display,
            self.user_admin.search_fields,
            self.user_admin.list_filter,
            flatten_fieldsets(self.user_admin.fieldsets),
            flatten_fieldsets(self.user_admin.add_fieldsets),
        ]
        for option in all_options:
            with self.subTest(option=option):
                self.assertNotIn("username", option)

    def test_phone_verified_column(self):
        verified = User(phone_number=CANONICAL, phone_verified_at=timezone.now())
        unverified = User(phone_number=CANONICAL)
        self.assertIs(self.user_admin.is_phone_verified(verified), True)
        self.assertIs(self.user_admin.is_phone_verified(unverified), False)

    def test_add_fieldsets_only_expose_the_phone_number(self):
        self.assertEqual(
            flatten_fieldsets(self.user_admin.add_fieldsets), ["phone_number"]
        )

    def test_password_change_workflow_is_still_available(self):
        self.assertIs(
            self.user_admin.change_password_form,
            DjangoUserAdmin.change_password_form,
        )
        routes = [str(url.pattern) for url in self.user_admin.get_urls()]
        self.assertTrue(any("password" in route for route in routes), routes)

    def test_change_fieldsets_keep_password_and_permission_management(self):
        fields = flatten_fieldsets(self.user_admin.fieldsets)
        for name in [
            "phone_number",
            "password",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        ]:
            with self.subTest(field=name):
                self.assertIn(name, fields)

    def test_system_maintained_fields_are_read_only(self):
        for name in ["phone_verified_at", "last_login", "date_joined"]:
            with self.subTest(field=name):
                self.assertIn(name, self.user_admin.readonly_fields)

    def test_admin_builds_the_custom_forms(self):
        add_form_class = self.user_admin.get_form(self.request)
        change_form_class = self.user_admin.get_form(self.request, User())
        self.assertTrue(issubclass(add_form_class, MedisaUserCreationForm))
        self.assertTrue(issubclass(change_form_class, MedisaUserChangeForm))

    def test_admin_built_add_form_normalizes_the_phone_number(self):
        form_class = self.user_admin.get_form(self.request)
        form = form_class(data={"phone_number": "۰۹۱۲۱۲۳۴۵۶۷"})
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.phone_number, CANONICAL)

    def test_admin_built_add_form_creates_an_unprivileged_customer(self):
        form_class = self.user_admin.get_form(self.request)
        self.assertEqual(list(form_class.base_fields), ["phone_number"])
        form = form_class(
            data={"phone_number": "09121234567", "is_staff": "on", "is_superuser": "on"}
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        user = form.save(commit=False)
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_admin_built_change_form_normalizes_and_keeps_the_password(self):
        user = User(
            phone_number="+989351234567",
            password=FAKE_PASSWORD_HASH,
            is_active=True,
            is_staff=True,
        )
        form_class = self.user_admin.get_form(self.request, user)
        form = form_class(
            data={
                "phone_number": "0912 123 4567",
                "first_name": "Sara",
                "last_name": "",
                "email": "",
                "is_active": "on",
                "is_staff": "on",
                "password": "tampered-value",
            },
            instance=user,
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        self.assertEqual(form.instance.phone_number, CANONICAL)
        self.assertEqual(form.instance.password, FAKE_PASSWORD_HASH)
        self.assertTrue(form.instance.is_staff)

    def test_search_normalizes_a_complete_phone_number(self):
        for raw in ["09121234567", "۰۹۱۲ ۱۲۳ ۴۵۶۷", "+98 912 123 4567"]:
            with self.subTest(raw=raw):
                with mock.patch.object(
                    DjangoUserAdmin, "get_search_results", return_value=("qs", False)
                ) as parent:
                    result = self.user_admin.get_search_results(
                        self.request, "queryset", raw
                    )
                parent.assert_called_once_with(self.request, "queryset", CANONICAL)
                self.assertEqual(result, ("qs", False))

    def test_search_leaves_other_terms_unchanged(self):
        for term in ["Sara", "sara@example.com", "02112345678", "0912", ""]:
            with self.subTest(term=term):
                with mock.patch.object(
                    DjangoUserAdmin, "get_search_results", return_value=("qs", False)
                ) as parent:
                    self.user_admin.get_search_results(self.request, "queryset", term)
                parent.assert_called_once_with(self.request, "queryset", term)


class UserAdminPasswordPolicyTests(_NoUniqueQueryMixin, SimpleTestCase):
    """Only staff may have a usable password; customers use OTP only."""

    def setUp(self):
        super().setUp()
        self.user_admin = admin.site._registry[User]
        self.request = RequestFactory().get("/admin/accounts/user/1/password/")
        self.request.user = User(
            phone_number="+989000000000",
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )
        self.customer = User(phone_number=CANONICAL, is_staff=False)
        self.staff = User(phone_number="+989351234567", is_staff=True)

    def _lookup_returns(self, user):
        return mock.patch.object(self.user_admin, "get_object", return_value=user)

    def _stock_view(self):
        return mock.patch.object(
            DjangoUserAdmin, "user_change_password", return_value="stock-response"
        )

    def test_password_change_is_denied_for_non_staff_users(self):
        for method, factory in [
            ("GET", RequestFactory().get),
            ("POST", lambda path: RequestFactory().post(path, {"password1": "x"})),
        ]:
            with self.subTest(method=method):
                request = factory("/admin/accounts/user/1/password/")
                request.user = self.request.user
                with self._lookup_returns(self.customer) as lookup:
                    with self._stock_view() as stock_view:
                        with self.assertRaises(PermissionDenied):
                            self.user_admin.user_change_password(request, "1")
                lookup.assert_called_once_with(request, "1")
                stock_view.assert_not_called()

    def test_password_change_is_allowed_for_staff_users(self):
        with self._lookup_returns(self.staff):
            with self._stock_view() as stock_view:
                response = self.user_admin.user_change_password(self.request, "1")
        self.assertEqual(response, "stock-response")
        stock_view.assert_called_once_with(self.request, "1")

    def test_unknown_users_are_left_to_django_to_answer(self):
        with self._lookup_returns(None):
            with self._stock_view() as stock_view:
                response = self.user_admin.user_change_password(self.request, "999")
        self.assertEqual(response, "stock-response")
        stock_view.assert_called_once_with(self.request, "999")

    def test_the_real_password_route_goes_through_the_guard(self):
        routes = [
            url for url in self.user_admin.get_urls() if "password" in str(url.pattern)
        ]
        self.assertEqual(len(routes), 1)
        with self._lookup_returns(self.customer):
            with self._stock_view() as stock_view:
                with self.assertRaises(PermissionDenied):
                    routes[0].callback(self.request, id="1")
        stock_view.assert_not_called()

    def test_demotion_through_the_admin_makes_the_password_unusable(self):
        staff = User(
            phone_number="+989351234567",
            password=FAKE_PASSWORD_HASH,
            is_active=True,
            is_staff=True,
        )
        form_class = self.user_admin.get_form(self.request, staff)
        form = form_class(
            data={
                "phone_number": "09351234567",
                "first_name": "Sara",
                "last_name": "",
                "email": "",
                "is_active": "on",  # is_staff omitted: the box was unchecked
            },
            instance=staff,
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        saved = self.user_admin.save_form(self.request, form, change=True)
        self.assertFalse(saved.is_staff)
        self.assertFalse(saved.has_usable_password())

    def test_profile_edit_through_the_admin_keeps_the_staff_password(self):
        staff = User(
            phone_number="+989351234567",
            password=FAKE_PASSWORD_HASH,
            is_active=True,
            is_staff=True,
        )
        form_class = self.user_admin.get_form(self.request, staff)
        form = form_class(
            data={
                "phone_number": "09351234567",
                "first_name": "Mina",
                "last_name": "",
                "email": "",
                "is_active": "on",
                "is_staff": "on",
            },
            instance=staff,
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        saved = self.user_admin.save_form(self.request, form, change=True)
        self.assertEqual(saved.first_name, "Mina")
        self.assertTrue(saved.is_staff)
        self.assertEqual(saved.password, FAKE_PASSWORD_HASH)

    def test_customers_created_in_the_admin_never_get_a_usable_password(self):
        form_class = self.user_admin.get_form(self.request)
        form = form_class(
            data={"phone_number": "09121234567", "password1": "Sneaky-Pass-2026!z"}
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        saved = self.user_admin.save_form(self.request, form, change=False)
        self.assertEqual(saved.phone_number, CANONICAL)
        self.assertFalse(saved.has_usable_password())
        self.assertFalse(saved.is_staff)
        self.assertFalse(saved.is_superuser)

    def test_superuser_demotion_through_the_admin_clears_privileges_and_password(self):
        superuser = User(
            phone_number="+989351234567",
            password=FAKE_PASSWORD_HASH,
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )
        form_class = self.user_admin.get_form(self.request, superuser)
        form = form_class(
            data={
                "phone_number": "09351234567",
                "first_name": "Sara",
                "last_name": "",
                "email": "",
                "is_active": "on",
                "is_superuser": "on",  # still ticked; is_staff was unchecked
            },
            instance=superuser,
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        saved = self.user_admin.save_form(self.request, form, change=True)
        self.assertFalse(saved.is_staff)
        self.assertFalse(saved.is_superuser)
        self.assertFalse(saved.has_usable_password())

    def test_a_non_staff_superuser_post_is_neutralised_through_the_admin(self):
        customer = User(phone_number="+989351234567", is_active=True)
        customer.set_unusable_password()
        form_class = self.user_admin.get_form(self.request, customer)
        form = form_class(
            data={
                "phone_number": "09351234567",
                "first_name": "",
                "last_name": "",
                "email": "",
                "is_active": "on",
                "is_superuser": "on",  # tampered: no is_staff
            },
            instance=customer,
        )
        self.assertTrue(form.is_valid(), msg=form.errors.as_text())
        saved = self.user_admin.save_form(self.request, form, change=True)
        self.assertFalse(saved.is_staff)
        self.assertFalse(saved.is_superuser)
        self.assertFalse(saved.has_usable_password())

    def test_save_model_never_stores_a_superuser_without_staff_status(self):
        obj = User(phone_number=CANONICAL, is_staff=False, is_superuser=True)
        with mock.patch.object(DjangoUserAdmin, "save_model") as stock_save:
            self.user_admin.save_model(self.request, obj, None, True)
        self.assertFalse(obj.is_superuser)
        stock_save.assert_called_once_with(self.request, obj, None, True)

    def test_save_model_leaves_staff_superusers_alone(self):
        obj = User(phone_number=CANONICAL, is_staff=True, is_superuser=True)
        with mock.patch.object(DjangoUserAdmin, "save_model") as stock_save:
            self.user_admin.save_model(self.request, obj, None, True)
        self.assertTrue(obj.is_staff)
        self.assertTrue(obj.is_superuser)
        stock_save.assert_called_once_with(self.request, obj, None, True)