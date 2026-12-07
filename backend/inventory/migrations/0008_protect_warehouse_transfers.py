
from django.db import migrations


FORWARD_SQL = """
CREATE OR REPLACE FUNCTION inventory_guard_warehouse_transfer()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'draft'
           OR NEW.dispatched_at IS NOT NULL
           OR NEW.closed_at IS NOT NULL
           OR NEW.closed_by_id IS NOT NULL THEN
            RAISE EXCEPTION
                'New warehouse transfers must start as clean drafts.'
                USING ERRCODE = '55000';
        END IF;

        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'Warehouse transfer documents cannot be deleted.'
            USING ERRCODE = '55000';
    END IF;

    IF OLD.id IS DISTINCT FROM NEW.id
       OR OLD.created_at IS DISTINCT FROM NEW.created_at THEN
        RAISE EXCEPTION
            'Transfer identity and creation timestamp are immutable.'
            USING ERRCODE = '55000';
    END IF;

    IF OLD.status = 'draft' THEN
        IF NEW.status NOT IN ('draft', 'dispatched') THEN
            RAISE EXCEPTION
                'Invalid warehouse transfer status transition.'
                USING ERRCODE = '55000';
        END IF;

        IF NEW.status = 'draft' THEN
            IF NEW.dispatched_at IS NOT NULL
               OR NEW.closed_at IS NOT NULL
               OR NEW.closed_by_id IS NOT NULL THEN
                RAISE EXCEPTION
                    'Draft transfer cannot contain dispatch or closure data.'
                    USING ERRCODE = '55000';
            END IF;
        ELSE
            IF NEW.dispatched_at IS NULL
               OR OLD.dispatched_at IS NOT NULL
               OR OLD.closed_at IS NOT NULL
               OR OLD.closed_by_id IS NOT NULL
               OR NEW.closed_at IS NOT NULL
               OR NEW.closed_by_id IS NOT NULL THEN
                RAISE EXCEPTION
                    'Dispatch or closure timestamp is invalid.'
                    USING ERRCODE = '55000';
            END IF;

            IF OLD.code IS DISTINCT FROM NEW.code
               OR OLD.source_warehouse_id
                    IS DISTINCT FROM NEW.source_warehouse_id
               OR OLD.destination_warehouse_id
                    IS DISTINCT FROM NEW.destination_warehouse_id
               OR OLD.created_by_id IS DISTINCT FROM NEW.created_by_id
               OR OLD.notes IS DISTINCT FROM NEW.notes THEN
                RAISE EXCEPTION
                    'Transfer identity fields cannot change during dispatch.'
                    USING ERRCODE = '55000';
            END IF;
        END IF;

        RETURN NEW;
    END IF;

    IF OLD.status IN ('received', 'closed_shortage') THEN
        RAISE EXCEPTION
            'Completed warehouse transfers are immutable.'
            USING ERRCODE = '55000';
    END IF;

    IF OLD.code IS DISTINCT FROM NEW.code
       OR OLD.source_warehouse_id
            IS DISTINCT FROM NEW.source_warehouse_id
       OR OLD.destination_warehouse_id
            IS DISTINCT FROM NEW.destination_warehouse_id
       OR OLD.created_by_id IS DISTINCT FROM NEW.created_by_id
       OR OLD.notes IS DISTINCT FROM NEW.notes
       OR OLD.dispatched_at IS DISTINCT FROM NEW.dispatched_at THEN
        RAISE EXCEPTION
            'Dispatched transfer identity fields are immutable.'
            USING ERRCODE = '55000';
    END IF;

    IF OLD.status = 'dispatched'
       AND NEW.status NOT IN (
           'dispatched',
           'partially_received',
           'received',
           'closed_shortage'
       ) THEN
        RAISE EXCEPTION
            'Invalid warehouse transfer status transition.'
            USING ERRCODE = '55000';
    END IF;

    IF OLD.status = 'partially_received'
       AND NEW.status NOT IN (
           'partially_received',
           'received',
           'closed_shortage'
       ) THEN
        RAISE EXCEPTION
            'Invalid warehouse transfer status transition.'
            USING ERRCODE = '55000';
    END IF;

    IF NEW.status = 'closed_shortage' THEN
        IF OLD.closed_at IS NOT NULL
           OR OLD.closed_by_id IS NOT NULL
           OR NEW.closed_at IS NULL
           OR NEW.closed_by_id IS NULL THEN
            RAISE EXCEPTION
                'Shortage closure audit information is invalid.'
                USING ERRCODE = '55000';
        END IF;
    ELSE
        IF NEW.closed_at IS DISTINCT FROM OLD.closed_at
           OR NEW.closed_by_id IS DISTINCT FROM OLD.closed_by_id THEN
            RAISE EXCEPTION
                'Shortage closure fields can only change when closing.'
                USING ERRCODE = '55000';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION inventory_guard_warehouse_transfer_line()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    transfer_status varchar(20);
BEGIN
    IF TG_OP = 'INSERT' THEN
        SELECT status
        INTO transfer_status
        FROM inventory_warehousetransfer
        WHERE id = NEW.transfer_id
        FOR UPDATE;

        IF NOT FOUND OR transfer_status <> 'draft' THEN
            RAISE EXCEPTION
                'Transfer lines can only be created for draft transfers.'
                USING ERRCODE = '55000';
        END IF;

        IF NEW.dispatched_quantity <> 0
           OR NEW.received_quantity <> 0
           OR NEW.shortage_quantity <> 0 THEN
            RAISE EXCEPTION
                'New transfer lines must have zero movement quantities.'
                USING ERRCODE = '55000';
        END IF;

        RETURN NEW;
    END IF;

    SELECT status
    INTO transfer_status
    FROM inventory_warehousetransfer
    WHERE id = OLD.transfer_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Parent warehouse transfer does not exist.'
            USING ERRCODE = '55000';
    END IF;

    IF TG_OP = 'DELETE' THEN
        IF transfer_status <> 'draft' THEN
            RAISE EXCEPTION
                'Dispatched transfer lines cannot be deleted.'
                USING ERRCODE = '55000';
        END IF;

        RETURN OLD;
    END IF;

    IF OLD.id IS DISTINCT FROM NEW.id
       OR OLD.created_at IS DISTINCT FROM NEW.created_at
       OR OLD.transfer_id IS DISTINCT FROM NEW.transfer_id THEN
        RAISE EXCEPTION
            'Transfer line identity fields are immutable.'
            USING ERRCODE = '55000';
    END IF;

    IF transfer_status = 'draft' THEN
        IF NEW.received_quantity <> 0
           OR NEW.shortage_quantity <> 0
           OR NEW.dispatched_quantity NOT IN (0, NEW.quantity) THEN
            RAISE EXCEPTION
                'Invalid quantities for a draft transfer line.'
                USING ERRCODE = '55000';
        END IF;

        RETURN NEW;
    END IF;

    IF transfer_status NOT IN ('dispatched', 'partially_received') THEN
        RAISE EXCEPTION
            'Completed transfer lines cannot be changed.'
            USING ERRCODE = '55000';
    END IF;

    IF OLD.product_variant_id IS DISTINCT FROM NEW.product_variant_id
       OR OLD.quantity IS DISTINCT FROM NEW.quantity
       OR OLD.dispatched_quantity IS DISTINCT FROM NEW.dispatched_quantity THEN
        RAISE EXCEPTION
            'Dispatched transfer line details are immutable.'
            USING ERRCODE = '55000';
    END IF;

    IF NEW.received_quantity < OLD.received_quantity
       OR NEW.shortage_quantity < OLD.shortage_quantity THEN
        RAISE EXCEPTION
            'Received and shortage quantities cannot decrease.'
            USING ERRCODE = '55000';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION inventory_guard_transfer_receipt()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    transfer_status varchar(20);
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION
            'Transfer receipts are immutable.'
            USING ERRCODE = '55000';
    END IF;

    SELECT status
    INTO transfer_status
    FROM inventory_warehousetransfer
    WHERE id = NEW.transfer_id
    FOR UPDATE;

    IF NOT FOUND
       OR transfer_status NOT IN ('dispatched', 'partially_received') THEN
        RAISE EXCEPTION
            'Receipts can only be created for open dispatched transfers.'
            USING ERRCODE = '55000';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER inventory_transfer_receipt_guard
BEFORE INSERT OR UPDATE OR DELETE
ON inventory_transferreceipt
FOR EACH ROW
EXECUTE FUNCTION inventory_guard_transfer_receipt();


CREATE OR REPLACE FUNCTION inventory_guard_transfer_receipt_line()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    receipt_transfer_id uuid;
    line_transfer_id uuid;
    transfer_status varchar(20);
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION
            'Transfer receipt lines are immutable.'
            USING ERRCODE = '55000';
    END IF;

    SELECT transfer_id
    INTO receipt_transfer_id
    FROM inventory_transferreceipt
    WHERE id = NEW.receipt_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Transfer receipt does not exist.'
            USING ERRCODE = '55000';
    END IF;

    SELECT transfer_id
    INTO line_transfer_id
    FROM inventory_warehousetransferline
    WHERE id = NEW.transfer_line_id;

    IF NOT FOUND OR line_transfer_id <> receipt_transfer_id THEN
        RAISE EXCEPTION
            'Receipt line must reference a line from the same transfer.'
            USING ERRCODE = '55000';
    END IF;

    SELECT status
    INTO transfer_status
    FROM inventory_warehousetransfer
    WHERE id = receipt_transfer_id
    FOR UPDATE;

    IF NOT FOUND
   OR transfer_status NOT IN ('dispatched','partially_received') THEN
        RAISE EXCEPTION
            'Receipt lines can only be added to open transfers.'
            USING ERRCODE = '55000';
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER inventory_transfer_receipt_line_guard
BEFORE INSERT OR UPDATE OR DELETE
ON inventory_transferreceiptline
FOR EACH ROW
EXECUTE FUNCTION inventory_guard_transfer_receipt_line();

CREATE TRIGGER inventory_warehouse_transfer_line_guard
BEFORE INSERT OR UPDATE OR DELETE
ON inventory_warehousetransferline
FOR EACH ROW
EXECUTE FUNCTION inventory_guard_warehouse_transfer_line();


CREATE TRIGGER inventory_warehouse_transfer_guard
BEFORE INSERT OR UPDATE OR DELETE
ON inventory_warehousetransfer
FOR EACH ROW
EXECUTE FUNCTION inventory_guard_warehouse_transfer();

CREATE OR REPLACE FUNCTION inventory_validate_transfer_consistency()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    target_transfer_id uuid;
    transfer_status varchar(20);
BEGIN
    IF TG_TABLE_NAME = 'inventory_warehousetransfer' THEN
        IF TG_OP = 'DELETE' THEN
            target_transfer_id := OLD.id;
        ELSE
            target_transfer_id := NEW.id;
        END IF;

    ELSIF TG_TABLE_NAME = 'inventory_warehousetransferline' THEN
        IF TG_OP = 'DELETE' THEN
            target_transfer_id := OLD.transfer_id;
        ELSE
            target_transfer_id := NEW.transfer_id;
        END IF;

    ELSIF TG_TABLE_NAME = 'inventory_transferreceipt' THEN
        IF TG_OP = 'DELETE' THEN
            target_transfer_id := OLD.transfer_id;
        ELSE
            target_transfer_id := NEW.transfer_id;
        END IF;

    ELSIF TG_TABLE_NAME = 'inventory_transferreceiptline' THEN
        IF TG_OP = 'DELETE' THEN
            SELECT transfer_id
            INTO target_transfer_id
            FROM inventory_transferreceipt
            WHERE id = OLD.receipt_id;
        ELSE
            SELECT transfer_id
            INTO target_transfer_id
            FROM inventory_transferreceipt
            WHERE id = NEW.receipt_id;
        END IF;
    ELSE
        RAISE EXCEPTION
            'Unexpected table for transfer consistency validation.'
            USING ERRCODE = '55000';
    END IF;

    IF target_transfer_id IS NULL THEN
        RAISE EXCEPTION
            'Cannot determine warehouse transfer for consistency validation.'
            USING ERRCODE = '55000';
    END IF;

    SELECT status
    INTO transfer_status
    FROM inventory_warehousetransfer
    WHERE id = target_transfer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Warehouse transfer does not exist.'
            USING ERRCODE = '55000';
    END IF;

    -- Every receipt must contain at least one receipt line.
    IF EXISTS (
        SELECT 1
        FROM inventory_transferreceipt r
        WHERE r.transfer_id = target_transfer_id
          AND NOT EXISTS (
              SELECT 1
              FROM inventory_transferreceiptline rl
              WHERE rl.receipt_id = r.id
          )
    ) THEN
        RAISE EXCEPTION
            'A transfer receipt cannot be empty.'
            USING ERRCODE = '55000';
    END IF;

    -- Receipt line totals must equal each transfer line's received quantity.
    IF EXISTS (
        SELECT 1
        FROM inventory_warehousetransferline tl
        WHERE tl.transfer_id = target_transfer_id
          AND tl.received_quantity <> (
              SELECT COALESCE(SUM(rl.quantity_received), 0)
              FROM inventory_transferreceiptline rl
              INNER JOIN inventory_transferreceipt r
                  ON r.id = rl.receipt_id
              WHERE r.transfer_id = target_transfer_id
                AND rl.transfer_line_id = tl.id
          )
    ) THEN
        RAISE EXCEPTION
            'Transfer line received quantity does not match receipt history.'
            USING ERRCODE = '55000';
    END IF;

    -- Validate the final state of the transfer.
    IF transfer_status = 'draft' THEN

        IF EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND (
                  dispatched_quantity <> 0
                  OR received_quantity <> 0
                  OR shortage_quantity <> 0
              )
        ) OR EXISTS (
            SELECT 1
            FROM inventory_transferreceipt
            WHERE transfer_id = target_transfer_id
        ) THEN
            RAISE EXCEPTION
                'Draft transfer cannot contain dispatched, received or shortage quantities.'
                USING ERRCODE = '55000';
        END IF;

    ELSIF transfer_status = 'dispatched' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
        ) OR EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND (
                  dispatched_quantity <> quantity
                  OR received_quantity <> 0
                  OR shortage_quantity <> 0
              )
        ) OR EXISTS (
            SELECT 1
            FROM inventory_transferreceipt
            WHERE transfer_id = target_transfer_id
        ) THEN
            RAISE EXCEPTION
                'Dispatched transfer quantities are inconsistent.'
                USING ERRCODE = '55000';
        END IF;

    ELSIF transfer_status = 'partially_received' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND received_quantity > 0
        ) OR NOT EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND received_quantity + shortage_quantity
                  < dispatched_quantity
        ) OR EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND (
                  dispatched_quantity <> quantity
                  OR shortage_quantity <> 0
              )
        ) THEN
            RAISE EXCEPTION
                'Partially received transfer quantities are inconsistent.'
                USING ERRCODE = '55000';
        END IF;

    ELSIF transfer_status = 'received' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
        ) OR EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND (
                  dispatched_quantity <> quantity
                  OR received_quantity <> dispatched_quantity
                  OR shortage_quantity <> 0
              )
        ) THEN
            RAISE EXCEPTION
                'Received transfer must be fully received without shortage.'
                USING ERRCODE = '55000';
        END IF;

    ELSIF transfer_status = 'closed_shortage' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND shortage_quantity > 0
        ) OR NOT EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
        ) OR EXISTS (
            SELECT 1
            FROM inventory_warehousetransferline
            WHERE transfer_id = target_transfer_id
              AND (
                  dispatched_quantity <> quantity
                  OR received_quantity + shortage_quantity
                      <> dispatched_quantity
              )
        ) THEN
            RAISE EXCEPTION
                'Closed transfer shortage quantities are inconsistent.'
                USING ERRCODE = '55000';
        END IF;

    ELSE
        RAISE EXCEPTION
            'Unknown warehouse transfer status.'
            USING ERRCODE = '55000';
    END IF;

    RETURN NULL;
END;
$$;


CREATE CONSTRAINT TRIGGER inventory_transfer_consistency_check
AFTER INSERT OR UPDATE
ON inventory_warehousetransfer
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION inventory_validate_transfer_consistency();


CREATE CONSTRAINT TRIGGER inventory_transfer_line_consistency_check
AFTER INSERT OR UPDATE OR DELETE
ON inventory_warehousetransferline
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION inventory_validate_transfer_consistency();


CREATE CONSTRAINT TRIGGER inventory_transfer_receipt_consistency_check
AFTER INSERT
ON inventory_transferreceipt
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION inventory_validate_transfer_consistency();


CREATE CONSTRAINT TRIGGER inventory_transfer_receipt_line_consistency_check
AFTER INSERT
ON inventory_transferreceiptline
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION inventory_validate_transfer_consistency();
"""


REVERSE_SQL = """
DROP TRIGGER IF EXISTS inventory_transfer_receipt_line_consistency_check
ON inventory_transferreceiptline;

DROP TRIGGER IF EXISTS inventory_transfer_receipt_consistency_check
ON inventory_transferreceipt;

DROP TRIGGER IF EXISTS inventory_transfer_line_consistency_check
ON inventory_warehousetransferline;

DROP TRIGGER IF EXISTS inventory_transfer_consistency_check
ON inventory_warehousetransfer;

DROP TRIGGER IF EXISTS inventory_transfer_receipt_line_guard
ON inventory_transferreceiptline;

DROP FUNCTION IF EXISTS inventory_guard_transfer_receipt_line();

DROP TRIGGER IF EXISTS inventory_transfer_receipt_guard
ON inventory_transferreceipt;

DROP FUNCTION IF EXISTS inventory_guard_transfer_receipt();

DROP TRIGGER IF EXISTS inventory_warehouse_transfer_line_guard
ON inventory_warehousetransferline;

DROP FUNCTION IF EXISTS inventory_guard_warehouse_transfer_line();

DROP TRIGGER IF EXISTS inventory_warehouse_transfer_guard
ON inventory_warehousetransfer;

DROP FUNCTION IF EXISTS inventory_validate_transfer_consistency();

DROP FUNCTION IF EXISTS inventory_guard_warehouse_transfer();
"""


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0007_alter_warehousetransfer_options_and_more"),
    ]

    operations = [
        migrations.RunSQL(
            sql=FORWARD_SQL,
            reverse_sql=REVERSE_SQL,
        ),
    ]
