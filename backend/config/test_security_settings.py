"""Isolated tests for security settings derived from DEBUG."""

import base64
import os
from pathlib import Path
import subprocess
import sys
from unittest import TestCase


BACKEND_DIR = Path(__file__).resolve().parent.parent


class AuthenticationCookieSettingsTests(TestCase):
    def _load_settings(self, debug):
        otp_key = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii").rstrip("=")
        ip_key = base64.urlsafe_b64encode(bytes(range(32, 64))).decode("ascii").rstrip("=")
        environment = os.environ.copy()
        environment.update(
            {
                # Prevent settings import from opening backend/.env.
                "PYTHON_DOTENV_DISABLED": "1",
                "DJANGO_SETTINGS_MODULE": "config.settings",
                "DJANGO_DEBUG": "true" if debug else "false",
                "DJANGO_SECRET_KEY": "settings-test-only-key-" + ("x" * 50),
                "DJANGO_ALLOWED_HOSTS": "localhost",
                "DJANGO_EMAIL_BACKEND": "django.core.mail.backends.console.EmailBackend",
                "MEDISA_SMS_PROVIDER": "console" if debug else "kavenegar",
                "KAVENEGAR_API_KEY": "settings-test-only-provider-key",
                "KAVENEGAR_OTP_TEMPLATE": "settings-test-template",
                "KAVENEGAR_TIMEOUT": "10",
                "MEDISA_OTP_HMAC_KEY": otp_key,
                "MEDISA_OTP_HMAC_KEY_ID": "test-v1",
                "MEDISA_OTP_HMAC_PREVIOUS_KEYS": "{}",
                "MEDISA_IP_HMAC_KEY": ip_key,
                "DB_NAME": "settings-test-only-db",
                "DB_USER": "settings-test-only-user",
                "DB_PASSWORD": "settings-test-only-password",
                "DB_HOST": "127.0.0.1",
                "DB_PORT": "5432",
            }
        )
        script = (
            "import config.settings as s; "
            "print(s.SESSION_COOKIE_SECURE, s.CSRF_COOKIE_SECURE)"
        )
        completed = subprocess.run(
            [sys.executable, "-c", script],
            cwd=BACKEND_DIR,
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )
        return completed.stdout.strip()

    def test_both_authentication_cookies_are_insecure_in_debug(self):
        self.assertEqual(self._load_settings(debug=True), "False False")

    def test_both_authentication_cookies_are_secure_outside_debug(self):
        self.assertEqual(self._load_settings(debug=False), "True True")
