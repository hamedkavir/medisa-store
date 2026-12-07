from django.db import migrations, models
from django.db.models import Q


FORWARD_TRIGGER = r"""
CREATE OR REPLACE FUNCTION medisa_payment_guard() RETURNS trigger AS $$
BEGIN
    IF (OLD.id, OLD.order_id, OLD.attempt_number, OLD.amount_toman, OLD.idempotency_key, OLD.created_at)
       IS DISTINCT FROM (NEW.id, NEW.order_id, NEW.attempt_number, NEW.amount_toman, NEW.idempotency_key, NEW.created_at) THEN
        RAISE EXCEPTION 'Payment identity and amount are immutable';
    END IF;
    IF NEW.status <> OLD.status AND NOT (
        (OLD.status = 'pending' AND NEW.status IN ('initiating','pending_review','failed','expired','cancelled')) OR
        (OLD.status = 'pending' AND NEW.status = 'succeeded' AND
         (SELECT payment_method FROM orders_order WHERE id=OLD.order_id) = 'cod') OR
        (OLD.status = 'initiating' AND NEW.status IN ('initiated','initiation_unknown','pending','failed','expired','cancelled')) OR
        (OLD.status = 'initiation_unknown' AND NEW.status IN ('succeeded','failed','expired','cancelled')) OR
        (OLD.status = 'initiated' AND NEW.status IN ('succeeded','failed','expired','cancelled','initiation_unknown')) OR
        (OLD.status = 'pending_review' AND NEW.status IN ('succeeded','rejected','expired','cancelled')) OR
        (OLD.status IN ('failed','rejected','expired') AND NEW.status = 'cancelled') OR
        (OLD.status = 'succeeded' AND NEW.status = 'pending' AND
         (SELECT payment_method FROM orders_order WHERE id=OLD.order_id) = 'cod')
    ) THEN
        RAISE EXCEPTION 'Invalid payment status transition: % -> %', OLD.status, NEW.status;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

REVERSE_TRIGGER = r"""
CREATE OR REPLACE FUNCTION medisa_payment_guard() RETURNS trigger AS $$
BEGIN
    IF (OLD.id, OLD.order_id, OLD.attempt_number, OLD.amount_toman, OLD.idempotency_key, OLD.created_at)
       IS DISTINCT FROM (NEW.id, NEW.order_id, NEW.attempt_number, NEW.amount_toman, NEW.idempotency_key, NEW.created_at) THEN
        RAISE EXCEPTION 'Payment identity and amount are immutable';
    END IF;
    IF NEW.status <> OLD.status AND NOT (
        (OLD.status = 'pending' AND NEW.status IN ('initiated','pending_review','failed','expired','cancelled')) OR
        (OLD.status = 'pending' AND NEW.status = 'succeeded' AND
         (SELECT payment_method FROM orders_order WHERE id=OLD.order_id) = 'cod') OR
        (OLD.status = 'initiated' AND NEW.status IN ('succeeded','failed','expired','cancelled')) OR
        (OLD.status = 'pending_review' AND NEW.status IN ('succeeded','rejected','expired','cancelled')) OR
        (OLD.status IN ('failed','rejected','expired') AND NEW.status = 'cancelled') OR
        (OLD.status = 'succeeded' AND NEW.status = 'pending' AND
         (SELECT payment_method FROM orders_order WHERE id=OLD.order_id) = 'cod')
    ) THEN
        RAISE EXCEPTION 'Invalid payment status transition: % -> %', OLD.status, NEW.status;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""


class Migration(migrations.Migration):
    dependencies = [("payments", "0004_alter_paymentevent_event_type")]

    operations = [
        migrations.RunSQL(FORWARD_TRIGGER, REVERSE_TRIGGER),
        migrations.AddField(
            model_name="payment",
            name="initiation_started_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RemoveConstraint(model_name="payment", name="pay_status_valid"),
        migrations.AddConstraint(
            model_name="payment",
            constraint=models.CheckConstraint(
                condition=Q(status__in=("pending", "initiating", "initiation_unknown", "initiated", "pending_review", "succeeded", "failed", "rejected", "expired", "cancelled")),
                name="pay_status_valid",
            ),
        ),
        migrations.AlterField(
            model_name="payment",
            name="status",
            field=models.CharField(choices=[("pending", "در انتظار پرداخت"), ("initiating", "در حال اتصال به درگاه"), ("initiation_unknown", "نتیجه اتصال نامشخص"), ("initiated", "ارجاع به درگاه"), ("pending_review", "در انتظار بررسی"), ("succeeded", "پرداخت‌شده"), ("failed", "ناموفق"), ("rejected", "ردشده"), ("expired", "منقضی"), ("cancelled", "لغوشده")], default="pending", max_length=20),
        ),
        migrations.AlterField(
            model_name="paymentevent",
            name="event_type",
            field=models.CharField(choices=[("created", "ایجاد"), ("initiated", "ارجاع به درگاه"), ("initiation_unknown", "نتیجه اتصال نامشخص"), ("manual_reconciliation", "تطبیق دستی پرداخت"), ("callback", "بازگشت درگاه"), ("succeeded", "پرداخت موفق"), ("failed", "پرداخت ناموفق"), ("receipt_submitted", "ارسال رسید"), ("approved", "تأیید"), ("rejected", "رد"), ("cod_collected", "دریافت وجه هنگام تحویل"), ("collection_voided", "ابطال ثبت دریافت"), ("cancelled", "لغو پرداخت"), ("expired", "انقضای پرداخت"), ("refund_required", "نیازمند بازپرداخت")], max_length=24),
        ),
        migrations.AlterModelOptions(
            name="payment",
            options={
                "ordering": ("created_at", "attempt_number"),
                "permissions": [("reconcile_ambiguous_payment", "Can resolve an ambiguous gateway initiation after external verification")],
            },
        ),
    ]
