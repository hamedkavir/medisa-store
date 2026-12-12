"""Safe launcher for the isolated MEDISA browser-E2E environment."""

import base64
import getpass
import os
import secrets
import sys


def main():
    allowed_commands = {"check", "migrate", "showmigrations", "runserver", "plan", "seed_demo_products"}

    usage = (
        "Usage: python manage_e2e.py "
        "{check|migrate|showmigrations|runserver|plan|seed_demo_products "
        "[--apply]}"
    )

    if len(sys.argv) not in (2, 3) or sys.argv[1] not in allowed_commands:
        raise SystemExit(usage)

    command = sys.argv[1]
    apply_seed = (
        command == "seed_demo_products"
        and len(sys.argv) == 3
        and sys.argv[2] == "--apply"
    )

    if len(sys.argv) == 3 and not apply_seed:
        raise SystemExit(usage)

    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.e2e_test_settings"

    os.environ["DJANGO_DEBUG"] = "False"
    os.environ["DJANGO_ALLOWED_HOSTS"] = "localhost,127.0.0.1"
    os.environ["MEDISA_SMS_PROVIDER"] = "console"
    os.environ["DJANGO_EMAIL_BACKEND"] = (
        "django.core.mail.backends.console.EmailBackend"
    )

    os.environ["DB_NAME"] = "medisa_e2e"
    os.environ["DB_USER"] = "medisa_e2e_user"
    os.environ["DB_HOST"] = "127.0.0.1"
    os.environ["DB_PORT"] = "5432"

    password = getpass.getpass("E2E database password: ")
    if not password:
        raise SystemExit("Database password cannot be empty.")
    os.environ["DB_PASSWORD"] = password

    os.environ["DJANGO_SECRET_KEY"] = secrets.token_urlsafe(48)

    otp_key = base64.urlsafe_b64encode(
        secrets.token_bytes(32)
    ).decode("ascii").rstrip("=")

    ip_key = base64.urlsafe_b64encode(
        secrets.token_bytes(32)
    ).decode("ascii").rstrip("=")

    os.environ["MEDISA_OTP_HMAC_KEY"] = otp_key
    os.environ["MEDISA_OTP_HMAC_KEY_ID"] = "e2e-" + secrets.token_hex(8)
    os.environ["MEDISA_OTP_HMAC_PREVIOUS_KEYS"] = "{}"
    os.environ["MEDISA_IP_HMAC_KEY"] = ip_key
    os.environ["MEDISA_TRUSTED_PROXY_IPS"] = ""

    from django.core.management import execute_from_command_line

    if command == "plan":
        execute_from_command_line([sys.argv[0], "migrate", "--plan"])
    elif command == "runserver":
        execute_from_command_line(
            [sys.argv[0], "runserver", "127.0.0.1:8000", "--noreload"]
        )
    else:
        management_args = [sys.argv[0], command]
        if apply_seed:
            management_args.append("--apply")
        execute_from_command_line(management_args)


if __name__ == "__main__":
    main()
