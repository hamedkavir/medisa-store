from django.db import migrations


FORWARD = r"""
CREATE FUNCTION medisa_payment_guard() RETURNS trigger AS $$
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
CREATE TRIGGER medisa_payment_guard BEFORE UPDATE ON payments_payment
FOR EACH ROW EXECUTE FUNCTION medisa_payment_guard();

CREATE FUNCTION medisa_payment_event_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'Payment event ledger is append-only'; END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_payment_event_immutable BEFORE UPDATE OR DELETE ON payments_paymentevent
FOR EACH ROW EXECUTE FUNCTION medisa_payment_event_immutable();

CREATE FUNCTION medisa_cod_collection_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'COD collection history is immutable'; END IF;
        IF (OLD.payment_id, OLD.amount_toman, OLD.idempotency_key, OLD.collected_at, OLD.recorded_by_id, OLD.created_at)
           IS DISTINCT FROM (NEW.payment_id, NEW.amount_toman, NEW.idempotency_key, NEW.collected_at, NEW.recorded_by_id, NEW.created_at) THEN
            RAISE EXCEPTION 'COD collection facts are immutable';
        END IF;
        IF OLD.voided_at IS NOT NULL OR NEW.voided_at IS NULL OR NEW.void_reason = '' OR NEW.voided_by_id IS NULL THEN
            RAISE EXCEPTION 'COD correction must be a one-time audited void';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_cod_collection_guard BEFORE UPDATE OR DELETE ON payments_codcollection
FOR EACH ROW EXECUTE FUNCTION medisa_cod_collection_guard();

CREATE FUNCTION medisa_card_submission_guard() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Card transfer evidence is immutable';
    ELSIF TG_OP = 'UPDATE' THEN
        IF (OLD.payment_id, OLD.receipt_image, OLD.source_card_last_four, OLD.transferred_amount_toman,
            OLD.transferred_at, OLD.receipt_sha256, OLD.idempotency_key, OLD.submitted_by_id, OLD.created_at)
           IS DISTINCT FROM
           (NEW.payment_id, NEW.receipt_image, NEW.source_card_last_four, NEW.transferred_amount_toman,
            NEW.transferred_at, NEW.receipt_sha256, NEW.idempotency_key, NEW.submitted_by_id, NEW.created_at)
           OR OLD.approved IS NOT NULL OR NEW.approved IS NULL OR NEW.reviewed_at IS NULL OR NEW.reviewed_by_id IS NULL OR NEW.review_reason = '' THEN
            RAISE EXCEPTION 'Card evidence is immutable; review may be recorded once';
        END IF;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_card_submission_guard BEFORE UPDATE OR DELETE ON payments_cardtransfersubmission
FOR EACH ROW EXECUTE FUNCTION medisa_card_submission_guard();

CREATE FUNCTION medisa_payment_order_total_check() RETURNS trigger AS $$
DECLARE target_id uuid; amount bigint; expected bigint; method varchar;
BEGIN
    IF TG_TABLE_NAME = 'payments_codcollection' THEN
        IF TG_OP = 'DELETE' THEN target_id := OLD.payment_id; ELSE target_id := NEW.payment_id; END IF;
    ELSE target_id := COALESCE(NEW.id, OLD.id); END IF;
    SELECT p.amount_toman, o.total_toman, o.payment_method INTO amount, expected, method
      FROM payments_payment p JOIN orders_order o ON o.id=p.order_id WHERE p.id=target_id;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF amount <> expected THEN RAISE EXCEPTION 'Payment amount must match immutable order total'; END IF;
    IF method = 'cod' AND (SELECT COALESCE(SUM(amount_toman),0) FROM payments_codcollection
                            WHERE payment_id=target_id AND voided_at IS NULL) > amount THEN
        RAISE EXCEPTION 'COD collections exceed order total';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
CREATE CONSTRAINT TRIGGER medisa_payment_total_deferred AFTER INSERT OR UPDATE ON payments_payment
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION medisa_payment_order_total_check();
CREATE CONSTRAINT TRIGGER medisa_cod_total_deferred AFTER INSERT OR UPDATE ON payments_codcollection
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION medisa_payment_order_total_check();
"""

REVERSE = r"""
DROP TRIGGER IF EXISTS medisa_cod_total_deferred ON payments_codcollection;
DROP TRIGGER IF EXISTS medisa_payment_total_deferred ON payments_payment;
DROP FUNCTION IF EXISTS medisa_payment_order_total_check();
DROP TRIGGER IF EXISTS medisa_card_submission_guard ON payments_cardtransfersubmission;
DROP FUNCTION IF EXISTS medisa_card_submission_guard();
DROP TRIGGER IF EXISTS medisa_cod_collection_guard ON payments_codcollection;
DROP FUNCTION IF EXISTS medisa_cod_collection_guard();
DROP TRIGGER IF EXISTS medisa_payment_event_immutable ON payments_paymentevent;
DROP FUNCTION IF EXISTS medisa_payment_event_immutable();
DROP TRIGGER IF EXISTS medisa_payment_guard ON payments_payment;
DROP FUNCTION IF EXISTS medisa_payment_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("payments", "0002_alter_cardtransfersubmission_receipt_image")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
