"""Isolated tests for MEDISA_TRUSTED_PROXY_IPS parsing and validation.

The setting is loaded in a subprocess so a configuration error cannot leak into
the test process, following config/test_security_settings.py.
"""

import base64
import os
from pathlib import Path
import subprocess
import sys
from unittest import TestCase


BACKEND_DIR = Path(__file__).resolve().parent.parent


def _environment(trusted_proxies):
    otp_key = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii").rstrip("=")
    ip_key = base64.urlsafe_b64encode(bytes(range(32, 64))).decode("ascii").rstrip("=")
    environment = os.environ.copy()
    environment.update(
        {
            # Prevent settings import from opening backend/.env.
            "PYTHON_DOTENV_DISABLED": "1",
            "DJANGO_SETTINGS_MODULE": "config.settings",
            "DJANGO_DEBUG": "true",
            "DJANGO_SECRET_KEY": "settings-test-only-key-" + ("x" * 50),
            "DJANGO_ALLOWED_HOSTS": "localhost",
            "DJANGO_EMAIL_BACKEND": "django.core.mail.backends.console.EmailBackend",
            "MEDISA_SMS_PROVIDER": "console",
            "MEDISA_OTP_HMAC_KEY": otp_key,
            "MEDISA_OTP_HMAC_KEY_ID": "test-v1",
            "MEDISA_OTP_HMAC_PREVIOUS_KEYS": "{}",
            "MEDISA_IP_HMAC_KEY": ip_key,
            "MEDISA_TRUSTED_PROXY_IPS": trusted_proxies,
            "DB_NAME": "settings-test-only-db",
            "DB_USER": "settings-test-only-user",
            "DB_PASSWORD": "settings-test-only-password",
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "5432",
        }
    )
    return environment


def _import_settings(trusted_proxies, script):
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=BACKEND_DIR,
        env=_environment(trusted_proxies),
        capture_output=True,
        text=True,
    )


class TrustedProxySettingsTests(TestCase):
    def test_entries_are_parsed_into_the_configured_order(self):
        completed = _import_settings(
            "10.0.0.5, 172.16.0.0/12",
            "import config.settings as s; print(s.MEDISA_TRUSTED_PROXY_IPS)",
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout.strip(), "['10.0.0.5', '172.16.0.0/12']")

    def test_unset_value_trusts_no_peer(self):
        completed = _import_settings(
            "", "import config.settings as s; print(s.MEDISA_TRUSTED_PROXY_IPS)"
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout.strip(), "[]")

    def test_invalid_entry_stops_the_settings_import(self):
        completed = _import_settings("10.0.0.5,not-an-address", "import config.settings")

        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("MEDISA_TRUSTED_PROXY_IPS", completed.stderr)

    def test_range_covering_every_address_is_rejected(self):
        completed = _import_settings("0.0.0.0/0", "import config.settings")

        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("MEDISA_TRUSTED_PROXY_IPS", completed.stderr)
