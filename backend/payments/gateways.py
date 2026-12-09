from dataclasses import dataclass
from importlib import import_module

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


class GatewayUnavailable(Exception):
    pass


class GatewayInitiationInProgress(Exception):
    pass


class GatewayInitiationUnknown(Exception):
    pass


class DefiniteGatewayInitiationFailure(Exception):
    """Adapter proves the request was rejected before provider submission."""


@dataclass(frozen=True)
class VerifiedCallback:
    payment_id: str
    event_id: str
    transaction_id: str
    amount_toman: int
    succeeded: bool
    reference: str = ""


def get_gateway():
    path = getattr(settings, "MEDISA_PAYMENT_GATEWAY", "")
    if not path:
        raise GatewayUnavailable("No online payment gateway is configured.")
    try:
        module_name, class_name = path.rsplit(".", 1)
        gateway_class = getattr(import_module(module_name), class_name)
        return gateway_class()
    except (ImportError, AttributeError, ValueError, TypeError) as error:
        raise GatewayUnavailable("The configured online payment adapter is unavailable.") from error
