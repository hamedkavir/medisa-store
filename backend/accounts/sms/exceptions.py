"""Sanitized categories for SMS provider outcomes."""


class SMSConfigurationError(Exception):
    """The provider cannot be used with the current configuration."""


class SMSRejectedError(Exception):
    """The provider explicitly rejected the delivery request."""


class SMSTemporaryError(Exception):
    """The provider explicitly reported a temporary failure."""


class SMSUnknownOutcomeError(Exception):
    """Delivery may have happened, but its outcome could not be confirmed."""
