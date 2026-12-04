from django.http import Http404
from django.test import TestCase
from rest_framework.exceptions import PermissionDenied

from accounts.models import User
from addresses.models import CustomerAddress
from addresses.services import create_address, get_owned_address
from locations.models import City, Province


class AddressServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(phone_number="09121234567")
        self.other = User.objects.create_user(phone_number="09121234568")
        self.province = Province.objects.create(name="تهران")
        self.city = City.objects.create(name="تهران", province=self.province)

    def data(self, **overrides):
        values = {
            "recipient_first_name": "حامد",
            "recipient_last_name": "احمدی",
            "city": self.city,
            "postal_code": "0123456789",
            "street": "خیابان نمونه",
            "plaque": "۱۲",
        }
        values.update(overrides)
        return values

    def test_create_uses_locked_customer_and_sets_first_default(self):
        address = create_address(self.user, self.data())
        self.assertTrue(address.is_default)
        self.assertEqual(address.user_id, self.user.pk)

    def test_second_address_is_not_default(self):
        first = create_address(self.user, self.data())
        second = create_address(
            self.user, self.data(street="خیابان دوم", postal_code="1234567890")
        )
        self.assertTrue(first.is_default)
        self.assertFalse(second.is_default)

    def test_service_rechecks_customer_status_after_session_user_was_loaded(self):
        stale_user = User.objects.get(pk=self.user.pk)
        User.objects.filter(pk=self.user.pk).update(is_staff=True)
        with self.assertRaises(PermissionDenied):
            create_address(stale_user, self.data())
        self.assertEqual(CustomerAddress.objects.count(), 0)

    def test_owned_lookup_hides_foreign_addresses(self):
        address = create_address(self.user, self.data())
        with self.assertRaises(Http404):
            get_owned_address(self.other, address.pk)

    def test_user_cannot_create_address_when_inactive(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        stale_user = User.objects.get(pk=self.user.pk)
        with self.assertRaises(PermissionDenied):
            create_address(stale_user, self.data())
