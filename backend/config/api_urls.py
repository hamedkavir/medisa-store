"""Versioned API URL configuration."""

from django.urls import path

from accounts.views import (
    CurrentUserView,
    CsrfTokenView,
    LogoutView,
    OTPRequestView,
    OTPVerifyView,
)
from config.api_views import HealthCheckView
from locations.views import PublicCityListView, PublicProvinceListView

app_name = "api"

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health"),
    path("auth/csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("auth/me/", CurrentUserView.as_view(), name="auth-me"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/otp/request/", OTPRequestView.as_view(), name="auth-otp-request"),
    path("auth/otp/verify/", OTPVerifyView.as_view(), name="auth-otp-verify"),
    path("locations/provinces/", PublicProvinceListView.as_view(), name="location-provinces"),
    path("locations/cities/", PublicCityListView.as_view(), name="location-cities"),
]
