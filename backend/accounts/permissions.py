"""Reusable staff authorization for administration endpoints.

``is_staff`` is the entry gate only. Each endpoint also requires its exact
Django permission, so staff status never grants an action by itself.
"""

from rest_framework.permissions import BasePermission


class IsActiveStaff(BasePermission):
    """An authenticated, active staff session."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_staff)


def staff_permission(codename):
    """Return a permission class: active staff plus one exact Django permission."""

    class HasStaffPermission(IsActiveStaff):
        def has_permission(self, request, view):
            return super().has_permission(request, view) and request.user.has_perm(codename)

    return HasStaffPermission
