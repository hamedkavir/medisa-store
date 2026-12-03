"""Database-independent tests for SMS provider adapters and selection."""

import json
import gc
import logging
import warnings
from contextlib import redirect_stdout
from email.message import Message
from http.client import BadStatusLine, IncompleteRead
from io import BytesIO, StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs
from urllib.request import HTTPSHandler, build_opener as urllib_build_opener
from urllib.response import addinfourl

from accounts.sms.base import SMSResult
from accounts.sms.exceptions import (
    SMSConfigurationError,
    SMSRejectedError,
    SMSTemporaryError,
    SMSUnknownOutcomeError,
)
from accounts.sms.factory import get_sms_provider
from accounts.sms.kavenegar import KavenegarSMSProvider, _RejectRedirectHandler
from accounts.sms.template_validation import is_valid_kavenegar_template


def response(payload):
    return BytesIO(json.dumps(payload).encode("utf-8"))


class KavenegarProviderTests(TestCase):
    def test_verify_lookup_posts_only_required_sms_parameters(self):
        calls = []

        def opener(request, *, timeout):
            calls.append((request, timeout))
            return response(
                {"return": {"status": 200}, "entries": [{"messageid": 12345}]}
            )

        provider = KavenegarSMSProvider(
            api_key="test-api-key",
            template="approved-template",
            timeout=7,
            opener=opener,
        )

        result = provider.send_otp(phone_number="+989121234567", code="001234")

        request, timeout = calls[0]
        self.assertEqual(request.method, "POST")
        self.assertIn("/verify/lookup.json", request.full_url)
        self.assertEqual(timeout, 7)
        self.assertEqual(
            parse_qs(request.data.decode("ascii")),
            {
                "receptor": ["+989121234567"],
                "token": ["001234"],
                "template": ["approved-template"],
                "type": ["sms"],
            },
        )
        self.assertEqual(result, SMSResult(True, "kavenegar", "12345"))

    def test_documented_statuses_map_to_sanitized_error_categories(self):
        categories = {
            403: SMSConfigurationError,
            416: SMSConfigurationError,
            424: SMSConfigurationError,
            411: SMSRejectedError,
            418: SMSRejectedError,
            409: SMSTemporaryError,
            429: SMSTemporaryError,
            451: SMSTemporaryError,
            402: SMSUnknownOutcomeError,
        }
        for provider_status, exception in categories.items():
            with self.subTest(provider_status=provider_status):
                provider = KavenegarSMSProvider(
                    api_key="secret-api-key",
                    template="template",
                    opener=lambda request, timeout: response(
                        {"return": {"status": provider_status}, "entries": []}
                    ),
                )
                with self.assertRaises(exception) as raised:
                    provider.send_otp(phone_number="+989121234567", code="123456")
                self.assertNotIn("secret-api-key", str(raised.exception))
                self.assertNotIn("123456", str(raised.exception))

    def test_http_errors_and_timeout_do_not_leak_provider_details(self):
        secret = "secret-api-key"

        def unauthorized(request, timeout):
            raise HTTPError(request.full_url, 403, secret, {}, BytesIO(b"secret body"))

        provider = KavenegarSMSProvider(
            api_key=secret,
            template="template",
            opener=unauthorized,
        )
        with warnings.catch_warnings(record=True) as captured_warnings:
            warnings.simplefilter("always")
            with self.assertNoLogs(level=logging.DEBUG):
                with self.assertRaises(SMSConfigurationError) as raised:
                    provider.send_otp(phone_number="+989121234567", code="654321")
            gc.collect()
        self.assertEqual(captured_warnings, [])
        self._assert_exception_is_sanitized(
            raised.exception,
            secret,
            "654321",
            "secret body",
        )

        timeout_provider = KavenegarSMSProvider(
            api_key=secret,
            template="template",
            opener=lambda request, timeout: (_ for _ in ()).throw(TimeoutError(secret)),
        )
        with self.assertNoLogs(level=logging.DEBUG):
            with self.assertRaises(SMSUnknownOutcomeError) as timeout_error:
                timeout_provider.send_otp(phone_number="+989121234567", code="654321")
        self._assert_exception_is_sanitized(
            timeout_error.exception,
            secret,
            "654321",
        )

    def test_http_protocol_errors_are_unknown_and_sanitized(self):
        secret_body = b"sensitive provider response 918273"

        class IncompleteResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                raise IncompleteRead(secret_body, 10)

        provider = KavenegarSMSProvider(
            api_key="protocol-test-key",
            template="template",
            opener=lambda request, timeout: IncompleteResponse(),
        )
        with self.assertNoLogs(level=logging.DEBUG):
            with self.assertRaises(SMSUnknownOutcomeError) as raised:
                provider.send_otp(phone_number="+989121234567", code="654321")
        self._assert_exception_is_sanitized(
            raised.exception,
            "protocol-test-key",
            "654321",
            secret_body.decode("ascii"),
        )

    def test_redirect_statuses_are_rejected_without_following_or_leaking(self):
        statuses = (301, 302, 303, 307, 308)
        api_key = "redirect-secret-api-key"
        otp = "712938"
        response_body = "sensitive redirect response body"
        redirect_target = "https://attacker.invalid/collect"

        for redirect_status in statuses:
            with self.subTest(status=redirect_status):
                calls = []
                targets_contacted = []
                redirect_handler = _RejectRedirectHandler()

                def fake_opener(request, *, timeout):
                    calls.append((request, timeout))
                    redirected_request = redirect_handler.redirect_request(
                        request,
                        None,
                        redirect_status,
                        "redirect response",
                        {},
                        redirect_target,
                    )
                    if redirected_request is not None:
                        targets_contacted.append(redirected_request.full_url)
                    raise HTTPError(
                        request.full_url,
                        redirect_status,
                        response_body,
                        {},
                        BytesIO(response_body.encode("utf-8")),
                    )

                provider = KavenegarSMSProvider(
                    api_key=api_key,
                    template="template",
                    opener=fake_opener,
                )
                request_url = (
                    "https://api.kavenegar.com/v1/"
                    f"{api_key}/verify/lookup.json"
                )

                with self.assertNoLogs(level=logging.DEBUG):
                    with self.assertRaises(SMSUnknownOutcomeError) as raised:
                        provider.send_otp(
                            phone_number="+989121234567",
                            code=otp,
                        )

                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0][0].full_url, request_url)
                self.assertEqual(calls[0][0].method, "POST")
                self.assertEqual(targets_contacted, [])
                self.assertIsNone(
                    redirect_handler.redirect_request(
                        calls[0][0], None, redirect_status,
                        "redirect response", {}, redirect_target,
                    )
                )
                self._assert_exception_is_sanitized(
                    raised.exception,
                    api_key,
                    otp,
                    request_url,
                    redirect_target,
                    response_body,
                )

    def test_composed_default_opener_rejects_redirects_without_network(self):
        api_key = "composed-opener-secret-key"
        otp = "539104"
        response_body = b"sensitive fake redirect response"
        redirect_target = "https://attacker.invalid/redirect-target"

        for redirect_status in (301, 302, 303, 307, 308):
            with self.subTest(status=redirect_status):
                contacted_urls = []
                origin_url = (
                    "https://api.kavenegar.com/v1/"
                    f"{api_key}/verify/lookup.json"
                )

                class FakeHTTPSHandler(HTTPSHandler):
                    def https_open(self, request):
                        contacted_urls.append(request.full_url)
                        if request.full_url != origin_url:
                            payload = {
                                "return": {"status": 200},
                                "entries": [{"messageid": 123}],
                            }
                            successful_response = addinfourl(
                                response(payload),
                                Message(),
                                request.full_url,
                                code=200,
                            )
                            successful_response.msg = "OK"
                            return successful_response

                        headers = Message()
                        headers["Location"] = redirect_target
                        redirect_response = addinfourl(
                            BytesIO(response_body),
                            headers,
                            request.full_url,
                            code=redirect_status,
                        )
                        redirect_response.msg = "Redirect"
                        return redirect_response

                fake_https_handler = FakeHTTPSHandler()

                def fake_build_opener(*handlers):
                    self.assertEqual(len(handlers), 1)
                    self.assertIsInstance(handlers[0], _RejectRedirectHandler)
                    return urllib_build_opener(*handlers, fake_https_handler)

                provider = KavenegarSMSProvider(
                    api_key=api_key,
                    template="template",
                )
                with patch(
                    "accounts.sms.kavenegar.build_opener",
                    side_effect=fake_build_opener,
                ), self.assertNoLogs(level=logging.DEBUG):
                    with self.assertRaises(SMSUnknownOutcomeError) as raised:
                        provider.send_otp(
                            phone_number="+989121234567",
                            code=otp,
                        )

                self.assertEqual(contacted_urls, [origin_url])
                self._assert_exception_is_sanitized(
                    raised.exception,
                    api_key,
                    otp,
                    origin_url,
                    redirect_target,
                    response_body.decode("ascii"),
                )

    def test_urlerror_oserror_and_malformed_status_are_sanitized(self):
        secret_api_key = "transport-secret-api-key"
        otp = "826415"
        request_url = (
            "https://api.kavenegar.com/v1/"
            f"{secret_api_key}/verify/lookup.json"
        )
        failures = (
            ("url error", lambda: URLError(f"sensitive reason {secret_api_key}")),
            ("os error", lambda: OSError(f"sensitive transport {secret_api_key}")),
            (
                "malformed status",
                lambda: BadStatusLine(f"sensitive response {secret_api_key}"),
            ),
        )

        for name, make_error in failures:
            with self.subTest(failure=name):
                provider = KavenegarSMSProvider(
                    api_key=secret_api_key,
                    template="template",
                    opener=lambda request, timeout: (_ for _ in ()).throw(
                        make_error()
                    ),
                )
                with self.assertNoLogs(level=logging.DEBUG):
                    with self.assertRaises(SMSUnknownOutcomeError) as raised:
                        provider.send_otp(
                            phone_number="+989121234567",
                            code=otp,
                        )
                self._assert_exception_is_sanitized(
                    raised.exception,
                    secret_api_key,
                    otp,
                    request_url,
                    "sensitive reason",
                    "sensitive transport",
                    "sensitive response",
                )

    def _assert_exception_is_sanitized(self, error, *secrets):
        self.assertIsNone(error.__cause__)
        self.assertIsNone(error.__context__)
        self.assertFalse(error.__suppress_context__)
        for secret in secrets:
            self.assertNotIn(secret, str(error))

    def test_invalid_or_ambiguous_success_response_is_unknown_outcome(self):
        provider = KavenegarSMSProvider(
            api_key="key",
            template="template",
            opener=lambda request, timeout: response(
                {"return": {"status": 200}, "entries": []}
            ),
        )
        with self.assertRaises(SMSUnknownOutcomeError):
            provider.send_otp(phone_number="+989121234567", code="123456")


class SMSProviderFactoryTests(TestCase):
    def test_console_provider_is_available_only_in_debug(self):
        with patch(
            "accounts.sms.factory.settings",
            SimpleNamespace(MEDISA_SMS_PROVIDER="console", DEBUG=True),
        ):
            self.assertEqual(get_sms_provider().__class__.__name__, "ConsoleSMSProvider")

        with patch(
            "accounts.sms.factory.settings",
            SimpleNamespace(MEDISA_SMS_PROVIDER="console", DEBUG=False),
        ), self.assertRaises(SMSConfigurationError):
            get_sms_provider()

    def test_kavenegar_configuration_is_required(self):
        with patch(
            "accounts.sms.factory.settings",
            SimpleNamespace(
                MEDISA_SMS_PROVIDER="kavenegar",
                KAVENEGAR_API_KEY="",
                KAVENEGAR_OTP_TEMPLATE="template",
                KAVENEGAR_TIMEOUT=10,
            ),
        ), self.assertRaises(SMSConfigurationError):
            get_sms_provider()

    def test_test_mode_never_constructs_a_live_kavenegar_provider(self):
        with patch(
            "accounts.sms.factory.settings",
            SimpleNamespace(
                MEDISA_TEST_MODE=True,
                MEDISA_SMS_PROVIDER="kavenegar",
                DEBUG=False,
                KAVENEGAR_API_KEY="unused",
                KAVENEGAR_OTP_TEMPLATE="template",
                KAVENEGAR_TIMEOUT=10,
            ),
        ), self.assertRaises(SMSConfigurationError):
            get_sms_provider()


class SMSResultContractTests(TestCase):
    def test_accepted_requires_a_real_boolean_and_result_stays_immutable(self):
        accepted = SMSResult(True, "test")
        rejected = SMSResult(False, "test")
        self.assertIs(accepted.accepted, True)
        self.assertIs(rejected.accepted, False)

        for invalid in ("true", "", 1, 0, None):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(
                TypeError, "accepted must be a bool"
            ):
                SMSResult(invalid, "test")

        with self.assertRaises(AttributeError):
            accepted.accepted = False


class KavenegarTemplateValidationTests(TestCase):
    def test_documented_ascii_template_names_are_accepted(self):
        for template in ("myverification", "Otp-Template.2", "TEMPLATE2026"):
            with self.subTest(template=template):
                self.assertTrue(is_valid_kavenegar_template(template))
                provider = KavenegarSMSProvider(
                    api_key="test-key",
                    template=template,
                    opener=lambda request, timeout: response({}),
                )
                self.assertEqual(provider._template, template)

    def test_empty_non_ascii_whitespace_and_underscore_templates_are_rejected(self):
        for template in ("", " ", "two words", "has_under_score", "کد", "line\nbreak"):
            with self.subTest(template=template):
                self.assertFalse(is_valid_kavenegar_template(template))
                with self.assertRaises(SMSConfigurationError):
                    KavenegarSMSProvider(
                        api_key="test-key",
                        template=template,
                        opener=lambda request, timeout: response({}),
                    )


class ConsoleProviderTests(TestCase):
    def test_console_delivery_displays_code_without_application_logging(self):
        from accounts.sms.console import ConsoleSMSProvider

        output = StringIO()
        with redirect_stdout(output), self.assertNoLogs(level=logging.DEBUG):
            result = ConsoleSMSProvider().send_otp(
                phone_number="+989121234567",
                code="001234",
            )

        self.assertTrue(result.accepted)
        self.assertIn("001234", output.getvalue())
        self.assertNotIn("+989121234567", output.getvalue())
