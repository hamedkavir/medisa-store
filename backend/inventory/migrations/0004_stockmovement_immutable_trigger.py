
from django.db import migrations


FORWARD_SQL = """
CREATE OR REPLACE FUNCTION inventory_reject_stockmovement_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION
        'StockMovement records are immutable and cannot be updated or deleted.'
        USING ERRCODE = '55000';
END;
$$;

CREATE TRIGGER inventory_stockmovement_immutable
BEFORE UPDATE OR DELETE
ON inventory_stockmovement
FOR EACH ROW
EXECUTE FUNCTION inventory_reject_stockmovement_mutation();
"""


REVERSE_SQL = """
DROP TRIGGER IF EXISTS inventory_stockmovement_immutable
ON inventory_stockmovement;

DROP FUNCTION IF EXISTS inventory_reject_stockmovement_mutation();
"""


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0003_stockmovement_inv_move_valid_condition_and_more"),
    ]

    operations = [
        migrations.RunSQL(
            sql=FORWARD_SQL,
            reverse_sql=REVERSE_SQL,
        ),
    ]
