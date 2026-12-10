"""Client address for staff sign-in quotas.

Forwarded headers are read only when the immediate peer is one of
``settings.MEDISA_TRUSTED_PROXY_IPS``. Any other client gets its
``REMOTE_ADDR``, so a client cannot choose the address it is throttled under.
"""

import ipaddress

from django.conf import settings


def _networks(entries):
    return [ipaddress.ip_network(entry, strict=False) for entry in entries]


def _is_trusted(address, networks):
    return any(address in network for network in networks)


def get_client_ip(request):
    """Return the client address as text, or None when no valid peer address exists.

    X-Forwarded-For is walked from its nearest hop, skipping trusted proxies;
    the first untrusted hop is the client. A malformed hop falls back to the
    trusted peer, which is the conservative choice.
    """
    try:
        peer = ipaddress.ip_address(request.META.get("REMOTE_ADDR", ""))
    except ValueError:
        return None

    trusted = _networks(settings.MEDISA_TRUSTED_PROXY_IPS)
    if not _is_trusted(peer, trusted):
        return str(peer)

    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
    for hop in reversed(hops):
        try:
            candidate = ipaddress.ip_address(hop)
        except ValueError:
            return str(peer)
        if not _is_trusted(candidate, trusted):
            return str(candidate)
    return str(peer)
