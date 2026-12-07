from django.db import migrations


FORWARD = r"""
CREATE SEQUENCE orders_order_number_seq AS bigint START WITH 1 INCREMENT BY 1 NO CYCLE;

CREATE FUNCTION medisa_order_immutable_and_transition() RETURNS trigger AS $$
BEGIN
    IF (OLD.id, OLD.order_number, OLD.customer_id, OLD.warehouse_id, OLD.payment_method,
        OLD.idempotency_key, OLD.request_fingerprint, OLD.recipient_first_name,
        OLD.recipient_last_name, OLD.recipient_phone, OLD.province_name, OLD.city_name,
        OLD.district, OLD.street, OLD.plaque, OLD.unit, OLD.alley, OLD.additional_info,
        OLD.postal_code, OLD.subtotal_toman, OLD.discount_toman, OLD.shipping_toman,
        OLD.tax_toman, OLD.total_toman, OLD.created_at)
       IS DISTINCT FROM
       (NEW.id, NEW.order_number, NEW.customer_id, NEW.warehouse_id, NEW.payment_method,
        NEW.idempotency_key, NEW.request_fingerprint, NEW.recipient_first_name,
        NEW.recipient_last_name, NEW.recipient_phone, NEW.province_name, NEW.city_name,
        NEW.district, NEW.street, NEW.plaque, NEW.unit, NEW.alley, NEW.additional_info,
        NEW.postal_code, NEW.subtotal_toman, NEW.discount_toman, NEW.shipping_toman,
        NEW.tax_toman, NEW.total_toman, NEW.created_at) THEN
        RAISE EXCEPTION 'Order identity, address and price snapshots are immutable';
    END IF;
    IF NEW.status <> OLD.status AND NOT (
        (OLD.status = 'placed' AND NEW.status IN ('confirmed','cancelled')) OR
        (OLD.status = 'confirmed' AND NEW.status IN ('preparing','cancelled')) OR
        (OLD.status = 'preparing' AND NEW.status = 'cancelled')
    ) THEN
        RAISE EXCEPTION 'Invalid order status transition: % -> %', OLD.status, NEW.status;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_order_immutable_transition
BEFORE UPDATE ON orders_order FOR EACH ROW EXECUTE FUNCTION medisa_order_immutable_and_transition();

CREATE FUNCTION medisa_order_item_guard() RETURNS trigger AS $$
DECLARE v_product_id uuid; v_order_status varchar;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Order item snapshots are immutable';
    END IF;
    SELECT product_id INTO v_product_id FROM catalog_productvariant WHERE id = NEW.variant_id;
    SELECT status INTO v_order_status FROM orders_order WHERE id=NEW.order_id;
    IF v_product_id IS NULL OR v_product_id <> NEW.product_id OR v_order_status <> 'placed' THEN
        RAISE EXCEPTION 'Order item product does not match variant';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_order_item_guard
BEFORE INSERT OR UPDATE OR DELETE ON orders_orderitem
FOR EACH ROW EXECUTE FUNCTION medisa_order_item_guard();

CREATE FUNCTION medisa_order_must_have_items() RETURNS trigger AS $$
DECLARE target_id uuid; item_count bigint; computed_total numeric;
BEGIN
    IF TG_TABLE_NAME = 'orders_orderitem' THEN target_id := NEW.order_id;
    ELSE target_id := COALESCE(NEW.id, OLD.id); END IF;
    SELECT COUNT(*), COALESCE(SUM(line_total_toman), 0)
      INTO item_count, computed_total FROM orders_orderitem WHERE order_id = target_id;
    IF item_count < 1 THEN RAISE EXCEPTION 'Every order must contain an item'; END IF;
    IF computed_total <> (SELECT subtotal_toman FROM orders_order WHERE id = target_id) THEN
        RAISE EXCEPTION 'Order items do not match order subtotal';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
CREATE CONSTRAINT TRIGGER medisa_order_items_deferred
AFTER INSERT OR UPDATE ON orders_order DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION medisa_order_must_have_items();
CREATE CONSTRAINT TRIGGER medisa_order_item_total_deferred
AFTER INSERT ON orders_orderitem DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION medisa_order_must_have_items();

CREATE FUNCTION medisa_order_event_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'Order event ledger is append-only'; END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER medisa_order_event_immutable
BEFORE UPDATE OR DELETE ON orders_orderevent FOR EACH ROW EXECUTE FUNCTION medisa_order_event_immutable();
"""

REVERSE = r"""
DROP TRIGGER IF EXISTS medisa_order_event_immutable ON orders_orderevent;
DROP FUNCTION IF EXISTS medisa_order_event_immutable();
DROP TRIGGER IF EXISTS medisa_order_item_total_deferred ON orders_orderitem;
DROP TRIGGER IF EXISTS medisa_order_items_deferred ON orders_order;
DROP FUNCTION IF EXISTS medisa_order_must_have_items();
DROP TRIGGER IF EXISTS medisa_order_item_guard ON orders_orderitem;
DROP FUNCTION IF EXISTS medisa_order_item_guard();
DROP TRIGGER IF EXISTS medisa_order_immutable_transition ON orders_order;
DROP FUNCTION IF EXISTS medisa_order_immutable_and_transition();
DROP SEQUENCE IF EXISTS orders_order_number_seq;
"""


class Migration(migrations.Migration):
    dependencies = [("orders", "0003_order_ord_v1_no_discount_shipping_tax_and_more")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
