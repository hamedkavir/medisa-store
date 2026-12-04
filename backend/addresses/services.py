from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.http import Http404
import re
from rest_framework.exceptions import PermissionDenied
from rest_framework.serializers import as_serializer_error

from addresses.models import CustomerAddress
from addresses.permissions import is_active_customer


_MAX_BIGINT = 9_223_372_036_854_775_807
_ASCII_ID = re.compile(r"\\A[0-9]{1,19}\\Z")


def _require_valid_id(value):
    if isinstance(value, bool):
        raise Http404
    if isinstance(value, int):
        pass
    elif isinstance(value, str) and _ASCII_ID.fullmatch(value):
        value = int(value)
    else:
        raise Http404
    if not 1 <= value <= _MAX_BIGINT:
        raise Http404
    return value


def _lock_customer(user_id):
    user = (
        get_user_model().objects.select_for_update()
        .filter(pk=user_id)
        .first()
    )
    if not is_active_customer(user):
        raise PermissionDenied("This account cannot manage customer addresses.")
    return user


def _lock_addresses(user_id):
    return list(
        CustomerAddress.objects.select_for_update(of=("self",))
        .filter(user_id=user_id)
        .select_related("city", "city__province")
        .order_by("pk")
    )


def _full_clean(address):
    try:
        address.full_clean()
    except DjangoValidationError as error:
        raise as_serializer_error(error) from None


def get_owned_address(user, address_id):
    address_id = _require_valid_id(address_id)
    try:
        return (
            CustomerAddress.objects.select_related("city", "city__province")
            .get(pk=address_id, user_id=user.pk)
        )
    except CustomerAddress.DoesNotExist:
        raise Http404 from None


@transaction.atomic
def create_address(user, validated_data):
    locked_user = _lock_customer(user.pk)
    existing_ids = list(
        CustomerAddress.objects.select_for_update(of=("self",))
        .filter(user_id=locked_user.pk)
        .values_list("pk", flat=True)
    )
    address = CustomerAddress(
        user=locked_user,
        is_default=not existing_ids,
        **validated_data,
    )
    _full_clean(address)
    address.save()
    return address


@transaction.atomic
def update_address(user, address_id, validated_data):
    address_id = _require_valid_id(address_id)
    locked_user = _lock_customer(user.pk)
    try:
        address = (
            CustomerAddress.objects.select_for_update(of=("self",))
            .select_related("city", "city__province")
            .get(pk=address_id, user_id=locked_user.pk)
        )
    except CustomerAddress.DoesNotExist:
        raise Http404 from None

    for field, value in validated_data.items():
        setattr(address, field, value)
    if validated_data:
        _full_clean(address)
        address.save()
    return address


@transaction.atomic
def set_default_address(user, address_id):
    address_id = _require_valid_id(address_id)
    locked_user = _lock_customer(user.pk)
    addresses = _lock_addresses(locked_user.pk)
    target = next((item for item in addresses if item.pk == address_id), None)
    if target is None:
        raise Http404

    if not target.is_default:
        for address in addresses:
            if address.is_default:
                address.is_default = False
                address.save(update_fields=("is_default", "updated_at"))
        target.is_default = True
        target.save(update_fields=("is_default", "updated_at"))
    return target


@transaction.atomic
def delete_address(user, address_id):
    address_id = _require_valid_id(address_id)
    locked_user = _lock_customer(user.pk)
    addresses = _lock_addresses(locked_user.pk)
    target = next((item for item in addresses if item.pk == address_id), None)
    if target is None:
        raise Http404

    was_default = target.is_default
    deleted_id = target.pk
    target.delete()

    replacement = None
    if was_default:
        remaining = [item for item in addresses if item.pk != deleted_id]
        if remaining:
            replacement = min(
                remaining,
                key=lambda item: (item.created_at, item.pk),
            )
            replacement.is_default = True
            replacement.save(update_fields=("is_default", "updated_at"))

    return {"deleted_id": deleted_id, "replacement": replacement}
