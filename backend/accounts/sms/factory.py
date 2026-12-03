"""Create the configured SMS provider without exposing configuration values."""

from django.conf import settings

from accounts.sms.console import ConsoleSMSProvider
from accounts.sms.exceptions import SMSConfigurationError
from accounts.sms.kavenegar import KavenegarSMSProvider


def get_sms_provider():
    provider_name = getattr(settings, "MEDISA_SMS_PROVIDER", "")
    test_mode = getattr(settings, "MEDISA_TEST_MODE", False)
    if provider_name == "console":
        if not settings.DEBUG and not test_mode:
            raise SMSConfigurationError()
        return ConsoleSMSProvider()
    if provider_name == "kavenegar":
        if test_mode:
            raise SMSConfigurationError()
        try:
            return KavenegarSMSProvider(
                api_key=settings.KAVENEGAR_API_KEY,
                template=settings.KAVENEGAR_OTP_TEMPLATE,
                timeout=settings.KAVENEGAR_TIMEOUT,
            )
        except (AttributeError, TypeError, ValueError):
            raise SMSConfigurationError() from None
    raise SMSConfigurationError()
