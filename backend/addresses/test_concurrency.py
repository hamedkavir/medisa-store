import threading

from django.db import close_old_connections, connections
from django.test import TransactionTestCase

from accounts.models import User
from addresses.models import CustomerAddress
from addresses.services import create_address, set_default_address
from locations.models import City, Province


class AddressConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = User.objects.create_user(phone_number="09121234567")
        province = Province.objects.create(name="تهران")
        self.city = City.objects.create(name="تهران", province=province)

    def address_data(self, index):
        return {
            "recipient_first_name": "حامد",
            "recipient_last_name": "احمدی",
            "city": self.city,
            "postal_code": f"{index:010d}",
            "street": f"خیابان {index}",
            "plaque": str(index),
        }

    def run_concurrently(self, operations):
        barrier = threading.Barrier(len(operations))
        errors = []
        error_lock = threading.Lock()

        def worker(operation):
            close_old_connections()
            try:
                barrier.wait(timeout=15)
                operation()
            except Exception as error:
                with error_lock:
                    errors.append(error)
            finally:
                connections.close_all()

        threads = [
            threading.Thread(target=worker, args=(operation,))
            for operation in operations
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=60)
        self.assertFalse(any(thread.is_alive() for thread in threads))
        self.assertEqual(errors, [])

    def test_concurrent_creates_leave_exactly_one_default(self):
        operations = [
            lambda index=index: create_address(self.user, self.address_data(index))
            for index in range(1, 7)
        ]
        self.run_concurrently(operations)
        addresses = CustomerAddress.objects.filter(user=self.user)
        self.assertEqual(addresses.count(), 6)
        self.assertEqual(addresses.filter(is_default=True).count(), 1)

    def test_concurrent_set_default_keeps_exactly_one_default(self):
        first = create_address(self.user, self.address_data(1))
        second = create_address(self.user, self.address_data(2))
        third = create_address(self.user, self.address_data(3))
        operations = [
            lambda: set_default_address(self.user, first.pk),
            lambda: set_default_address(self.user, second.pk),
            lambda: set_default_address(self.user, third.pk),
        ]
        self.run_concurrently(operations)
        self.assertEqual(
            CustomerAddress.objects.filter(user=self.user, is_default=True).count(),
            1,
        )
