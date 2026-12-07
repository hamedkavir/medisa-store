from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import TestCase
from django.db.models.deletion import ProtectedError
import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections
from django.test import TransactionTestCase
from unittest.mock import patch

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