"""Session-authenticated account API endpoints."""

from django.contrib.auth import logout
from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import PhoneOTP
from accounts.otp_services import (
    record_delivery_failure,
    record_delivery_success,
    reserve_otp_challenge,
)
from accounts.otp_throttling import OTPThrottleHistoryCorrupt, OTPThrottleRejected
from accounts.phone_numbers import normalize_iranian_mobile
from accounts.sms.exceptions import (
    SMSConfigurationError,
    SMSRejectedError,
    SMSTemporaryError,
    SMSUnknownOutcomeError,
)
from accounts.sms.factory import get_sms_provider
from accounts.sms.base import SMSResult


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


class OTPRequestInputSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=40)

    def validate_phone_number(self, value):
        try:
            return normalize_iranian_mobile(value)
        except ValidationError:
            raise serializers.ValidationError("Enter a valid Iranian mobile number.")


@method_decorator(csrf_protect, name="dispatch")
class OTPRequestView(APIView):
    """Reserve and send a sign-in OTP without account enumeration."""

    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = OTPRequestInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            provider = get_sms_provider()
        except SMSConfigurationError:
            return Response(
                {"detail": "The authentication service is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Ignore forwarded headers: only REMOTE_ADDR is accepted until an
        # explicitly trusted proxy configuration is introduced.
        request_ip = request.META.get("REMOTE_ADDR")
        if not request_ip:
            return Response(
                {"detail": "The request could not be processed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            reservation = reserve_otp_challenge(
                phone_number=serializer.validated_data["phone_number"],
                request_ip=request_ip,
            )
        except OTPThrottleRejected as exc:
            response = Response(
                {"detail": "Too many requests. Please try again later."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
            response["Retry-After"] = str(exc.retry_after)
            return response
        except OTPThrottleHistoryCorrupt:
            return self._unavailable_response()
        except (ValidationError, ValueError):
            return Response(
                {"detail": "The request could not be processed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # reserve_otp_challenge commits before returning. Do not hold database
        # locks while making the external SMS request.
        try:
            delivery_result = provider.send_otp(
                phone_number=reservation.challenge.phone_number,
                code=reservation.code,
            )
            if not isinstance(delivery_result, SMSResult):
                raise SMSUnknownOutcomeError()
            if delivery_result.accepted is not True:
                raise SMSRejectedError()
        except SMSUnknownOutcomeError:
            record_delivery_failure(
                challenge_id=reservation.challenge.pk,
                reason=PhoneOTP.FailureReason.DELIVERY_TIMEOUT,
            )
            return self._unavailable_response()
        except (SMSConfigurationError, SMSRejectedError, SMSTemporaryError):
            record_delivery_failure(
                challenge_id=reservation.challenge.pk,
                reason=PhoneOTP.FailureReason.DELIVERY_FAILED,
            )
            return self._unavailable_response()

        record_delivery_success(
            challenge_id=reservation.challenge.pk,
            sent_at=timezone.now(),
        )
        return Response(
            {"detail": "If the phone number is eligible, an authentication code will be sent."},
            status=status.HTTP_200_OK,
        )

    @staticmethod
    def _unavailable_response():
        return Response(
            {"detail": "The authentication service is temporarily unavailable."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
