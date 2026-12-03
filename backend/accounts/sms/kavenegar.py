"""Kavenegar VerifyLookup adapter implemented with Python's standard library."""

import json
import socket
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from accounts.sms.base import SMSResult
from accounts.sms.exceptions import (
    SMSConfigurationError,
    SMSRejectedError,
    SMSTemporaryError,
    SMSUnknownOutcomeError,
)
from accounts.sms.template_validation import is_valid_kavenegar_template


_CONFIGURATION_STATUSES = {400, 401, 403, 404, 405, 416, 422, 424, 426, 428, 431, 432}
_REJECTED_STATUSES = {411, 418}
_TEMPORARY_STATUSES = {409, 429, 451}


class _RejectRedirectHandler(HTTPRedirectHandler):
    """Reject redirects so OTP request bodies are never resent elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_without_redirects(request, *, timeout):
    opener = build_opener(_RejectRedirectHandler())
    return opener.open(request, timeout=timeout)


def _raise_for_status(provider_status):
    if provider_status in _CONFIGURATION_STATUSES:
        raise SMSConfigurationError()
    if provider_status in _REJECTED_STATUSES:
        raise SMSRejectedError()
    if provider_status in _TEMPORARY_STATUSES:
        raise SMSTemporaryError()
    raise SMSUnknownOutcomeError()


class KavenegarSMSProvider:
    def __init__(self, *, api_key, template, timeout=10, opener=None):
        if not isinstance(api_key, str) or not api_key.strip():
            raise SMSConfigurationError()
        if not is_valid_kavenegar_template(template):
            raise SMSConfigurationError()
        if type(timeout) is not int or not 1 <= timeout <= 60:
            raise SMSConfigurationError()
        self._api_key = api_key.strip()
        self._template = template
        self._timeout = timeout
        self._opener = _open_without_redirects if opener is None else opener

    def send_otp(self, *, phone_number, code):
        if not isinstance(phone_number, str) or not isinstance(code, str):
            raise SMSConfigurationError()

        endpoint = (
            "https://api.kavenegar.com/v1/"
            f"{quote(self._api_key, safe='')}/verify/lookup.json"
        )
        body = urlencode(
            {
                "receptor": phone_number,
                "token": code,
                "template": self._template,
                "type": "sms",
            }
        ).encode("ascii")
        request = Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )

        http_error_status = None
        unknown_transport_outcome = False
        try:
            with self._opener(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            # Keep only the numeric code. Raise the sanitized error after
            # leaving this handler so HTTPError.__context__ cannot retain its
            # API-key-bearing URL or response stream.
            if type(exc.code) is int:
                http_error_status = exc.code
            else:
                unknown_transport_outcome = True
            try:
                exc.close()
            except OSError:
                # The response is already classified; closing it is best effort
                # and must not surface provider details as another exception.
                pass
        except (
            TimeoutError,
            socket.timeout,
            URLError,
            OSError,
            HTTPException,
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
        ):
            # A network/protocol/read/parse failure may happen after acceptance.
            # Defer raising until after the exception handler to drop its chain.
            unknown_transport_outcome = True

        if http_error_status is not None:
            _raise_for_status(http_error_status)
        if unknown_transport_outcome:
            raise SMSUnknownOutcomeError()

        if not isinstance(payload, dict):
            raise SMSUnknownOutcomeError()
        result = payload.get("return")
        if not isinstance(result, dict):
            raise SMSUnknownOutcomeError()
        provider_status = result.get("status")
        if type(provider_status) is not int:
            raise SMSUnknownOutcomeError()
        if provider_status != 200:
            _raise_for_status(provider_status)

        entries = payload.get("entries")
        if not isinstance(entries, list) or not entries or not isinstance(entries[0], dict):
            raise SMSUnknownOutcomeError()
        message_id = entries[0].get("messageid")
        if message_id is not None and not isinstance(message_id, (str, int)):
            raise SMSUnknownOutcomeError()
        return SMSResult(
            accepted=True,
            provider="kavenegar",
            message_id=None if message_id is None else str(message_id),
        )
