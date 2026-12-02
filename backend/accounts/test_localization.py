"""Tests for MEDISA's Persian project and custom validation messages."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from accounts.forms import CUSTOMER_PASSWORD_HELP_TEXT
from accounts.models import phone_number_validator
from accounts.phone_numbers import (
    PHONE_NUMBER_INVALID_MESSAGE,
    normalize_iranian_mobile,
)


class PersianLocalizationTests(SimpleTestCase):
    def test_project_language_is_persian(self):
        self.assertEqual(settings.LANGUAGE_CODE, "fa")

    def test_tehran_timezone_is_preserved(self):
        self.assertEqual(settings.TIME_ZONE, "Asia/Tehran")
        self.assertTrue(settings.USE_TZ)

    def test_invalid_iranian_mobile_message_is_persian_and_does_not_echo_input(self):
        with self.assertRaises(ValidationError) as caught:
            normalize_iranian_mobile("0912-PRIVATE-4567")

        message = " ".join(caught.exception.messages)
        self.assertIn("شماره موبایل", message)
        self.assertNotIn("PRIVATE", message)
        self.assertEqual(message, str(PHONE_NUMBER_INVALID_MESSAGE))

    def test_e164_validator_message_is_persian(self):
        with self.assertRaises(ValidationError) as caught:
            phone_number_validator("09121234567")

        self.assertIn("شماره موبایل", " ".join(caught.exception.messages))

    def test_customer_password_help_text_is_persian(self):
        self.assertIn("مشتریان", str(CUSTOMER_PASSWORD_HELP_TEXT))
