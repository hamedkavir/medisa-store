"""Versioned API URL configuration."""

from django.urls import path

from addresses.views import AddressDetailView, AddressListCreateView, AddressSetDefaultView
from accounts.views import (
    CurrentUserView,
    CsrfTokenView,
    LogoutView,
    OTPRequestView,
    OTPVerifyView,
)
from config.api_views import HealthCheckView
from locations.views import CityListView, ProvinceListView

app_name = "api"

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health"),
    path("auth/csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("auth/me/", CurrentUserView.as_view(), name="auth-me"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/otp/request/", OTPRequestView.as_view(), name="auth-otp-request"),
    path("auth/otp/verify/", OTPVerifyView.as_view(), name="auth-otp-verify"),
    path("account/addresses/", AddressListCreateView.as_view(), name="account-addresses"),
    path("account/addresses/<int:pk>/", AddressDetailView.as_view(), name="account-address-detail"),
    path("account/addresses/<int:pk>/set-default/", AddressSetDefaultView.as_view(), name="account-address-set-default"),
    path(
        "locations/provinces/",
        ProvinceListView.as_view(),
        name="locations-provinces",
    ),
    path(
        "locations/cities/",
        CityListView.as_view(),
        name="locations-cities",
    ),
]
