from rest_framework.permissions import BasePermission


def is_active_customer(user):
    return bool(
        user
        and user.is_authenticated
        and user.is_active
        and not user.is_staff
        and not user.is_superuser
    )


class IsActiveCustomer(BasePermission):
    message = "Only active customer accounts may use this endpoint."

    def has_permission(self, request, view):
        return is_active_customer(request.user)
