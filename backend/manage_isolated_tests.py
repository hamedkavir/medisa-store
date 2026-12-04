#!/usr/bin/env python
"""Run Django tests with isolated local test settings."""

import os
import sys


def main():
    """Execute Django management commands with the isolated test settings."""
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.isolated_test_settings"

    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
