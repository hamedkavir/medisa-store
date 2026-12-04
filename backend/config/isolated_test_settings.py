"""Local-only test settings that never load backend/.env.

Database access is restricted to the existing ``test_medisa_db`` database on
the local PostgreSQL server. The test database must already exist; this module
does not create or inspect it.
"""

import base64
import importlib
import os
import secrets
import sys

from django.core.exceptions import ImproperlyConfigured


if "config.settings" in sys.modules or "config.test_settings" in sys.modules:
    raise ImproperlyConfigured(
        "Load config.isolated_test_settings before importing other project settings."
    )


def _encoded_test_key():
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii").rstrip("=")


# These values exist only while the normal test settings module is imported.
# No database connection is made during settings import, and the database
# configuration is replaced below before Django can initialize connections.
_bootstrap_environment = {
    "PYTHON_DOTENV_DISABLED": "1",
    "DJANGO_SETTINGS_MODULE": "config.test_settings",
    "DJANGO_DEBUG": "true",
    "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
    "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
    "MEDISA_SMS_PROVIDER": "console",
    "DB_NAME": "medisa_settings_bootstrap_only",
    "DB_USER": "unused_settings_bootstrap",
    "DB_PASSWORD": "unused_settings_bootstrap",
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "5432",
    "MEDISA_OTP_HMAC_KEY": _encoded_test_key(),
    "MEDISA_OTP_HMAC_KEY_ID": "isolated-test-key",
    "MEDISA_OTP_HMAC_PREVIOUS_KEYS": "{}",
    "MEDISA_IP_HMAC_KEY": _encoded_test_key(),
}
_environment_before_import = {
    name: os.environ.get(name) for name in _bootstrap_environment
}
os.environ.update(_bootstrap_environment)
try:
    _base_test_settings = importlib.import_module("config.test_settings")
finally:
    for _name, _previous_value in _environment_before_import.items():
        if _previous_value is None:
            os.environ.pop(_name, None)
        else:
            os.environ[_name] = _previous_value

for _name in dir(_base_test_settings):
    if _name.isupper():
        globals()[_name] = getattr(_base_test_settings, _name)


TEST_DATABASE_NAME = "test_medisa_db"
if TEST_DATABASE_NAME == "medisa_db":
    raise ImproperlyConfigured("The isolated test database name is unsafe.")

TEST_DATABASE_USER = os.environ.get("MEDISA_TEST_DB_USER", "").strip()
TEST_DATABASE_PASSWORD = os.environ.get("MEDISA_TEST_DB_PASSWORD")
if not TEST_DATABASE_USER or TEST_DATABASE_PASSWORD is None:
    raise ImproperlyConfigured(
        "Set MEDISA_TEST_DB_USER and MEDISA_TEST_DB_PASSWORD in the process "
        "environment to use the isolated test database."
    )

TEST_DATABASE_PORT = os.environ.get("MEDISA_TEST_DB_PORT", "5432").strip()
if not TEST_DATABASE_PORT.isdigit() or not 1 <= int(TEST_DATABASE_PORT) <= 65535:
    raise ImproperlyConfigured("MEDISA_TEST_DB_PORT must be a valid TCP port.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": TEST_DATABASE_NAME,
        "USER": TEST_DATABASE_USER,
        "PASSWORD": TEST_DATABASE_PASSWORD,
        "HOST": "127.0.0.1",
        "PORT": TEST_DATABASE_PORT,
        "CONN_MAX_AGE": 0,
        "TEST": {"NAME": TEST_DATABASE_NAME},
    }
}
