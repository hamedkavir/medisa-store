import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APITestCase

from catalog.models import Category, create_product
from inventory.models import (
    InventoryBalance,
    StockMovement,
    Warehouse,
    WarehouseTransfer,
    WarehouseTransferLine,
)
from inventory.services import record_stock_movement


class InventoryAdminAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(
            name="دسته انبار",
            slug="inventory-admin-category",
        )
        cls.product, cls.variant = create_product(
            product_data={
                "name": "محصول انبار",
                "slug": "inventory-admin-product",
                "base_price_toman": 120000,
            },
            first_variant_data={"sku": "INV-ADMIN-001"},
            categories=[cls.category],
        )
        User = get_user_model()
        cls.customer = User.objects.create_user(
            phone_number="+989121111111",
        )
        cls.inactive_staff = User.objects.create_user(
            phone_number="+989121111112",
        )
        cls.inactive_staff.is_staff = True
        cls.inactive_staff.is_active = False
        cls.inactive_staff.save(update_fields=("is_staff", "is_active"))
        cls.staff = User.objects.create_user(
            phone_number="+989121111113",
        )
        cls.staff.is_staff = True
        cls.staff.save(update_fields=("is_staff",))

        cls.source = Warehouse.objects.create(
            code="API-SOURCE",
            name="انبار مبدأ API",
            is_default=True,
        )
        cls.destination = Warehouse.objects.create(
            code="API-DEST",
            name="انبار مقصد API",
        )

    def grant(self, user, *codenames):
        for codename in codenames:
            permission = Permission.objects.get(
                content_type__app_label="inventory",
                codename=codename,
            )
            user.user_permissions.add(permission)
        self.clear_permission_cache(user)

    def clear_permission_cache(self, user):
        for cache_name in (
            "_perm_cache",
            "_user_perm_cache",
            "_group_perm_cache",
        ):
            if hasattr(user, cache_name):
                delattr(user, cache_name)

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_anonymous_customer_inactive_and_unprivileged_staff_are_denied(self):
        url = "/api/v1/admin/inventory/warehouses/"
        self.assertEqual(self.client.get(url).status_code, 403)

        self.authenticate(self.customer)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.authenticate(self.inactive_staff)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.authenticate(self.staff)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_staff_with_unrelated_permission_is_denied(self):
        self.grant(self.staff, "view_inventorybalance")
        self.authenticate(self.staff)
        response = self.client.get("/api/v1/admin/inventory/warehouses/")
        self.assertEqual(response.status_code, 403)

    def test_direct_and_group_permissions_are_honored(self):
        self.grant(self.staff, "view_warehouse")
        self.authenticate(self.staff)
        response = self.client.get("/api/v1/admin/inventory/warehouses/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 2)

        group = Group.objects.create(name="inventory-readers")
        group.permissions.add(
            Permission.objects.get(
                content_type__app_label="inventory",
                codename="view_inventorybalance",
            )
        )
        self.staff.groups.add(group)
        self.clear_permission_cache(self.staff)
        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=8,
        )
        response = self.client.get("/api/v1/admin/inventory/balances/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["available_quantity"], 8)

    def test_superuser_uses_django_permission_semantics(self):
        User = get_user_model()
        root = User.objects.create_superuser(
            phone_number="+989121111114",
            password="Test-Only-Strong-Password-123!",
        )
        self.authenticate(root)
        response = self.client.get("/api/v1/admin/inventory/warehouses/")
        self.assertEqual(response.status_code, 200)

    def test_warehouse_create_requires_add_permission_and_validates_default(self):
        self.authenticate(self.staff)
        url = "/api/v1/admin/inventory/warehouses/"
        payload = {
            "code": "API-NEW",
            "name": "انبار جدید",
            "is_active": True,
            "is_default": False,
        }
        self.assertEqual(self.client.post(url, payload).status_code, 403)

        self.grant(self.staff, "add_warehouse")
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            Warehouse.objects.filter(code="API-NEW").exists()
        )

        invalid = {
            "code": "API-INACTIVE-DEFAULT",
            "name": "انبار نامعتبر",
            "is_active": False,
            "is_default": True,
        }
        response = self.client.post(url, invalid, format="json")
        self.assertEqual(response.status_code, 400)

    def test_inventory_balance_and_movement_apis_are_read_only(self):
        InventoryBalance.objects.create(
            warehouse=self.source,
            product_variant=self.variant,
            sellable_quantity=9,
        )
        self.grant(self.staff, "view_inventorybalance")
        self.grant(self.staff, "view_stockmovement")
        self.authenticate(self.staff)

        response = self.client.get("/api/v1/admin/inventory/balances/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["sellable_quantity"], 9)

        response = self.client.get("/api/v1/admin/inventory/movements/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

        response = self.client.patch(
            "/api/v1/admin/inventory/balances/",
            {"sellable_quantity": 500},
            format="json",
        )
        self.assertEqual(response.status_code, 405)

    def test_record_movement_requires_exact_permission_and_updates_balance(self):
        self.authenticate(self.staff)
        url = "/api/v1/admin/inventory/movements/record/"
        payload = {
            "warehouse": str(self.source.pk),
            "product_variant": str(self.variant.pk),
            "stock_condition": StockMovement.StockCondition.SELLABLE,
            "movement_type": StockMovement.MovementType.RECEIPT,
            "quantity_delta": 12,
            "idempotency_key": str(uuid.uuid4()),
            "reason": "رسید خرید آزمایشی",
        }
        self.assertEqual(
            self.client.post(url, payload, format="json").status_code,
            403,
        )

        self.grant(self.staff, "record_stock_movement")
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, 201)
        balance = InventoryBalance.objects.get(
            warehouse=self.source,
            product_variant=self.variant,
        )
        self.assertEqual(balance.sellable_quantity, 12)
        self.assertEqual(response.data["movement"]["actor"], self.staff.pk)

        retry = self.client.post(url, payload, format="json")
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(
            StockMovement.objects.filter(
                idempotency_key=payload["idempotency_key"]
            ).count(),
            1,
        )

    def test_change_condition_uses_atomic_service_and_exact_permission(self):
        record_stock_movement(
            warehouse=self.source,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=10,
            idempotency_key=uuid.uuid4(),
            reason="موجودی اولیه تست",
            actor=self.staff,
        )
        self.authenticate(self.staff)
        url = "/api/v1/admin/inventory/conditions/change/"
        payload = {
            "warehouse": str(self.source.pk),
            "product_variant": str(self.variant.pk),
            "source_condition": "sellable",
            "destination_condition": "quarantine",
            "quantity": 3,
            "idempotency_key": str(uuid.uuid4()),
            "reason": "کنترل کیفیت",
        }
        self.assertEqual(
            self.client.post(url, payload, format="json").status_code,
            403,
        )
        self.grant(self.staff, "change_stock_condition")
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, 201)
        balance = InventoryBalance.objects.get(warehouse=self.source)
        self.assertEqual(balance.sellable_quantity, 7)
        self.assertEqual(balance.quarantine_quantity, 3)

    def test_transfer_create_edit_dispatch_and_multi_batch_receipt(self):
        self.authenticate(self.staff)
        transfers_url = "/api/v1/admin/inventory/transfers/"
        self.assertEqual(self.client.get(transfers_url).status_code, 403)

        self.grant(self.staff, "add_warehousetransfer")
        self.grant(self.staff, "view_warehousetransfer")
        self.grant(self.staff, "change_warehousetransfer")
        self.grant(self.staff, "dispatch_warehousetransfer")
        self.grant(self.staff, "receive_warehousetransfer")

        response = self.client.post(
            transfers_url,
            {
                "code": "API-TR-001",
                "source_warehouse": str(self.source.pk),
                "destination_warehouse": str(self.destination.pk),
                "notes": "انتقال آزمایشی",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        transfer_id = response.data["id"]

        line_url = f"{transfers_url}{transfer_id}/lines/"
        response = self.client.post(
            line_url,
            {
                "product_variant": str(self.variant.pk),
                "quantity": 8,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        line_id = response.data["id"]

        record_stock_movement(
            warehouse=self.source,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=12,
            idempotency_key=uuid.uuid4(),
            reason="موجودی برای انتقال",
            actor=self.staff,
        )

        response = self.client.patch(
            f"{transfers_url}{transfer_id}/",
            {"notes": "یادداشت اصلاح‌شده"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            f"{transfers_url}{transfer_id}/dispatch/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["transfer"]["status"], "dispatched")

        response = self.client.patch(
            f"{transfers_url}{transfer_id}/",
            {"notes": "تغییر پس از ارسال"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

        receipts_url = f"{transfers_url}{transfer_id}/receipts/"
        first_receipt = {
            "idempotency_key": str(uuid.uuid4()),
            "notes": "رسید اول",
            "lines": [{
                "transfer_line_id": line_id,
                "stock_condition": "sellable",
                "quantity_received": 3,
            }],
        }
        response = self.client.post(
            receipts_url, first_receipt, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.data["receipt"]["lines"][0]["quantity_received"], 3
        )

        second_receipt = {
            "idempotency_key": str(uuid.uuid4()),
            "notes": "رسید دوم",
            "lines": [{
                "transfer_line_id": line_id,
                "stock_condition": "quarantine",
                "quantity_received": 5,
            }],
        }
        response = self.client.post(
            receipts_url, second_receipt, format="json"
        )
        self.assertEqual(response.status_code, 201)

        transfer = WarehouseTransfer.objects.get(pk=transfer_id)
        transfer_line = WarehouseTransferLine.objects.get(pk=line_id)
        self.assertEqual(transfer.status, WarehouseTransfer.Status.RECEIVED)
        self.assertEqual(transfer_line.received_quantity, 8)
        self.assertEqual(transfer.receipts.count(), 2)

        destination_balance = InventoryBalance.objects.get(
            warehouse=self.destination,
            product_variant=self.variant,
        )
        self.assertEqual(destination_balance.sellable_quantity, 3)
        self.assertEqual(destination_balance.quarantine_quantity, 5)

    def test_shortage_close_uses_existing_service_permission(self):
        self.authenticate(self.staff)
        transfers_url = "/api/v1/admin/inventory/transfers/"
        self.grant(
            self.staff,
            "add_warehousetransfer",
            "view_warehousetransfer",
            "change_warehousetransfer",
            "dispatch_warehousetransfer",
        )
        response = self.client.post(
            transfers_url,
            {
                "code": "API-TR-SHORT",
                "source_warehouse": str(self.source.pk),
                "destination_warehouse": str(self.destination.pk),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        transfer_id = response.data["id"]
        line_url = f"{transfers_url}{transfer_id}/lines/"
        response = self.client.post(
            line_url,
            {
                "product_variant": str(self.variant.pk),
                "quantity": 6,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        record_stock_movement(
            warehouse=self.source,
            product_variant=self.variant,
            stock_condition=StockMovement.StockCondition.SELLABLE,
            movement_type=StockMovement.MovementType.RECEIPT,
            quantity_delta=6,
            idempotency_key=uuid.uuid4(),
            reason="موجودی برای کسری",
            actor=self.staff,
        )
        self.client.post(
            f"{transfers_url}{transfer_id}/dispatch/", {}, format="json"
        )
        close_url = f"{transfers_url}{transfer_id}/close-shortage/"
        self.assertEqual(
            self.client.post(close_url, {}, format="json").status_code,
            403,
        )
        self.grant(self.staff, "close_warehousetransfer_shortage")
        response = self.client.post(close_url, {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["transfer"]["status"], "closed_shortage"
        )
        self.assertEqual(
            response.data["transfer"]["lines"][0]["shortage_quantity"], 6
        )
        retry = self.client.post(close_url, {}, format="json")
        self.assertEqual(retry.status_code, 200)
        self.assertFalse(retry.data["closed"])
