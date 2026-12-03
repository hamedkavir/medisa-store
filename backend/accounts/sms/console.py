"""Development-only console delivery; OTP output is not application logging."""

import sys

from accounts.sms.base import SMSResult


class ConsoleSMSProvider:
    def send_otp(self, *, phone_number, code):
        # This is the deliberate local delivery sink for testing OTP flows.
        # Write only to stdout; do not send the phone number or code to logging.
        sys.stdout.write(f"MEDISA development OTP: {code}\n")
        sys.stdout.flush()
        return SMSResult(accepted=True, provider="console")
