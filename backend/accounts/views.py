"""Session-authenticated account API endpoints."""

import re

from django.conf import settings
from django.contrib.auth import login, logout
from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import serializers, status
from rest_framework.exceptions import ParseError, UnsupportedMediaType
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.client_ip import get_client_ip
from accounts.models import PhoneOTP
from accounts.otp_security import create_ip_fingerprint
from accounts.otp_services import (
    record_delivery_failure,
    record_delivery_success,
    record_verification_ip_attempt,
    reserve_otp_challenge,
    verify_otp_challenge,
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
from accounts.staff_throttling import (
    StaffLoginRejected,
    StaffThrottleHistoryCorrupt,
    attempt_staff_login,
)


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
        is_staff = bool(user.is_staff and user.is_active)
        return Response(
            {
                "id": user.pk,
                "phone_number": user.phone_number,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "phone_verified": user.phone_verified_at is not None,
                "is_staff": is_staff,
                "is_superuser": bool(user.is_superuser and is_staff),
                "permissions": sorted(user.get_all_permissions()) if is_staff else [],
            }
        )


class StaffLoginInputSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=40)
    password = serializers.CharField(max_length=256, allow_blank=False, trim_whitespace=False)

    def validate_phone_number(self, value):
        try:
            return normalize_iranian_mobile(value)
        except ValidationError:
            raise serializers.ValidationError("Enter a valid Iranian mobile number.")


@method_decorator(csrf_protect, name="dispatch")
class StaffLoginView(APIView):
    """Password sign-in for active staff; establishes a Django session."""

    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = StaffLoginInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        client_ip = get_client_ip(request)
        if client_ip is None:
            return self._unprocessable_response()

        try:
            ip_fingerprint = create_ip_fingerprint(
                ip_address=client_ip,
                key=settings.MEDISA_IP_HMAC_KEY,
            )
            user = attempt_staff_login(
                request=request._request,
                phone_number=serializer.validated_data["phone_number"],
                password=serializer.validated_data["password"],
                ip_fingerprint=ip_fingerprint,
            )
        except StaffLoginRejected as exc:
            response = Response(
                {"detail": "Too many requests. Please try again later."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
            response["Retry-After"] = str(exc.retry_after)
            return response
        except StaffThrottleHistoryCorrupt:
            return self._unavailable_response()
        except ValidationError:
            # The serializer already normalizes the phone; this keeps a
            # malformed value out of the quota tables if that ever changes.
            return self._unprocessable_response()
        except ValueError:
            # A missing or unusable IP fingerprint key is a configuration
            # failure, not a credential failure; never deny it as one.
            return self._unavailable_response()

        if user is None:
            return self._invalid_response()

        login(request._request, user)
        return Response(
            {
                "id": user.pk,
                "phone_number": user.phone_number,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "phone_verified": user.phone_verified_at is not None,
                "is_staff": True,
                "is_superuser": bool(user.is_superuser and user.is_staff),
                "permissions": sorted(user.get_all_permissions()),
                "csrfToken": get_token(request._request),
            },
            status=status.HTTP_200_OK,
        )

    @staticmethod
    def _invalid_response():
        return Response(
            {"detail": "The phone number or password is invalid."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    @staticmethod
    def _unprocessable_response():
        return Response(
            {"detail": "The request could not be processed."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    @staticmethod
    def _unavailable_response():
        return Response(
            {"detail": "The authentication service is temporarily unavailable."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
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


class OTPVerifyInputSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=40)
    code = serializers.CharField(allow_blank=False)

    def validate_code(self, value):
        raw_value = self.initial_data.get("code") if hasattr(self.initial_data, "get") else None
        if not isinstance(raw_value, str) or re.fullmatch(r"[0-9]{6}", raw_value) is None:
            raise serializers.ValidationError("Enter a six-digit verification code.")
        return raw_value

    def validate_phone_number(self, value):
        raw_value = self.initial_data.get("phone_number") if hasattr(self.initial_data, "get") else None
        if not isinstance(raw_value, str):
            raise serializers.ValidationError("Enter a valid Iranian mobile number.")
        try:
            return normalize_iranian_mobile(raw_value)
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


@method_decorator(csrf_protect, name="dispatch")
class OTPVerifyView(APIView):
    """Verify a customer OTP and establish a Django session."""

    permission_classes = (AllowAny,)

    def post(self, request):
        request_ip = request.META.get("REMOTE_ADDR")
        if not request_ip:
            return self._invalid_response()

        malformed_body = False
        try:
            payload = request.data
        except (ParseError, UnsupportedMediaType):
            payload = {}
            malformed_body = True

        phone_input = payload.get("phone_number") if hasattr(payload, "get") else None
        try:
            # This commits independently of payload validity so malformed
            # phone/code attempts still consume only the Verify IP quota.
            record_verification_ip_attempt(
                phone_number=phone_input,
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
        except ValueError:
            return self._invalid_response()
        except Exception:
            return self._unavailable_response()

        if malformed_body:
            return self._invalid_response()

        serializer = OTPVerifyInputSerializer(data=payload)
        if not serializer.is_valid():
            return self._invalid_response()

        try:
            result = verify_otp_challenge(**serializer.validated_data)
        except Exception:
            # Infrastructure and key/configuration failures stay generic.
            return self._unavailable_response()

        if not result.accepted:
            return self._invalid_response()

        try:
            # The OTP/account transaction has committed before creating a
            # session. Django login rotates the session key and CSRF secret.
            login(request._request, result.user)
            csrf_token = get_token(request._request)
        except Exception:
            # The code remains consumed; requesting another OTP is required.
            return self._unavailable_response()

        user = result.user
        return Response(
            {
                "id": user.pk,
                "phone_number": user.phone_number,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "phone_verified": user.phone_verified_at is not None,
                "csrfToken": csrf_token,
            },
            status=status.HTTP_200_OK,
        )

    @staticmethod
    def _invalid_response():
        return Response(
            {"detail": "The phone number or verification code is invalid."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    @staticmethod
    def _unavailable_response():
        return Response(
            {"detail": "The authentication service is temporarily unavailable."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
