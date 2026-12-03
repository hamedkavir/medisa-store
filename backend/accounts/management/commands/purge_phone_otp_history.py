"""Purge expired OTP request and throttle history."""

from django.core.management.base import BaseCommand

from accounts.otp_services import purge_otp_history


class Command(BaseCommand):
    help = "Delete OTP request history older than seven days."

    def handle(self, *args, **options):
        counts = purge_otp_history()
        self.stdout.write(
            self.style.SUCCESS(
                "Purged {phone_otp_rows} OTP history rows and "
                "{throttle_rows} idle throttle rows.".format(**counts)
            )
        )
