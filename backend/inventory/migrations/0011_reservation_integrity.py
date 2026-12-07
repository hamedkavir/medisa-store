import uuid

from django.db import migrations


DEFAULTS = (("online", 900), ("card_to_card", 7200), ("cod", 1800))
IDS = {method: uuid.uuid5(uuid.NAMESPACE_URL, f"medisa:reservation-policy:{method}") for method, _ in DEFAULTS}


def seed_policies(apps, schema_editor):
    Policy = apps.get_model("inventory", "ReservationPolicy")
    db = schema_editor.connection.alias
    for method, seconds in DEFAULTS:
        Policy.objects.using(db).get_or_create(
            payment_method=method,
            defaults={"id": IDS[method], "duration_seconds": seconds},
        )


def unseed_policies(apps, schema_editor):
    Policy = apps.get_model("inventory", "ReservationPolicy")
    db = schema_editor.connection.alias
    for method, seconds in DEFAULTS:
        Policy.objects.using(db).filter(
            pk=IDS[method], payment_method=method, duration_seconds=seconds,
        ).delete()


FORWARD = r"""
CREATE FUNCTION medisa_reservation_guard() RETURNS trigger AS $$
DECLARE item_variant uuid; item_quantity bigint; balance_variant uuid;
BEGIN
    IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'Reservation history is immutable'; END IF;
    IF TG_OP = 'UPDATE' THEN
        IF (OLD.id, OLD.order_item_id, OLD.balance_id, OLD.quantity, OLD.expires_at, OLD.idempotency_key, OLD.created_at)
           IS DISTINCT FROM (NEW.id, NEW.order_item_id, NEW.balance_id, NEW.quantity, NEW.expires_at, NEW.idempotency_key, NEW.created_at) THEN
            RAISE EXCEPTION 'Reservation identity is immutable';
        END IF;
        IF NEW.status <> OLD.status AND NOT (
            (OLD.status = 'active' AND NEW.status IN ('secured','released','expired')) OR
            (OLD.status = 'secured' AND NEW.status = 'released')
        ) THEN RAISE EXCEPTION 'Invalid reservation state transition'; END IF;
    END IF;
    SELECT variant_id, quantity INTO item_variant, item_quantity FROM orders_orderitem WHERE id=NEW.order_item_id;
    SELECT product_variant_id INTO balance_variant FROM inventory_inventorybalance WHERE id=NEW.balance_id;
    IF item_variant IS NULL OR item_variant <> balance_variant OR item_quantity <> NEW.quantity THEN
        RAISE EXCEPTION 'Reservation does not match order item and inventory balance';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_reservation_guard BEFORE INSERT OR UPDATE OR DELETE ON inventory_inventoryreservation
FOR EACH ROW EXECUTE FUNCTION medisa_reservation_guard();

CREATE FUNCTION medisa_reservation_event_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'Reservation event ledger is append-only'; END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_reservation_event_immutable BEFORE UPDATE OR DELETE ON inventory_inventoryreservationevent
FOR EACH ROW EXECUTE FUNCTION medisa_reservation_event_immutable();

CREATE FUNCTION medisa_order_item_requires_reservation() RETURNS trigger AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM inventory_inventoryreservation WHERE order_item_id=NEW.id) THEN
        RAISE EXCEPTION 'Every order item must have an inventory reservation';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
CREATE CONSTRAINT TRIGGER medisa_order_item_reservation_deferred
AFTER INSERT ON orders_orderitem DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION medisa_order_item_requires_reservation();

"""

REVERSE = r"""
DROP TRIGGER IF EXISTS medisa_reservation_event_immutable ON inventory_inventoryreservationevent;
DROP FUNCTION IF EXISTS medisa_reservation_event_immutable();
DROP TRIGGER IF EXISTS medisa_order_item_reservation_deferred ON orders_orderitem;
DROP FUNCTION IF EXISTS medisa_order_item_requires_reservation();
DROP TRIGGER IF EXISTS medisa_reservation_guard ON inventory_inventoryreservation;
DROP FUNCTION IF EXISTS medisa_reservation_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("orders", "0004_order_sequence_and_integrity_triggers"), ("inventory", "0010_inventoryreservation_order_item_and_more")]
    operations = [migrations.RunPython(seed_policies, unseed_policies), migrations.RunSQL(FORWARD, REVERSE)]
