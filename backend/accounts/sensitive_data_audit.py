"""The single audit path for staff reads of sensitive customer fields.

Callers must treat an exception from ``record_sensitive_data_access`` as a
denial and return no sensitive data.
"""

import re

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from accounts.models import SensitiveDataAccessAudit


SENSITIVE_DATA_PERMISSION = "accounts.view_sensitive_customer_data"
_FIELD_IDENTIFIER = re.compile(r"^[a-z][a-z_]{0,39}$")
_MAX_REASON_LENGTH = 255


def record_sensitive_data_access(*, actor, customer, context, reason, fields):
    """Persist one audit row before the caller returns sensitive fields."""
    if not (
        actor is not None
        and actor.is_active
        and actor.is_staff
        and actor.has_perm(SENSITIVE_DATA_PERMISSION)
    ):
        raise PermissionDenied
    if customer is None or customer.pk is None:
        raise ValidationError("A customer is required.")
    if context not in SensitiveDataAccessAudit.Context.values:
        raise ValidationError("Unknown sensitive-data access context.")
    reason = (reason or "").strip()
    if not reason or len(reason) > _MAX_REASON_LENGTH:
        raise ValidationError("A reason is required.")
    if (
        not isinstance(fields, (list, tuple))
        or not fields
        or any(not isinstance(name, str) or not _FIELD_IDENTIFIER.fullmatch(name) for name in fields)
    ):
        raise ValidationError("Accessed field identifiers are invalid.")

    with transaction.atomic():
        return SensitiveDataAccessAudit.objects.create(
            actor=actor,
            customer=customer,
            context=context,
            reason=reason,
            accessed_fields=list(fields),
        )
