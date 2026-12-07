from django.core.exceptions import ValidationError
from django.contrib.auth.models import Permission
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import TestCase
from django.db.models.deletion import ProtectedError
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections
from django.test import TransactionTestCase
from unittest.mock import patch
from django.contrib.auth import get_user_model

from inventory.models import (
    InventoryBalance,
    StockMovement,
    Warehouse,
    WarehouseTransfer,
    WarehouseTransferLine,
    TransferReceipt,
    TransferReceiptLine,
)

from inventory.services import close_transfer_shortage

from inventory.services import (
    change_stock_condition,
    record_stock_movement,
)

from catalog.models import Category, ProductVariant, create_product
from inventory.models import (
    InventoryBalance,
    StockMovement,
    Warehouse,
)

from inventory.services import (
    add_transfer_line,
    change_stock_condition,
    create_warehouse_transfer,
    dispatch_warehouse_transfer,
    receive_transfer_batch,
    record_stock_movement,
    remove_transfer_line,
    update_transfer_line,
)

class InventoryModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="آزمایشی",
            slug="test-category",
        )
        cls.product, cls.variant = create_product(
            product_data={
                "name": "محصول آزمایشی",
                "slug": "test-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TEST-SKU-001",
            },
            categories=[cls.category],
        )

    def setUp(self):
        self.warehouse = Warehouse.objects.create(
            code="WH-001",
            name="انبار اصلی",
            is_default=True,
        )

    def create_balance(self, **overrides):
        data = {
            "warehouse": self.warehouse,
            "product_variant": self.variant,
            "sellable_quantity": 10,
            "quarantine_quantity": 3,
            "damaged_quantity": 2,
            "reserved_quantity": 4,
        }
        data.update(overrides)
        return InventoryBalance.objects.create(**data)

    def test_available_and_physical_quantity(self):
        balance = self.create_balance()

        self.assertEqual(balance.available_quantity, 6)
        self.assertEqual(balance.physical_quantity, 15)

    def test_negative_sellable_quantity_is_rejected_by_database(self):
        balance = self.create_balance()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryBalance.objects.filter(pk=balance.pk).update(
                    sellable_quantity=-1
                )

    def test_negative_quarantine_quantity_is_rejected_by_database(self):
        balance = self.create_balance()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryBalance.objects.filter(pk=balance.pk).update(
                    quarantine_quantity=-1
                )

    def test_negative_damaged_quantity_is_rejected_by_database(self):
        balance = self.create_balance()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryBalance.objects.filter(pk=balance.pk).update(
                    damaged_quantity=-1
                )

    def test_negative_reserved_quantity_is_rejected_by_database(self):
        balance = self.create_balance()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryBalance.objects.filter(pk=balance.pk).update(
                    reserved_quantity=-1
                )

    def test_reserved_quantity_cannot_exceed_sellable_quantity(self):
        balance = self.create_balance()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryBalance.objects.filter(pk=balance.pk).update(
                    reserved_quantity=11
                )

    def test_warehouse_and_variant_combination_is_unique(self):
        self.create_balance()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                InventoryBalance.objects.create(
                    warehouse=self.warehouse,
                    product_variant=self.variant,
                )

    def test_warehouse_code_is_case_insensitively_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Warehouse.objects.create(
                    code="wh-001",
                    name="انبار تکراری",
                )

    def test_only_one_active_default_warehouse_is_allowed(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Warehouse.objects.create(
                    code="WH-002",
                    name="انبار دوم",
                    is_default=True,
                )

    def test_inactive_warehouse_cannot_be_default(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Warehouse.objects.create(
                    code="WH-003",
                    name="انبار غیرفعال",
                    is_active=False,
                    is_default=True,
                )

    def test_inactive_non_default_warehouse_is_allowed(self):
        warehouse = Warehouse.objects.create(
            code="WH-004",
            name="انبار غیرفعال",
            is_active=False,
            is_default=False,
        )

        self.assertFalse(warehouse.is_active)
        self.assertFalse(warehouse.is_default)

    def test_warehouse_with_balance_cannot_be_deleted(self):
        self.create_balance()

        with self.assertRaises(ProtectedError):
            self.warehouse.delete()

    def test_variant_with_balance_cannot_be_deleted(self):
        self.create_balance()

        with self.assertRaises(ProtectedError):
            ProductVariant.objects.filter(pk=self.variant.pk).delete()

    def create_movement(self, **overrides):
        data = {
            "warehouse": self.warehouse,
            "product_variant": self.variant,
            "stock_condition": StockMovement.StockCondition.SELLABLE,
            "movement_type": StockMovement.MovementType.RECEIPT,
            "quantity_delta": 5,
            "idempotency_key": uuid.uuid4(),
            "reason": "تست ثبت گردش",
        }
        data.update(overrides)

        movement, created = record_stock_movement(**data)
        self.assertTrue(created)
        return movement


    def test_stock_movement_insert_through_service_is_allowed(self):
        movement = self.create_movement()

        self.assertTrue(
            StockMovement.objects.filter(pk=movement.pk).exists()
        )


    def test_stock_movement_direct_manager_create_is_rejected(self):
        with self.assertRaises(ValidationError):
            StockMovement.objects.create(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta=5,
                idempotency_key=uuid.uuid4(),
            )

        self.assertFalse(StockMovement.objects.exists())

    def test_stock_movement_direct_save_is_rejected(self):
        movement = StockMovement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=5,
            idempotency_key=uuid.uuid4(),
        )

        with self.assertRaises(ValidationError):
            movement.save(force_insert=True)

        self.assertFalse(StockMovement.objects.exists())

    def test_stock_movement_bulk_create_is_rejected(self):
        movement = StockMovement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=5,
            idempotency_key=uuid.uuid4(),
        )

        with self.assertRaises(ValidationError):
            StockMovement.objects.bulk_create([movement])

        self.assertFalse(StockMovement.objects.exists())


    def test_stock_movement_orm_update_is_rejected(self):
        movement = self.create_movement()

        with self.assertRaises(ValidationError):
            movement.reason = "تغییر غیرمجاز"
            movement.save()

    def test_stock_movement_orm_delete_is_rejected(self):
        movement = self.create_movement()

        with self.assertRaises(ValidationError):
            movement.delete()

    def test_stock_movement_raw_sql_update_and_delete_are_rejected(self):
        movement = self.create_movement()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_stockmovement
                        SET reason = %s
                        WHERE id = %s
                        """,
                        ["تغییر غیرمجاز", str(movement.pk)],
                    )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        DELETE FROM inventory_stockmovement
                        WHERE id = %s
                        """,
                        [str(movement.pk)],
                    )

        self.assertTrue(
            StockMovement.objects.filter(pk=movement.pk).exists()
        )

    def test_service_records_inbound_and_outbound_movements(self):
        inbound, created = record_stock_movement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=10,
            idempotency_key=uuid.uuid4(),
            reason="ورود کالا",
        )

        self.assertTrue(created)
        self.assertEqual(inbound.quantity_delta, 10)

        outbound, created = record_stock_movement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.SALE,
            quantity_delta=-4,
            idempotency_key=uuid.uuid4(),
            reason="خروج کالا",
        )

        self.assertTrue(created)

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 6)
        self.assertEqual(balance.available_quantity, 6)

    def test_service_updates_all_stock_conditions(self):
        conditions = [
            (
                StockMovement.StockCondition.SELLABLE,
                "sellable_quantity",
            ),
            (
                StockMovement.StockCondition.QUARANTINE,
                "quarantine_quantity",
            ),
            (
                StockMovement.StockCondition.DAMAGED,
                "damaged_quantity",
            ),
        ]

        for condition, field in conditions:
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=condition,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta=5,
                idempotency_key=uuid.uuid4(),
                reason="تست وضعیت موجودی",
            )

            balance = InventoryBalance.objects.get(
                warehouse=self.warehouse,
                product_variant=self.variant,
            )
            self.assertEqual(getattr(balance, field), 5)

    def test_service_rejects_insufficient_stock_and_rolls_back(self):
        with self.assertRaises(ValidationError):
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.SALE,
                quantity_delta=-1,
                idempotency_key=uuid.uuid4(),
                reason="خروج بیشتر از موجودی",
            )

        self.assertFalse(StockMovement.objects.exists())
        self.assertFalse(
            InventoryBalance.objects.filter(
                warehouse=self.warehouse,
                product_variant=self.variant,
            ).exists()
        )

    def test_service_prevents_sellable_stock_below_reserved_quantity(self):
        balance = InventoryBalance.objects.create(
            warehouse=self.warehouse,
            product_variant=self.variant,
            sellable_quantity=10,
            reserved_quantity=8,
        )

        with self.assertRaises(ValidationError):
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.SALE,
                quantity_delta=-3,
                idempotency_key=uuid.uuid4(),
                reason="خروج موجودی رزروشده",
            )

        balance.refresh_from_db()
        self.assertEqual(balance.sellable_quantity, 10)
        self.assertEqual(balance.reserved_quantity, 8)
        self.assertFalse(StockMovement.objects.exists())

    def test_service_idempotency_prevents_duplicate_stock_change(self):
        key = uuid.uuid4()

        first, first_created = record_stock_movement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=10,
            idempotency_key=key,
            reason="ورود آزمایشی",
        )

        second, second_created = record_stock_movement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=10,
            idempotency_key=key,
            reason="ورود آزمایشی",
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(StockMovement.objects.count(), 1)

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 10)

    def test_service_rejects_reusing_idempotency_key_for_different_request(self):
        key = uuid.uuid4()

        record_stock_movement(
            warehouse=self.warehouse,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=10,
            idempotency_key=key,
            reason="ورود اول",
        )

        with self.assertRaises(ValidationError):
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta=20,
                idempotency_key=key,
                reason="ورود متفاوت",
            )

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 10)
        self.assertEqual(StockMovement.objects.count(), 1)


    def test_service_rejects_boolean_quantity_delta(self):
        for value in (True, False):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    record_stock_movement(
                        warehouse=self.warehouse,
                        product_variant=self.variant,
                        stock_condition=StockMovement.StockCondition.SELLABLE,
                        movement_type=StockMovement.MovementType.RECEIPT,
                        quantity_delta=value,
                        idempotency_key=uuid.uuid4(),
                    )

    def test_service_rejects_float_quantity_delta(self):
        with self.assertRaises(ValidationError):
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta=1.5,
                idempotency_key=uuid.uuid4(),
            )

    def test_service_rejects_string_quantity_delta(self):
        with self.assertRaises(ValidationError):
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta="5",
                idempotency_key=uuid.uuid4(),
            )

    def test_service_rejects_zero_quantity_delta(self):
        with self.assertRaises(ValidationError):
            record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta=0,
                idempotency_key=uuid.uuid4(),
            )


class StockConditionChangeTests(InventoryModelTests):
    def test_change_between_all_stock_conditions(self):
        balance = self.create_balance(
            sellable_quantity=10,
            quarantine_quantity=10,
            damaged_quantity=10,
            reserved_quantity=0,
        )

        transfers = [
            (
                StockMovement.StockCondition.SELLABLE,
                StockMovement.StockCondition.QUARANTINE,
                "sellable_quantity",
                "quarantine_quantity",
            ),
            (
                StockMovement.StockCondition.QUARANTINE,
                StockMovement.StockCondition.DAMAGED,
                "quarantine_quantity",
                "damaged_quantity",
            ),
            (
                StockMovement.StockCondition.DAMAGED,
                StockMovement.StockCondition.SELLABLE,
                "damaged_quantity",
                "sellable_quantity",
            ),
        ]

        for source, destination, source_field, destination_field in transfers:
            source_movement, destination_movement, created = (
                change_stock_condition(
                    warehouse=self.warehouse,
                    product_variant=self.variant,
                    source_condition=source,
                    destination_condition=destination,
                    quantity=2,
                    idempotency_key=uuid.uuid4(),
                    reason="تست تغییر وضعیت",
                )
            )

            self.assertTrue(created)
            self.assertEqual(source_movement.quantity_delta, -2)
            self.assertEqual(destination_movement.quantity_delta, 2)
            self.assertEqual(
                source_movement.movement_type,
                StockMovement.MovementType.STATUS_CHANGE,
            )
            self.assertEqual(
                destination_movement.movement_type,
                StockMovement.MovementType.STATUS_CHANGE,
            )

            balance.refresh_from_db()
            self.assertEqual(getattr(balance, source_field), 8)
            self.assertEqual(getattr(balance, destination_field), 12)
            self.assertEqual(balance.physical_quantity, 30)

            # مقادیر را برای انتقال بعدی به ۱۰ برمی‌گردانیم.
            setattr(balance, source_field, 10)
            setattr(balance, destination_field, 10)
            balance.save(
                update_fields=[source_field, destination_field, "updated_at"]
            )

    def test_change_rejects_insufficient_source_stock(self):
        balance = self.create_balance(
            sellable_quantity=1,
            reserved_quantity=0,
        )

        with self.assertRaises(ValidationError):
            change_stock_condition(
                warehouse=self.warehouse,
                product_variant=self.variant,
                source_condition=StockMovement.StockCondition.SELLABLE,
                destination_condition=StockMovement.StockCondition.QUARANTINE,
                quantity=2,
                idempotency_key=uuid.uuid4(),
            )

        balance.refresh_from_db()
        self.assertEqual(balance.sellable_quantity, 1)
        self.assertEqual(balance.quarantine_quantity, 3)
        self.assertFalse(StockMovement.objects.exists())

    def test_change_cannot_reduce_sellable_below_reserved(self):
        balance = self.create_balance(
            sellable_quantity=10,
            reserved_quantity=8,
        )

        with self.assertRaises(ValidationError):
            change_stock_condition(
                warehouse=self.warehouse,
                product_variant=self.variant,
                source_condition=StockMovement.StockCondition.SELLABLE,
                destination_condition=StockMovement.StockCondition.QUARANTINE,
                quantity=3,
                idempotency_key=uuid.uuid4(),
            )

        balance.refresh_from_db()
        self.assertEqual(balance.sellable_quantity, 10)
        self.assertEqual(balance.reserved_quantity, 8)
        self.assertFalse(StockMovement.objects.exists())

    def test_change_rejects_same_source_and_destination(self):
        with self.assertRaises(ValidationError):
            change_stock_condition(
                warehouse=self.warehouse,
                product_variant=self.variant,
                source_condition=StockMovement.StockCondition.SELLABLE,
                destination_condition=StockMovement.StockCondition.SELLABLE,
                quantity=1,
                idempotency_key=uuid.uuid4(),
            )

    def test_change_rejects_invalid_conditions(self):
        valid = StockMovement.StockCondition.SELLABLE

        invalid_cases = [
            ("INVALID", valid),
            (valid, "INVALID"),
        ]

        for source, destination in invalid_cases:
            with self.subTest(source=source, destination=destination):
                with self.assertRaises(ValidationError):
                    change_stock_condition(
                        warehouse=self.warehouse,
                        product_variant=self.variant,
                        source_condition=source,
                        destination_condition=destination,
                        quantity=1,
                        idempotency_key=uuid.uuid4(),
                    )

    def test_change_rejects_invalid_quantities(self):
        invalid_quantities = [True, False, 0, -1, 1.5, "2"]

        for quantity in invalid_quantities:
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValidationError):
                    change_stock_condition(
                        warehouse=self.warehouse,
                        product_variant=self.variant,
                        source_condition=StockMovement.StockCondition.SELLABLE,
                        destination_condition=StockMovement.StockCondition.QUARANTINE,
                        quantity=quantity,
                        idempotency_key=uuid.uuid4(),
                    )

    def test_change_rejects_non_uuid_idempotency_key(self):
        with self.assertRaises(ValidationError):
            change_stock_condition(
                warehouse=self.warehouse,
                product_variant=self.variant,
                source_condition=StockMovement.StockCondition.SELLABLE,
                destination_condition=StockMovement.StockCondition.QUARANTINE,
                quantity=1,
                idempotency_key="not-a-uuid",
            )

    def test_change_is_idempotent(self):
        self.create_balance()
        key = uuid.uuid4()

        first = change_stock_condition(
            warehouse=self.warehouse,
            product_variant=self.variant,
            source_condition=StockMovement.StockCondition.SELLABLE,
            destination_condition=StockMovement.StockCondition.QUARANTINE,
            quantity=2,
            idempotency_key=key,
            reason="انتقال آزمایشی",
        )

        second = change_stock_condition(
            warehouse=self.warehouse,
            product_variant=self.variant,
            source_condition=StockMovement.StockCondition.SELLABLE,
            destination_condition=StockMovement.StockCondition.QUARANTINE,
            quantity=2,
            idempotency_key=key,
            reason="انتقال آزمایشی",
        )

        self.assertTrue(first[2])
        self.assertFalse(second[2])
        self.assertEqual(first[0].pk, second[0].pk)
        self.assertEqual(first[1].pk, second[1].pk)
        self.assertEqual(StockMovement.objects.count(), 2)

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 8)
        self.assertEqual(balance.quarantine_quantity, 5)

    def test_change_rejects_reusing_key_for_different_transfer(self):
        self.create_balance()
        key = uuid.uuid4()

        change_stock_condition(
            warehouse=self.warehouse,
            product_variant=self.variant,
            source_condition=StockMovement.StockCondition.SELLABLE,
            destination_condition=StockMovement.StockCondition.QUARANTINE,
            quantity=2,
            idempotency_key=key,
            reason="انتقال اول",
        )

        with self.assertRaises(ValidationError):
            change_stock_condition(
                warehouse=self.warehouse,
                product_variant=self.variant,
                source_condition=StockMovement.StockCondition.SELLABLE,
                destination_condition=StockMovement.StockCondition.DAMAGED,
                quantity=2,
                idempotency_key=key,
                reason="انتقال متفاوت",
            )

        self.assertEqual(StockMovement.objects.count(), 2)

    def test_change_rolls_back_both_movements_if_second_fails(self):
        balance = self.create_balance()
        original_service = record_stock_movement
        call_count = 0

        def fail_on_second_call(**kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 1:
                return original_service(**kwargs)

            raise ValidationError("خطای آزمایشی در گردش دوم")

        with patch(
            "inventory.services.record_stock_movement",
            side_effect=fail_on_second_call,
        ):
            with self.assertRaises(ValidationError):
                change_stock_condition(
                    warehouse=self.warehouse,
                    product_variant=self.variant,
                    source_condition=StockMovement.StockCondition.SELLABLE,
                    destination_condition=StockMovement.StockCondition.QUARANTINE,
                    quantity=2,
                    idempotency_key=uuid.uuid4(),
                )

        balance.refresh_from_db()
        self.assertEqual(balance.sellable_quantity, 10)
        self.assertEqual(balance.quarantine_quantity, 3)
        self.assertEqual(StockMovement.objects.count(), 0)

class InventoryConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        category = Category.objects.create(
            name="دسته هم‌زمانی",
            slug="concurrency-category",
        )
        self.product, self.variant = create_product(
            product_data={
                "name": "محصول هم‌زمانی",
                "slug": "concurrency-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "CONCURRENCY-SKU-001",
            },
            categories=[category],
        )
        self.warehouse = Warehouse.objects.create(
            code="CONCURRENCY-WH",
            name="انبار تست هم‌زمانی",
            is_default=True,
        )

    def run_concurrently(self, operation):
        barrier = Barrier(2)

        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=15)
                return operation()
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(worker),
                executor.submit(worker),
            ]
            return [future.result(timeout=30) for future in futures]

    def test_concurrent_same_idempotency_key_changes_stock_once(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست به PostgreSQL نیاز دارد.")

        key = uuid.uuid4()

        def operation():
            _, created = record_stock_movement(
                warehouse=self.warehouse,
                product_variant=self.variant,
                stock_condition=StockMovement.StockCondition.SELLABLE,
                movement_type=StockMovement.MovementType.RECEIPT,
                quantity_delta=10,
                idempotency_key=key,
                reason="ورود هم‌زمان",
            )
            return created

        results = self.run_concurrently(operation)

        self.assertCountEqual(results, [True, False])

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 10)
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_concurrent_outbound_movements_cannot_oversell(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست به PostgreSQL نیاز دارد.")

        InventoryBalance.objects.create(
            warehouse=self.warehouse,
            product_variant=self.variant,
            sellable_quantity=5,
            reserved_quantity=0,
        )

        def operation():
            try:
                _, created = record_stock_movement(
                    warehouse=self.warehouse,
                    product_variant=self.variant,
                    stock_condition=StockMovement.StockCondition.SELLABLE,
                    movement_type=StockMovement.MovementType.SALE,
                    quantity_delta=-4,
                    idempotency_key=uuid.uuid4(),
                    reason="خروج هم‌زمان",
                )
                return "success" if created else "duplicate"
            except ValidationError:
                return "rejected"

        results = self.run_concurrently(operation)

        self.assertCountEqual(results, ["success", "rejected"])

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 1)
        self.assertEqual(balance.reserved_quantity, 0)
        self.assertEqual(StockMovement.objects.count(), 1)

class InventoryConditionConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        category = Category.objects.create(
            name="دسته تغییر وضعیت هم‌زمان",
            slug="condition-concurrency-category",
        )
        self.product, self.variant = create_product(
            product_data={
                "name": "محصول تغییر وضعیت هم‌زمان",
                "slug": "condition-concurrency-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "CONDITION-CONCURRENCY-001",
            },
            categories=[category],
        )
        self.warehouse = Warehouse.objects.create(
            code="CONDITION-CONCURRENCY-WH",
            name="انبار تست تغییر وضعیت",
            is_default=True,
        )
        InventoryBalance.objects.create(
            warehouse=self.warehouse,
            product_variant=self.variant,
            sellable_quantity=5,
        )

    def test_concurrent_condition_changes_cannot_overspend_source(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست به PostgreSQL نیاز دارد.")

        barrier = Barrier(2)

        def operation():
            close_old_connections()
            try:
                barrier.wait(timeout=15)
                change_stock_condition(
                    warehouse=self.warehouse,
                    product_variant=self.variant,
                    source_condition=StockMovement.StockCondition.SELLABLE,
                    destination_condition=StockMovement.StockCondition.QUARANTINE,
                    quantity=4,
                    idempotency_key=uuid.uuid4(),
                )
                return "success"
            except ValidationError:
                return "rejected"
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(operation),
                executor.submit(operation),
            ]
            results = [future.result(timeout=30) for future in futures]

        self.assertCountEqual(results, ["success", "rejected"])

        balance = InventoryBalance.objects.get(
            warehouse=self.warehouse,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 1)
        self.assertEqual(balance.quarantine_quantity, 4)
        self.assertEqual(StockMovement.objects.count(), 2)

class WarehouseTransferModelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="دسته انتقال",
            slug="transfer-category",
        )
        cls.product, cls.variant = create_product(
            product_data={
                "name": "محصول انتقال",
                "slug": "transfer-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TRANSFER-SKU-001",
            },
            categories=[cls.category],
        )

        User = get_user_model()
        cls.user = User.objects.create_user(
            phone_number="+989121234567",
        )

    def setUp(self):
        self.source = Warehouse.objects.create(
            code="TR-SOURCE",
            name="انبار مبدأ",
            is_default=True,
        )
        self.destination = Warehouse.objects.create(
            code="TR-DEST",
            name="انبار مقصد",
        )

    def create_transfer(self, **overrides):
        data = {
            "code": "TR-001",
            "source_warehouse": self.source,
            "destination_warehouse": self.destination,
            "created_by": self.user,
        }
        data.update(overrides)
        return WarehouseTransfer.objects.create(**data)

    def create_line(self, transfer=None, **overrides):
        if transfer is None:
            transfer = self.create_transfer()

        data = {
            "transfer": transfer,
            "product_variant": self.variant,
            "quantity": 10,
        }
        data.update(overrides)
        return WarehouseTransferLine.objects.create(**data)

    def create_dispatched_transfer(self, quantity=10):
        transfer = self.create_transfer()
        line = self.create_line(
            transfer=transfer,
            quantity=quantity,
        )

        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=quantity + 5,
        )

        dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        return transfer, line

    def receive_test_batch(self, transfer, line, lines):
        return receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": condition,
                    "quantity_received": quantity,
                }
                for condition, quantity in lines
            ],
        )



    def create_receipt(self, transfer=None, **overrides):
        if transfer is None:
            transfer = self.create_transfer()

        data = {
            "transfer": transfer,
            "idempotency_key": uuid.uuid4(),
            "received_by": self.user,
        }
        data.update(overrides)
        return TransferReceipt.objects.create(**data)

    def test_transfer_can_be_created_as_draft(self):
        transfer = self.create_transfer()

        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.DRAFT,
        )
        self.assertIsNone(transfer.dispatched_at)
        self.assertIsNone(transfer.closed_at)

    def test_transfer_code_is_case_insensitively_unique(self):
        self.create_transfer(code="TR-ABC")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_transfer(code="tr-abc")

    def test_transfer_source_and_destination_must_be_different(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_transfer(
                    source_warehouse=self.source,
                    destination_warehouse=self.source,
                )

    def test_transfer_line_variant_is_unique(self):
        transfer = self.create_transfer()
        self.create_line(transfer=transfer)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_line(transfer=transfer)

    def test_transfer_line_quantity_must_be_positive(self):
        transfer = self.create_transfer()

        for quantity in (0, -1):
            with self.subTest(quantity=quantity):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        self.create_line(
                            transfer=transfer,
                            quantity=quantity,
                        )

    def test_transfer_line_dispatched_quantity_must_be_zero_or_full(self):
        transfer = self.create_transfer()
        line = self.create_line(transfer=transfer, quantity=10)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                WarehouseTransferLine.objects.filter(pk=line.pk).update(
                    dispatched_quantity=5,
                )

    def test_transfer_line_can_be_dispatched_in_full(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        line.refresh_from_db()
        transfer.refresh_from_db()

        self.assertEqual(line.dispatched_quantity, 10)
        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.DISPATCHED,
        )

    def test_received_quantity_cannot_exceed_dispatched_quantity(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                WarehouseTransferLine.objects.filter(pk=line.pk).update(
                    received_quantity=11,
                )

    def test_received_plus_shortage_cannot_exceed_dispatched_quantity(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        self.receive_test_batch(
            transfer,
            line,
            [
                (StockMovement.StockCondition.SELLABLE, 7),
            ],
        )

        line.refresh_from_db()
        self.assertEqual(line.received_quantity, 7)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                WarehouseTransferLine.objects.filter(pk=line.pk).update(
                    shortage_quantity=4,
                )

    def test_transfer_line_received_and_shortage_cannot_be_negative(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        for field in ("received_quantity", "shortage_quantity"):
            with self.subTest(field=field):
                with self.assertRaises(DatabaseError):
                    with transaction.atomic():
                        WarehouseTransferLine.objects.filter(pk=line.pk).update(
                            **{field: -1},
                        )

    def test_transfer_receipt_idempotency_key_is_unique(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)
        key = uuid.uuid4()

        receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=key,
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 2,
                }
            ],
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                TransferReceipt.objects.create(
                    transfer=transfer,
                    idempotency_key=key,
                    received_by=self.user,
                )
    def test_receipt_can_have_all_three_stock_conditions(self):
        transfer, line = self.create_dispatched_transfer(quantity=20)

        receipt, created = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 15,
                },
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.QUARANTINE,
                    "quantity_received": 3,
                },
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.DAMAGED,
                    "quantity_received": 2,
                },
            ],
        )

        self.assertTrue(created)

        receipt_lines = TransferReceiptLine.objects.filter(
            receipt=receipt,
            transfer_line=line,
        )

        self.assertEqual(receipt_lines.count(), 3)
        self.assertEqual(
            sum(item.quantity_received for item in receipt_lines),
            20,
        )

    def test_receipt_line_condition_is_unique_per_transfer_line(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        receipt, _ = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 5,
                }
            ],
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                TransferReceiptLine.objects.create(
                    receipt=receipt,
                    transfer_line=line,
                    stock_condition=StockMovement.StockCondition.SELLABLE,
                    quantity_received=3,
                )

    def test_receipt_line_quantity_must_be_positive(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        receipt, _ = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 1,
                }
            ],
        )

        for quantity in (0, -1):
            with self.subTest(quantity=quantity):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        TransferReceiptLine.objects.create(
                            receipt=receipt,
                            transfer_line=line,
                            stock_condition=StockMovement.StockCondition.QUARANTINE,
                            quantity_received=quantity,
                        )

    def test_receipt_line_rejects_invalid_stock_condition(self):
        transfer, line = self.create_dispatched_transfer(quantity=10)

        receipt, _ = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 1,
                }
            ],
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                TransferReceiptLine.objects.create(
                    receipt=receipt,
                    transfer_line=line,
                    stock_condition="invalid",
                    quantity_received=1,
                )


class WarehouseTransferServiceTests(WarehouseTransferModelTests):
    def create_service_transfer(self, code="TR-SERVICE-001"):
        return create_warehouse_transfer(
            code=code,
            source_warehouse=self.source,
            destination_warehouse=self.destination,
            created_by=self.user,
        )

    def test_create_transfer_service_creates_draft(self):
        transfer = self.create_service_transfer()

        self.assertEqual(transfer.status, WarehouseTransfer.Status.DRAFT)
        self.assertEqual(transfer.created_by, self.user)

    def test_create_transfer_strips_code_whitespace(self):
        transfer = self.create_service_transfer(
            code="  TR-SERVICE-SPACE  "
        )

        self.assertEqual(transfer.code, "TR-SERVICE-SPACE")

    def test_create_transfer_rejects_same_warehouse(self):
        with self.assertRaises(ValidationError):
            create_warehouse_transfer(
                code="TR-SAME-WH",
                source_warehouse=self.source,
                destination_warehouse=self.source,
                created_by=self.user,
            )

    def test_create_transfer_rejects_inactive_warehouse(self):
        self.destination.is_active = False
        self.destination.save(update_fields=["is_active"])

        with self.assertRaises(ValidationError):
            self.create_service_transfer()

    def test_add_transfer_line_service(self):
        transfer = self.create_service_transfer()

        line = add_transfer_line(
            transfer_id=transfer.pk,
            product_variant=self.variant,
            quantity=8,
        )

        self.assertEqual(line.transfer_id, transfer.pk)
        self.assertEqual(line.quantity, 8)
        self.assertEqual(line.dispatched_quantity, 0)

    def test_add_transfer_line_rejects_invalid_quantity(self):
        transfer = self.create_service_transfer()

        for quantity in (True, False, 0, -1, 1.5, "5"):
            with self.subTest(quantity=quantity):
                with self.assertRaises(ValidationError):
                    add_transfer_line(
                        transfer_id=transfer.pk,
                        product_variant=self.variant,
                        quantity=quantity,
                    )

    def test_add_transfer_line_rejects_duplicate_variant(self):
        transfer = self.create_service_transfer()

        add_transfer_line(
            transfer_id=transfer.pk,
            product_variant=self.variant,
            quantity=5,
        )

        with self.assertRaises(ValidationError):
            add_transfer_line(
                transfer_id=transfer.pk,
                product_variant=self.variant,
                quantity=3,
            )

    def test_update_transfer_line_service(self):
        transfer = self.create_service_transfer()
        line = self.create_line(transfer=transfer, quantity=5)

        updated = update_transfer_line(
            transfer_id=transfer.pk,
            line_id=line.pk,
            quantity=12,
        )

        self.assertEqual(updated.quantity, 12)

    def test_update_transfer_line_rejects_invalid_quantity(self):
        transfer = self.create_service_transfer()
        line = self.create_line(transfer=transfer)

        with self.assertRaises(ValidationError):
            update_transfer_line(
                transfer_id=transfer.pk,
                line_id=line.pk,
                quantity=0,
            )

    def test_remove_transfer_line_service(self):
        transfer = self.create_service_transfer()
        line = self.create_line(transfer=transfer)

        remove_transfer_line(
            transfer_id=transfer.pk,
            line_id=line.pk,
        )

        self.assertFalse(
            WarehouseTransferLine.objects.filter(pk=line.pk).exists()
        )

    def test_dispatch_rejects_transfer_without_lines(self):
        transfer = self.create_service_transfer()

        with self.assertRaises(ValidationError):
            dispatch_warehouse_transfer(
                transfer_id=transfer.pk,
                actor=self.user,
            )

        transfer.refresh_from_db()
        self.assertEqual(transfer.status, WarehouseTransfer.Status.DRAFT)

    def test_dispatch_moves_stock_and_updates_transfer(self):
        transfer = self.create_service_transfer()
        line = self.create_line(
            transfer=transfer,
            quantity=6,
        )

        balance = InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
            reserved_quantity=2,
        )

        dispatched, created = dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        self.assertTrue(created)
        self.assertEqual(
            dispatched.status,
            WarehouseTransfer.Status.DISPATCHED,
        )
        self.assertIsNotNone(dispatched.dispatched_at)

        line.refresh_from_db()
        balance.refresh_from_db()

        self.assertEqual(line.dispatched_quantity, 6)
        self.assertEqual(balance.sellable_quantity, 4)
        self.assertEqual(balance.reserved_quantity, 2)
        self.assertEqual(balance.available_quantity, 2)

        movement = StockMovement.objects.get(
            movement_type=StockMovement.MovementType.TRANSFER_OUT,
        )
        self.assertEqual(movement.quantity_delta, -6)
        self.assertEqual(movement.actor, self.user)
        self.assertEqual(movement.warehouse, self.source)

    def test_dispatch_rejects_insufficient_available_stock(self):
        transfer = self.create_service_transfer()
        line = self.create_line(
            transfer=transfer,
            quantity=3,
        )

        balance = InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
            reserved_quantity=8,
        )

        with self.assertRaises(ValidationError):
            dispatch_warehouse_transfer(
                transfer_id=transfer.pk,
                actor=self.user,
            )

        transfer.refresh_from_db()
        line.refresh_from_db()
        balance.refresh_from_db()

        self.assertEqual(transfer.status, WarehouseTransfer.Status.DRAFT)
        self.assertEqual(line.dispatched_quantity, 0)
        self.assertEqual(balance.sellable_quantity, 10)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_dispatch_rolls_back_all_lines_if_one_is_insufficient(self):
        transfer = self.create_service_transfer()

        first_line = self.create_line(
            transfer=transfer,
            quantity=5,
        )

        second_product, second_variant = create_product(
            product_data={
                "name": "محصول دوم انتقال",
                "slug": "transfer-product-second",
                "base_price_toman": 120000,
            },
            first_variant_data={
                "sku": "TRANSFER-SKU-002",
            },
            categories=[self.category],
        )

        second_line = WarehouseTransferLine.objects.create(
            transfer=transfer,
            product_variant=second_variant,
            quantity=3,
        )

        first_balance = InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
        )

        second_balance = InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=second_variant,
            sellable_quantity=2,
        )

        with self.assertRaises(ValidationError):
            dispatch_warehouse_transfer(
                transfer_id=transfer.pk,
                actor=self.user,
            )

        transfer.refresh_from_db()
        first_line.refresh_from_db()
        second_line.refresh_from_db()
        first_balance.refresh_from_db()
        second_balance.refresh_from_db()

        self.assertEqual(transfer.status, WarehouseTransfer.Status.DRAFT)
        self.assertEqual(first_line.dispatched_quantity, 0)
        self.assertEqual(second_line.dispatched_quantity, 0)
        self.assertEqual(first_balance.sellable_quantity, 10)
        self.assertEqual(second_balance.sellable_quantity, 2)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_dispatch_is_idempotent(self):
        transfer = self.create_service_transfer()
        self.create_line(transfer=transfer, quantity=4)

        balance = InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
        )

        first_transfer, first_created = dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        second_transfer, second_created = dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first_transfer.pk, second_transfer.pk)

        balance.refresh_from_db()
        self.assertEqual(balance.sellable_quantity, 6)
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_dispatch_is_idempotent_with_different_actor(self):
        User = get_user_model()
        another_user = User.objects.create_user(
            phone_number="+989121234568",
        )

        transfer = self.create_service_transfer()
        self.create_line(transfer=transfer, quantity=4)

        balance = InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
        )

        first_transfer, first_created = dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        second_transfer, second_created = dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=another_user,
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first_transfer.pk, second_transfer.pk)

        balance.refresh_from_db()
        self.assertEqual(balance.sellable_quantity, 6)

        movements = StockMovement.objects.filter(
            movement_type=StockMovement.MovementType.TRANSFER_OUT,
        )
        self.assertEqual(movements.count(), 1)
        self.assertEqual(movements.first().actor, self.user)

    def test_transfer_lines_cannot_be_changed_after_dispatch(self):
        transfer = self.create_service_transfer()
        line = self.create_line(transfer=transfer)

        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
        )

        dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        with self.assertRaises(ValidationError):
            add_transfer_line(
                transfer_id=transfer.pk,
                product_variant=self.variant,
                quantity=2,
            )

        with self.assertRaises(ValidationError):
            update_transfer_line(
                transfer_id=transfer.pk,
                line_id=line.pk,
                quantity=2,
            )

        with self.assertRaises(ValidationError):
            remove_transfer_line(
                transfer_id=transfer.pk,
                line_id=line.pk,
            )
    def prepare_dispatched_transfer(self, quantity=10):
        transfer = self.create_service_transfer()
        line = self.create_line(
            transfer=transfer,
            quantity=quantity,
        )

        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=quantity + 5,
        )

        dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        return transfer, line

    def test_receive_transfer_batch_adds_stock_to_destination(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)

        receipt, created = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 6,
                }
            ],
        )

        self.assertTrue(created)
        self.assertEqual(receipt.transfer_id, transfer.pk)

        line.refresh_from_db()
        transfer.refresh_from_db()

        balance = InventoryBalance.objects.get(
            warehouse=self.destination,
            product_variant=self.variant,
        )

        self.assertEqual(line.received_quantity, 6)
        self.assertEqual(balance.sellable_quantity, 6)
        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.PARTIALLY_RECEIVED,
        )

        movement = StockMovement.objects.get(
            movement_type=StockMovement.MovementType.TRANSFER_IN,
        )
        self.assertEqual(movement.quantity_delta, 6)
        self.assertEqual(movement.actor, self.user)
        self.assertEqual(movement.warehouse, self.destination)

    def test_receive_transfer_in_multiple_batches_and_conditions(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)

        first_key = uuid.uuid4()
        second_key = uuid.uuid4()

        first_receipt, first_created = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=first_key,
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 4,
                }
            ],
        )

        second_receipt, second_created = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=second_key,
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.DAMAGED,
                    "quantity_received": 6,
                }
            ],
        )

        self.assertTrue(first_created)
        self.assertTrue(second_created)
        self.assertNotEqual(first_receipt.pk, second_receipt.pk)

        line.refresh_from_db()
        transfer.refresh_from_db()

        sellable_balance = InventoryBalance.objects.get(
            warehouse=self.destination,
            product_variant=self.variant,
        )

        self.assertEqual(line.received_quantity, 10)
        self.assertEqual(sellable_balance.sellable_quantity, 4)
        self.assertEqual(sellable_balance.damaged_quantity, 6)
        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.RECEIVED,
        )

    def test_receive_transfer_batch_is_idempotent(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        key = uuid.uuid4()

        payload = [
            {
                "transfer_line_id": line.pk,
                "stock_condition": StockMovement.StockCondition.SELLABLE,
                "quantity_received": 5,
            }
        ]

        first_receipt, first_created = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=key,
            received_by=self.user,
            lines=payload,
        )

        second_receipt, second_created = receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=key,
            received_by=self.user,
            lines=payload,
        )

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first_receipt.pk, second_receipt.pk)

        line.refresh_from_db()
        balance = InventoryBalance.objects.get(
            warehouse=self.destination,
            product_variant=self.variant,
        )

        self.assertEqual(line.received_quantity, 5)
        self.assertEqual(balance.sellable_quantity, 5)
        self.assertEqual(
            StockMovement.objects.filter(
                movement_type=StockMovement.MovementType.TRANSFER_IN,
            ).count(),
            1,
        )

    def test_receive_transfer_rejects_quantity_above_remaining(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)

        with self.assertRaises(ValidationError):
            receive_transfer_batch(
                transfer_id=transfer.pk,
                idempotency_key=uuid.uuid4(),
                received_by=self.user,
                lines=[
                    {
                        "transfer_line_id": line.pk,
                        "stock_condition": StockMovement.StockCondition.SELLABLE,
                        "quantity_received": 11,
                    }
                ],
            )

        line.refresh_from_db()
        self.assertEqual(line.received_quantity, 0)
        self.assertEqual(TransferReceipt.objects.count(), 0)
        self.assertEqual(
            StockMovement.objects.filter(
                movement_type=StockMovement.MovementType.TRANSFER_IN,
            ).count(),
            0,
        )

    def test_receive_transfer_rejects_receipt_after_transfer_completed(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=5)

        receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 5,
                }
            ],
        )

        with self.assertRaises(ValidationError):
            receive_transfer_batch(
                transfer_id=transfer.pk,
                idempotency_key=uuid.uuid4(),
                received_by=self.user,
                lines=[
                    {
                        "transfer_line_id": line.pk,
                        "stock_condition": StockMovement.StockCondition.SELLABLE,
                        "quantity_received": 1,
                    }
                ],
            )

        self.assertEqual(TransferReceipt.objects.count(), 1)

    def test_receive_transfer_rejects_reused_key_with_different_payload(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        key = uuid.uuid4()

        receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=key,
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": 4,
                }
            ],
        )

        with self.assertRaises(ValidationError):
            receive_transfer_batch(
                transfer_id=transfer.pk,
                idempotency_key=key,
                received_by=self.user,
                lines=[
                    {
                        "transfer_line_id": line.pk,
                        "stock_condition": StockMovement.StockCondition.SELLABLE,
                        "quantity_received": 5,
                    }
                ],
            )

        line.refresh_from_db()
        self.assertEqual(line.received_quantity, 4)
        self.assertEqual(TransferReceipt.objects.count(), 1)

    def test_receive_transfer_rejects_line_from_another_transfer(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)

        another_transfer = self.create_transfer(code="TR-OTHER-001")
        another_line = self.create_line(
            transfer=another_transfer,
            quantity=5,
        )

        with self.assertRaises(ValidationError):
            receive_transfer_batch(
                transfer_id=transfer.pk,
                idempotency_key=uuid.uuid4(),
                received_by=self.user,
                lines=[
                    {
                        "transfer_line_id": another_line.pk,
                        "stock_condition": StockMovement.StockCondition.SELLABLE,
                        "quantity_received": 1,
                    }
                ],
            )

        self.assertEqual(TransferReceipt.objects.count(), 0)
        self.assertEqual(
            StockMovement.objects.filter(
                movement_type=StockMovement.MovementType.TRANSFER_IN,
            ).count(),
            0,
        )

    def test_receive_transfer_rejects_duplicate_line_condition(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)

        with self.assertRaises(ValidationError):
            receive_transfer_batch(
                transfer_id=transfer.pk,
                idempotency_key=uuid.uuid4(),
                received_by=self.user,
                lines=[
                    {
                        "transfer_line_id": line.pk,
                        "stock_condition": StockMovement.StockCondition.SELLABLE,
                        "quantity_received": 2,
                    },
                    {
                        "transfer_line_id": line.pk,
                        "stock_condition": StockMovement.StockCondition.SELLABLE,
                        "quantity_received": 3,
                    },
                ],
            )

        line.refresh_from_db()
        self.assertEqual(line.received_quantity, 0)
        self.assertEqual(TransferReceipt.objects.count(), 0)

class WarehouseTransferDispatchConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        category = Category.objects.create(
            name="دسته هم‌زمانی انتقال",
            slug="transfer-concurrency-category",
        )

        self.product, self.variant = create_product(
            product_data={
                "name": "محصول هم‌زمانی انتقال",
                "slug": "transfer-concurrency-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TRANSFER-CONCURRENCY-001",
            },
            categories=[category],
        )

        User = get_user_model()
        self.user = User.objects.create_user(
            phone_number="+989121234568",
        )

        self.source = Warehouse.objects.create(
            code="TR-CONC-SOURCE",
            name="انبار مبدأ هم‌زمانی",
            is_default=True,
        )

        self.destination = Warehouse.objects.create(
            code="TR-CONC-DEST",
            name="انبار مقصد هم‌زمانی",
        )

        self.transfer = WarehouseTransfer.objects.create(
            code="TR-CONC-001",
            source_warehouse=self.source,
            destination_warehouse=self.destination,
            created_by=self.user,
        )

        WarehouseTransferLine.objects.create(
            transfer=self.transfer,
            product_variant=self.variant,
            quantity=4,
        )

        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
        )

    def test_concurrent_dispatch_executes_only_once(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست به PostgreSQL نیاز دارد.")

        barrier = Barrier(2)

        def operation():
            close_old_connections()
            try:
                barrier.wait(timeout=15)

                _, created = dispatch_warehouse_transfer(
                    transfer_id=self.transfer.pk,
                    actor=self.user,
                )
                return created
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(operation),
                executor.submit(operation),
            ]
            results = [future.result(timeout=30) for future in futures]

        self.assertCountEqual(results, [True, False])

        balance = InventoryBalance.objects.get(
            warehouse=self.source,
            product_variant=self.variant,
        )

        self.assertEqual(balance.sellable_quantity, 6)
        self.assertEqual(
            StockMovement.objects.filter(
                movement_type=StockMovement.MovementType.TRANSFER_OUT,
            ).count(),
            1,
        )

class WarehouseTransferReceiveConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        category = Category.objects.create(
            name="دسته هم‌زمانی دریافت",
            slug="transfer-receive-concurrency-category",
        )

        self.product, self.variant = create_product(
            product_data={
                "name": "محصول هم‌زمانی دریافت",
                "slug": "transfer-receive-concurrency-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TRANSFER-RECEIVE-CONC-001",
            },
            categories=[category],
        )

        User = get_user_model()
        self.user = User.objects.create_user(
            phone_number="+989121234569",
        )

        self.source = Warehouse.objects.create(
            code="TR-REC-CONC-SOURCE",
            name="انبار مبدأ دریافت هم‌زمانی",
            is_default=True,
        )

        self.destination = Warehouse.objects.create(
            code="TR-REC-CONC-DEST",
            name="انبار مقصد دریافت هم‌زمانی",
        )

        self.transfer = WarehouseTransfer.objects.create(
            code="TR-REC-CONC-001",
            source_warehouse=self.source,
            destination_warehouse=self.destination,
            created_by=self.user,
        )

        self.line = WarehouseTransferLine.objects.create(
            transfer=self.transfer,
            product_variant=self.variant,
            quantity=10,
        )

        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=10,
        )

        dispatch_warehouse_transfer(
            transfer_id=self.transfer.pk,
            actor=self.user,
        )

    def test_concurrent_receipts_cannot_exceed_dispatched_quantity(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست به PostgreSQL نیاز دارد.")

        barrier = Barrier(2)

        def operation():
            close_old_connections()
            try:
                barrier.wait(timeout=15)

                try:
                    _, created = receive_transfer_batch(
                        transfer_id=self.transfer.pk,
                        idempotency_key=uuid.uuid4(),
                        received_by=self.user,
                        lines=[
                            {
                                "transfer_line_id": self.line.pk,
                                "stock_condition": (
                                    StockMovement.StockCondition.SELLABLE
                                ),
                                "quantity_received": 7,
                            }
                        ],
                    )
                    return created
                except ValidationError:
                    return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(operation),
                executor.submit(operation),
            ]
            results = [future.result(timeout=30) for future in futures]

        self.assertCountEqual(results, [True, False])

        self.line.refresh_from_db()

        balance = InventoryBalance.objects.get(
            warehouse=self.destination,
            product_variant=self.variant,
        )

        self.assertEqual(self.line.received_quantity, 7)
        self.assertEqual(balance.sellable_quantity, 7)
        self.assertEqual(
            TransferReceipt.objects.filter(
                transfer=self.transfer,
            ).count(),
            1,
        )
        self.assertEqual(
            StockMovement.objects.filter(
                movement_type=StockMovement.MovementType.TRANSFER_IN,
            ).count(),
            1,
        )


class WarehouseTransferShortageServiceTests(WarehouseTransferServiceTests):

    def grant_shortage_permission(self):
        permission = Permission.objects.get(
            content_type__app_label="inventory",
            codename="close_warehousetransfer_shortage",
        )
        self.user.user_permissions.add(permission)

    def receive_quantity(self, transfer, line, quantity):
        return receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": (
                        StockMovement.StockCondition.SELLABLE
                    ),
                    "quantity_received": quantity,
                }
            ],
        )

    def test_user_without_permission_cannot_close_shortage(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        self.receive_quantity(transfer, line, 6)

        with self.assertRaises(ValidationError):
            close_transfer_shortage(
                transfer_id=transfer.pk,
                actor=self.user,
            )

        transfer.refresh_from_db()
        line.refresh_from_db()

        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.PARTIALLY_RECEIVED,
        )
        self.assertEqual(line.shortage_quantity, 0)
        self.assertIsNone(transfer.closed_by_id)

    def test_authorized_user_closes_remaining_shortage(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        self.receive_quantity(transfer, line, 6)
        self.grant_shortage_permission()

        result, closed = close_transfer_shortage(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        transfer.refresh_from_db()
        line.refresh_from_db()

        self.assertTrue(closed)
        self.assertEqual(result.pk, transfer.pk)
        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.CLOSED_SHORTAGE,
        )
        self.assertEqual(line.received_quantity, 6)
        self.assertEqual(line.shortage_quantity, 4)
        self.assertEqual(transfer.closed_by_id, self.user.pk)
        self.assertIsNotNone(transfer.closed_at)

    def test_closing_shortage_is_idempotent(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        self.receive_quantity(transfer, line, 6)
        self.grant_shortage_permission()

        _, first_closed = close_transfer_shortage(
            transfer_id=transfer.pk,
            actor=self.user,
        )
        _, second_closed = close_transfer_shortage(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        line.refresh_from_db()

        self.assertTrue(first_closed)
        self.assertFalse(second_closed)
        self.assertEqual(line.shortage_quantity, 4)

    def test_cannot_close_transfer_without_shortage(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        self.receive_quantity(transfer, line, 10)
        self.grant_shortage_permission()

        with self.assertRaises(ValidationError):
            close_transfer_shortage(
                transfer_id=transfer.pk,
                actor=self.user,
            )

        transfer.refresh_from_db()
        self.assertEqual(
            transfer.status,
            WarehouseTransfer.Status.RECEIVED,
        )

    def test_cannot_receive_after_shortage_is_closed(self):
        transfer, line = self.prepare_dispatched_transfer(quantity=10)
        self.receive_quantity(transfer, line, 6)
        self.grant_shortage_permission()

        close_transfer_shortage(
            transfer_id=transfer.pk,
            actor=self.user,
        )

        with self.assertRaises(ValidationError):
            self.receive_quantity(transfer, line, 1)

        line.refresh_from_db()
        self.assertEqual(line.received_quantity, 6)
        self.assertEqual(line.shortage_quantity, 4)


class WarehouseTransferDatabaseTriggerTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست‌ها به PostgreSQL نیاز دارند.")

        category = Category.objects.create(
            name="دسته تست Trigger انتقال",
            slug="transfer-trigger-category",
        )
        self.product, self.variant = create_product(
            product_data={
                "name": "محصول تست Trigger انتقال",
                "slug": "transfer-trigger-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TRANSFER-TRIGGER-001",
            },
            categories=[category],
        )

        User = get_user_model()
        self.user = User.objects.create_user(
            phone_number="+989121234567",
        )

        self.source = Warehouse.objects.create(
            code="TRIGGER-SOURCE",
            name="انبار مبدأ Trigger",
            is_default=True,
        )
        self.destination = Warehouse.objects.create(
            code="TRIGGER-DEST",
            name="انبار مقصد Trigger",
        )

    def create_dispatched_transfer(self, quantity=10):
        transfer = create_warehouse_transfer(
            code=f"TR-{uuid.uuid4().hex[:12]}",
            source_warehouse=self.source,
            destination_warehouse=self.destination,
            created_by=self.user,
        )
        line = WarehouseTransferLine.objects.create(
            transfer=transfer,
            product_variant=self.variant,
            quantity=quantity,
        )
        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=quantity + 5,
        )
        dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )
        transfer.refresh_from_db()
        line.refresh_from_db()
        return transfer, line

    def receive(self, transfer, line, quantity, key=None):
        return receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=key or uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": quantity,
                }
            ],
        )

    def test_sent_transfer_cannot_be_deleted_by_raw_sql(self):
        transfer, _ = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_warehousetransfer WHERE id = %s",
                        [transfer.pk],
                    )

        self.assertTrue(
            WarehouseTransfer.objects.filter(pk=transfer.pk).exists()
        )

    def test_sent_transfer_identity_cannot_be_changed_by_raw_sql(self):
        transfer, _ = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_warehousetransfer
                        SET notes = %s
                        WHERE id = %s
                        """,
                        ["تغییر غیرمجاز", transfer.pk],
                    )

        transfer.refresh_from_db()
        self.assertNotEqual(transfer.notes, "تغییر غیرمجاز")

    def test_sent_transfer_line_cannot_be_deleted_by_raw_sql(self):
        transfer, line = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_warehousetransferline WHERE id = %s",
                        [line.pk],
                    )

        self.assertTrue(
            WarehouseTransferLine.objects.filter(pk=line.pk).exists()
        )

    def test_sent_transfer_line_quantity_cannot_be_changed_by_raw_sql(self):
        transfer, line = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_warehousetransferline
                        SET quantity = %s
                        WHERE id = %s
                        """,
                        [line.quantity + 1, line.pk],
                    )

        line.refresh_from_db()
        self.assertEqual(line.quantity, 10)

    def test_receipt_cannot_be_updated_or_deleted_by_raw_sql(self):
        transfer, line = self.create_dispatched_transfer()
        receipt, _ = self.receive(transfer, line, 5)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_transferreceipt
                        SET notes = %s
                        WHERE id = %s
                        """,
                        ["تغییر غیرمجاز", receipt.pk],
                    )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_transferreceipt WHERE id = %s",
                        [receipt.pk],
                    )

        self.assertTrue(
            TransferReceipt.objects.filter(pk=receipt.pk).exists()
        )

    def test_receipt_line_cannot_be_updated_or_deleted_by_raw_sql(self):
        transfer, line = self.create_dispatched_transfer()
        receipt, _ = self.receive(transfer, line, 5)
        receipt_line = receipt.lines.get()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_transferreceiptline
                        SET quantity_received = %s
                        WHERE id = %s
                        """,
                        [4, receipt_line.pk],
                    )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_transferreceiptline WHERE id = %s",
                        [receipt_line.pk],
                    )

        self.assertTrue(
            TransferReceiptLine.objects.filter(
                pk=receipt_line.pk
            ).exists()
        )

    def test_receipt_line_cannot_reference_another_transfer(self):
        transfer_a, line_a = self.create_dispatched_transfer()
        transfer_b, line_b = self.create_dispatched_transfer()

        receipt, _ = self.receive(transfer_a, line_a, 2)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO inventory_transferreceiptline
                            (receipt_id, transfer_line_id,
                             stock_condition, quantity_received)
                        VALUES (%s, %s, %s, %s)
                        """,
                        [
                            receipt.pk,
                            line_b.pk,
                            StockMovement.StockCondition.SELLABLE,
                            1,
                        ],
                    )

    def test_empty_receipt_is_rejected_at_transaction_commit(self):
        transfer, _ = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO inventory_transferreceipt
                            (id, transfer_id, idempotency_key,
                             received_by_id, received_at, notes)
                        VALUES (%s, %s, %s, %s, NOW(), %s)
                        """,
                        [
                            uuid.uuid4(),
                            transfer.pk,
                            uuid.uuid4(),
                            self.user.pk,
                            "",
                        ],
                    )

    def test_received_quantity_must_match_receipt_history(self):
        transfer, line = self.create_dispatched_transfer()
        self.receive(transfer, line, 5)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_warehousetransferline
                        SET received_quantity = %s
                        WHERE id = %s
                        """,
                        [4, line.pk],
                    )

    def test_same_receipt_key_can_be_retried_after_transfer_received(self):
        transfer, line = self.create_dispatched_transfer(
            quantity=5,
        )
        key = uuid.uuid4()

        receipt, created = self.receive(
            transfer,
            line,
            5,
            key=key,
        )

        self.assertTrue(created)

        retry, retry_created = self.receive(
            transfer,
            line,
            5,
            key=key,
        )

        self.assertFalse(retry_created)
        self.assertEqual(retry.pk, receipt.pk)
        self.assertEqual(
            TransferReceipt.objects.filter(transfer=transfer).count(),
            1,
        )


class WarehouseTransferDatabaseTriggerTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        if connection.vendor != "postgresql":
            self.skipTest("این تست‌ها به PostgreSQL نیاز دارند.")

        category = Category.objects.create(
            name="دسته تست Trigger انتقال",
            slug="transfer-trigger-category",
        )
        self.product, self.variant = create_product(
            product_data={
                "name": "محصول تست Trigger انتقال",
                "slug": "transfer-trigger-product",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TRANSFER-TRIGGER-001",
            },
            categories=[category],
        )

        User = get_user_model()
        self.user = User.objects.create_user(
            phone_number="+989121234567",
        )

        self.source = Warehouse.objects.create(
            code="TRIGGER-SOURCE",
            name="انبار مبدأ Trigger",
            is_default=True,
        )
        self.destination = Warehouse.objects.create(
            code="TRIGGER-DEST",
            name="انبار مقصد Trigger",
        )

    def create_dispatched_transfer(self, quantity=10, variant=None):
        variant = variant or self.variant

        transfer = create_warehouse_transfer(
            code=f"TR-{uuid.uuid4().hex[:12]}",
            source_warehouse=self.source,
            destination_warehouse=self.destination,
            created_by=self.user,
        )
        line = WarehouseTransferLine.objects.create(
            transfer=transfer,
            product_variant=variant,
            quantity=quantity,
        )
        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=variant,
            sellable_quantity=quantity + 5,
        )
        dispatch_warehouse_transfer(
            transfer_id=transfer.pk,
            actor=self.user,
        )
        transfer.refresh_from_db()
        line.refresh_from_db()
        return transfer, line

    def receive(self, transfer, line, quantity, key=None):
        return receive_transfer_batch(
            transfer_id=transfer.pk,
            idempotency_key=key or uuid.uuid4(),
            received_by=self.user,
            lines=[
                {
                    "transfer_line_id": line.pk,
                    "stock_condition": StockMovement.StockCondition.SELLABLE,
                    "quantity_received": quantity,
                }
            ],
        )

    def test_sent_transfer_cannot_be_deleted_by_raw_sql(self):
        transfer, _ = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_warehousetransfer WHERE id = %s",
                        [transfer.pk],
                    )

        self.assertTrue(
            WarehouseTransfer.objects.filter(pk=transfer.pk).exists()
        )

    def test_sent_transfer_identity_cannot_be_changed_by_raw_sql(self):
        transfer, _ = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_warehousetransfer
                        SET notes = %s
                        WHERE id = %s
                        """,
                        ["تغییر غیرمجاز", transfer.pk],
                    )

        transfer.refresh_from_db()
        self.assertNotEqual(transfer.notes, "تغییر غیرمجاز")

    def test_sent_transfer_line_cannot_be_deleted_by_raw_sql(self):
        _, line = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_warehousetransferline WHERE id = %s",
                        [line.pk],
                    )

        self.assertTrue(
            WarehouseTransferLine.objects.filter(pk=line.pk).exists()
        )

    def test_sent_transfer_line_quantity_cannot_be_changed_by_raw_sql(self):
        _, line = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_warehousetransferline
                        SET quantity = %s
                        WHERE id = %s
                        """,
                        [line.quantity + 1, line.pk],
                    )

        line.refresh_from_db()
        self.assertEqual(line.quantity, 10)

    def test_receipt_cannot_be_updated_or_deleted_by_raw_sql(self):
        transfer, line = self.create_dispatched_transfer()
        receipt, _ = self.receive(transfer, line, 5)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_transferreceipt
                        SET notes = %s
                        WHERE id = %s
                        """,
                        ["تغییر غیرمجاز", receipt.pk],
                    )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_transferreceipt WHERE id = %s",
                        [receipt.pk],
                    )

        self.assertTrue(
            TransferReceipt.objects.filter(pk=receipt.pk).exists()
        )

    def test_receipt_line_cannot_be_updated_or_deleted_by_raw_sql(self):
        transfer, line = self.create_dispatched_transfer()
        receipt, _ = self.receive(transfer, line, 5)
        receipt_line = receipt.lines.get()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_transferreceiptline
                        SET quantity_received = %s
                        WHERE id = %s
                        """,
                        [4, receipt_line.pk],
                    )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM inventory_transferreceiptline WHERE id = %s",
                        [receipt_line.pk],
                    )

        self.assertTrue(
            TransferReceiptLine.objects.filter(
                pk=receipt_line.pk
            ).exists()
        )

    def test_receipt_line_cannot_reference_another_transfer(self):
        other_category = Category.objects.create(
            name="دسته محصول دوم",
            slug="transfer-trigger-category-2",
        )
        _, other_variant = create_product(
            product_data={
                "name": "محصول دوم",
                "slug": "transfer-trigger-product-2",
                "base_price_toman": 100000,
            },
            first_variant_data={
                "sku": "TRANSFER-TRIGGER-002",
            },
            categories=[other_category],
        )

        transfer_a, line_a = self.create_dispatched_transfer()
        _, line_b = self.create_dispatched_transfer(
            variant=other_variant,
        )
        receipt, _ = self.receive(transfer_a, line_a, 2)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO inventory_transferreceiptline
                            (id, receipt_id, transfer_line_id,
                             stock_condition, quantity_received)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        [
                            uuid.uuid4(),
                            receipt.pk,
                            line_b.pk,
                            StockMovement.StockCondition.SELLABLE,
                            1,
                        ],
                    )

    def test_empty_receipt_is_rejected_at_transaction_commit(self):
        transfer, _ = self.create_dispatched_transfer()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO inventory_transferreceipt
                            (id, transfer_id, idempotency_key,
                             received_by_id, received_at, notes)
                        VALUES (%s, %s, %s, %s, NOW(), %s)
                        """,
                        [
                            uuid.uuid4(),
                            transfer.pk,
                            uuid.uuid4(),
                            self.user.pk,
                            "",
                        ],
                    )

    def test_received_quantity_must_match_receipt_history(self):
        transfer, line = self.create_dispatched_transfer()
        self.receive(transfer, line, 5)

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        UPDATE inventory_warehousetransferline
                        SET received_quantity = %s
                        WHERE id = %s
                        """,
                        [6, line.pk],
                    )

    def test_same_receipt_key_can_be_retried_after_transfer_received(self):
        transfer, line = self.create_dispatched_transfer(quantity=5)
        key = uuid.uuid4()

        receipt, created = self.receive(
            transfer,
            line,
            5,
            key=key,
        )
        self.assertTrue(created)

        retry, retry_created = self.receive(
            transfer,
            line,
            5,
            key=key,
        )

        self.assertFalse(retry_created)
        self.assertEqual(retry.pk, receipt.pk)
        self.assertEqual(
            TransferReceipt.objects.filter(transfer=transfer).count(),
            1,
        )
