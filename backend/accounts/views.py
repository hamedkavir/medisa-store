"""Session-authenticated account API endpoints."""

from django.contrib.auth import logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfTokenView(APIView):
    """Issue the Same-Origin SPA its CSRF cookie and matching request token."""

    permission_classes = (AllowAny,)

    def get(self, request):
        token = get_token(request._request)
        return Response({"csrfToken": token})


class CurrentUserView(APIView):
    """Return a small profile for the currently authenticated user."""

    permission_classes = (IsAuthenticated,)

    def get(self, request):
        user = request.user
        return Response(
            {
                "id": user.pk,
                "phone_number": user.phone_number,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "phone_verified": user.phone_verified_at is not None,
            }
        )


class LogoutView(APIView):
    """End the authenticated Django session."""

    permission_classes = (IsAuthenticated,)

    def post(self, request):
        logout(request._request)
        return Response({"detail": "Logged out."})
