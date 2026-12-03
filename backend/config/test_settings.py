"""Explicitly isolate Django tests from the configured primary database."""

from copy import deepcopy
import os

from django.core.exceptions import ImproperlyConfigured

# Tests always use the local console adapter; an inherited deployment
# selection must never make tests require provider credentials or call SMS.
os.environ["DJANGO_SETTINGS_MODULE"] = "config.test_settings"
os.environ["MEDISA_SMS_PROVIDER"] = "console"

from config.settings import *  # noqa: F403

MEDISA_TEST_MODE = True


TEST_DATABASE_NAME = "test_medisa_db"
configured_primary_name = DATABASES["default"]["NAME"]  # noqa: F405
if configured_primary_name == TEST_DATABASE_NAME:
    raise ImproperlyConfigured(
        "The configured primary database name conflicts with the test database."
    )

DATABASES = deepcopy(DATABASES)  # noqa: F405
DATABASES["default"]["NAME"] = TEST_DATABASE_NAME
DATABASES["default"]["TEST"] = {"NAME": TEST_DATABASE_NAME}
