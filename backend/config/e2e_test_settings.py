"""Isolated local browser-E2E settings. Never use in production."""

import os
from django.core.exceptions import ImproperlyConfigured

if os.getenv("DJANGO_SETTINGS_MODULE") != "config.e2e_test_settings":
    raise ImproperlyConfigured("Use backend/manage_e2e.py to load E2E settings.")

if os.getenv("PYTHON_DOTENV_DISABLED") != "1":
    raise ImproperlyConfigured("Dotenv loading must be disabled for E2E.")

from config.settings import *

_expected = {
    "NAME": "medisa_e2e",
    "USER": "medisa_e2e_user",
    "HOST": "127.0.0.1",
    "PORT": "5432",
}

_db = DATABASES["default"]
for _key, _value in _expected.items():
    if str(_db.get(_key, "")) != _value:
        raise ImproperlyConfigured(
            f"E2E database configuration mismatch: {_key}."
        )

if DEBUG:
    raise ImproperlyConfigured("E2E requires DEBUG=False.")

if MEDISA_SMS_PROVIDER != "console":
    raise ImproperlyConfigured("E2E requires the console SMS provider.")

if EMAIL_BACKEND != "django.core.mail.backends.console.EmailBackend":
    raise ImproperlyConfigured("E2E requires the console email backend.")

if set(ALLOWED_HOSTS) != {"localhost", "127.0.0.1"}:
    raise ImproperlyConfigured("E2E hosts must be restricted to loopback.")

# HTTP is permitted only for this isolated loopback browser test environment.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False

# Do not trust forwarded client IP headers in this local environment.
MEDISA_TRUSTED_PROXY_IPS = []
