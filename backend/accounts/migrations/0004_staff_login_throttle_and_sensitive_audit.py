# Written by hand to match accounts/models.py. Confirm it before relying on it:
# `manage.py makemigrations --check --dry-run --settings=config.isolated_test_settings`
# must report no changes, and the generated SQL must be reviewed. Apply it only
# to test_medisa_db until the primary database is separately approved. The audit
# trigger has to exist before any code writes audit rows.

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


FORWARD_SQL = """
CREATE OR REPLACE FUNCTION accounts_reject_sensitive_audit_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'Sensitive data access audit records are immutable and cannot be updated or deleted.'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER accounts_sensitivedataaccessaudit_immutable
BEFORE UPDATE OR DELETE
ON accounts_sensitivedataaccessaudit
FOR EACH ROW
EXECUTE FUNCTION accounts_reject_sensitive_audit_mutation();
"""


REVERSE_SQL = """
DROP TRIGGER IF EXISTS accounts_sensitivedataaccessaudit_immutable
ON accounts_sensitivedataaccessaudit;

DROP FUNCTION IF EXISTS accounts_reject_sensitive_audit_mutation();
"""


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('accounts', '0003_phoneotp_phoneotpthrottle'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='user',
            options={
                'permissions': [('view_sensitive_customer_data', 'Can view sensitive customer data')],
                'verbose_name': 'user',
                'verbose_name_plural': 'users',
            },
        ),
        migrations.CreateModel(
            name='StaffLoginThrottle',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('scope', models.CharField(choices=[('phone', 'Phone'), ('ip', 'Client IP fingerprint')], max_length=8)),
                ('key', models.CharField(max_length=64)),
                ('event_timestamps', models.JSONField(default=list)),
                ('last_activity_at', models.DateTimeField()),
            ],
            options={
                'constraints': [
                    models.UniqueConstraint(fields=('scope', 'key'), name='staff_login_throttle_uniq'),
                    models.CheckConstraint(condition=models.Q(('scope__in', ('phone', 'ip'))), name='staff_login_scope_check'),
                ],
            },
        ),
        migrations.CreateModel(
            name='SensitiveDataAccessAudit',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('context', models.CharField(choices=[('customer_lookup', 'Customer lookup'), ('order_support', 'Order support'), ('address_review', 'Address review')], max_length=32)),
                ('reason', models.CharField(max_length=255)),
                ('accessed_fields', models.JSONField(default=list)),
                ('accessed_at', models.DateTimeField(default=django.utils.timezone.now, editable=False)),
                ('actor', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='sensitive_data_accesses_performed', to=settings.AUTH_USER_MODEL)),
                ('customer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='sensitive_data_accesses_received', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('accessed_at', 'id'),
                'indexes': [models.Index(fields=['customer', 'accessed_at'], name='acc_sens_customer_time_idx')],
                'constraints': [
                    models.CheckConstraint(condition=models.Q(('context__in', ('customer_lookup', 'order_support', 'address_review'))), name='acc_sens_context_check'),
                    models.CheckConstraint(condition=models.Q(('reason', ''), _negated=True), name='acc_sens_reason_nonblank'),
                ],
            },
        ),
        migrations.RunSQL(
            sql=FORWARD_SQL,
            reverse_sql=REVERSE_SQL,
        ),
    ]
