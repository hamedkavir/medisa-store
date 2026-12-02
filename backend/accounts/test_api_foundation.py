"""Database-independent tests for the versioned DRF foundation."""

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.settings import api_settings

from accounts.models import User
from config.pagination import MedisaPageNumberPagination


class _ProtectedProbeView(APIView):
    """Test-only protected endpoint; it is never added to project URLs."""

    def get(self, request):
        return Response({"user_id": request.user.pk})


class ApiFoundationEndpointTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health_endpoint_is_public_and_returns_minimal_json(self):
        response = self.client.get(reverse("api-v1:health"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertEqual(response.accepted_renderer.__class__, JSONRenderer)

    def test_health_endpoint_does_not_allow_post(self):
        response = self.client.post(reverse("api-v1:health"), {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_non_json_accept_header_is_not_supported(self):
        response = self.client.get(
            reverse("api-v1:health"), HTTP_ACCEPT="text/html"
        )

        self.assertEqual(response.status_code, status.HTTP_406_NOT_ACCEPTABLE)

    def test_default_permission_is_authenticated(self):
        self.assertEqual(
            [item.__name__ for item in api_settings.DEFAULT_PERMISSION_CLASSES],
            [IsAuthenticated.__name__],
        )

    def test_anonymous_request_to_protected_view_is_forbidden(self):
        request = APIRequestFactory().get("/api/test-protected/")
        response = _ProtectedProbeView.as_view()(request)

        # SessionAuthentication does not provide WWW-Authenticate, so DRF
        # correctly returns 403 for an unauthenticated request.
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_authenticated_request_to_protected_view_is_allowed(self):
        user = User(pk=123, phone_number="+989121234567", is_active=True)
        request = APIRequestFactory().get("/api/test-protected/")
        force_authenticate(request, user=user)

        response = _ProtectedProbeView.as_view()(request)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"user_id": 123})


class ApiFoundationConfigurationTests(SimpleTestCase):
    def test_session_authentication_is_the_only_default_authentication(self):
        self.assertEqual(
            [item.__name__ for item in api_settings.DEFAULT_AUTHENTICATION_CLASSES],
            ["SessionAuthentication"],
        )

    def test_only_json_renderer_is_configured(self):
        self.assertEqual(
            [item.__name__ for item in api_settings.DEFAULT_RENDERER_CLASSES],
            ["JSONRenderer"],
        )

    def test_anonymous_and_authenticated_throttles_have_separate_rates(self):
        self.assertEqual(
            [item.__name__ for item in api_settings.DEFAULT_THROTTLE_CLASSES],
            ["AnonRateThrottle", "UserRateThrottle"],
        )
        self.assertEqual(
            api_settings.DEFAULT_THROTTLE_RATES,
            {"anon": "60/minute", "user": "120/minute"},
        )

    def test_pagination_defaults_to_twenty_and_caps_page_size_at_one_hundred(self):
        paginator = MedisaPageNumberPagination()
        factory = APIRequestFactory()

        default_request = Request(factory.get("/api/test/?page=1"))
        default_page = paginator.paginate_queryset(list(range(150)), default_request)
        self.assertEqual(len(default_page), 20)

        large_request = Request(factory.get("/api/test/?page=1&page_size=1000"))
        large_page = paginator.paginate_queryset(list(range(150)), large_request)
        self.assertEqual(len(large_page), 100)
