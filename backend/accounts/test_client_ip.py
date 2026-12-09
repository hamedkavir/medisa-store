"""Client-address resolution for staff sign-in quotas."""

from django.test import RequestFactory, SimpleTestCase, override_settings

from accounts.client_ip import get_client_ip


class ClientIpTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    @override_settings(MEDISA_TRUSTED_PROXY_IPS=[])
    def test_forwarded_header_is_ignored_without_trusted_proxies(self):
        request = self.factory.get(
            "/", REMOTE_ADDR="198.51.100.7", HTTP_X_FORWARDED_FOR="203.0.113.9"
        )

        self.assertEqual(get_client_ip(request), "198.51.100.7")

    @override_settings(MEDISA_TRUSTED_PROXY_IPS=["10.0.0.0/8"])
    def test_forwarded_header_is_ignored_from_an_untrusted_peer(self):
        request = self.factory.get(
            "/", REMOTE_ADDR="198.51.100.7", HTTP_X_FORWARDED_FOR="203.0.113.9"
        )

        self.assertEqual(get_client_ip(request), "198.51.100.7")

    @override_settings(MEDISA_TRUSTED_PROXY_IPS=["10.0.0.1"])
    def test_trusted_proxy_yields_the_nearest_untrusted_hop(self):
        request = self.factory.get(
            "/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="203.0.113.9, 10.0.0.1"
        )

        self.assertEqual(get_client_ip(request), "203.0.113.9")

    @override_settings(MEDISA_TRUSTED_PROXY_IPS=["10.0.0.1"])
    def test_malformed_forwarded_hop_falls_back_to_the_proxy_address(self):
        request = self.factory.get(
            "/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="not-an-address"
        )

        self.assertEqual(get_client_ip(request), "10.0.0.1")

    @override_settings(MEDISA_TRUSTED_PROXY_IPS=["10.0.0.0/8"])
    def test_a_chain_of_trusted_proxies_still_yields_the_client(self):
        request = self.factory.get(
            "/",
            REMOTE_ADDR="10.0.0.1",
            HTTP_X_FORWARDED_FOR="203.0.113.9, 10.0.0.7, 10.0.0.2",
        )

        self.assertEqual(get_client_ip(request), "203.0.113.9")

    @override_settings(MEDISA_TRUSTED_PROXY_IPS=["10.0.0.1"])
    def test_a_client_cannot_prepend_its_own_forwarded_address(self):
        request = self.factory.get(
            "/", REMOTE_ADDR="10.0.0.1", HTTP_X_FORWARDED_FOR="198.51.100.3, 203.0.113.9"
        )

        self.assertEqual(get_client_ip(request), "203.0.113.9")

    def test_missing_peer_address_has_no_client_address(self):
        request = self.factory.get("/", REMOTE_ADDR="")

        self.assertIsNone(get_client_ip(request))
