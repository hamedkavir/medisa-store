"""Tests for the shared sensitive-data access audit (append-only, fail-closed)."""

from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from accounts.models import SensitiveDataAccessAudit, User
from accounts.sensitive_data_audit import record_sensitive_data_access


def _sensitive_permission():
    return Permission.objects.get(
        codename="view_sensitive_customer_data", content_type__app_label="accounts"
    )


class SensitiveDataAuditTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user(phone_number="09121234567", first_name="Sara")
        self.reader = User.objects.create_user(phone_number="09351234567", is_staff=True)
        self.reader.user_permissions.add(_sensitive_permission())

    def _record(self, **overrides):
        arguments = {
            "actor": self.reader,
            "customer": self.customer,
            "context": "customer_lookup",
            "reason": "پیگیری سفارش مشتری",
            "fields": ["phone_number", "postal_code"],
        }
        arguments.update(overrides)
        return record_sensitive_data_access(**arguments)

    def test_permitted_read_is_recorded_with_field_names_but_not_values(self):
        audit = self._record()
        audit.refresh_from_db()

        self.assertEqual(audit.actor_id, self.reader.pk)
        self.assertEqual(audit.customer_id, self.customer.pk)
        self.assertEqual(audit.context, "customer_lookup")
        self.assertEqual(audit.accessed_fields, ["phone_number", "postal_code"])
        self.assertNotIn(self.customer.phone_number, str(audit.accessed_fields))
        self.assertIsNotNone(audit.accessed_at)

    def test_staff_without_the_permission_is_denied(self):
        plain = User.objects.create_user(phone_number="09351234568", is_staff=True)

        with self.assertRaises(PermissionDenied):
            self._record(actor=plain)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)

    def test_customer_holding_the_permission_is_denied(self):
        self.customer.user_permissions.add(_sensitive_permission())

        with self.assertRaises(PermissionDenied):
            self._record(actor=self.customer)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)

    def test_inactive_staff_holding_the_permission_is_denied(self):
        inactive = User.objects.create_user(
            phone_number="09351234569", is_staff=True, is_active=False
        )
        inactive.user_permissions.add(_sensitive_permission())

        with self.assertRaises(PermissionDenied):
            self._record(actor=inactive)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)

    def test_blank_reason_unknown_context_and_bad_field_names_are_rejected(self):
        cases = {
            "blank reason": {"reason": "   "},
            "unknown context": {"context": "free_text"},
            "empty fields": {"fields": []},
            "field value instead of name": {"fields": ["+989121234567"]},
        }
        for label, overrides in cases.items():
            with self.subTest(label), self.assertRaises(ValidationError):
                self._record(**overrides)
        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)

    def test_audit_rows_cannot_be_updated_or_deleted(self):
        audit = self._record()

        with self.assertRaises(DatabaseError), transaction.atomic():
            SensitiveDataAccessAudit.objects.filter(pk=audit.pk).update(reason="changed")
        with self.assertRaises(DatabaseError), transaction.atomic():
            SensitiveDataAccessAudit.objects.filter(pk=audit.pk).delete()
        with self.assertRaises(ValidationError):
            audit.delete()

    def test_audited_users_cannot_be_deleted(self):
        self._record()

        with self.assertRaises(ProtectedError):
            self.customer.delete()

    def test_failed_audit_write_raises_and_leaves_no_record(self):
        with patch.object(
            SensitiveDataAccessAudit.objects, "create", side_effect=DatabaseError("write failed")
        ):
            with self.assertRaises(DatabaseError):
                self._record()

        self.assertEqual(SensitiveDataAccessAudit.objects.count(), 0)
