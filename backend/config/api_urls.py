"""Versioned API URL configuration."""

from django.urls import path

from config.api_views import HealthCheckView

app_name = "api"

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health"),
]
