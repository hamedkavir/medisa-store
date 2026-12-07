from django.core.management.base import BaseCommand

from inventory.reservations import expire_due_reservations
from payments.services import mark_abandoned_payment_initiations


class Command(BaseCommand):
    help = "Expire due order inventory reservations and safely release stock."

    def handle(self, *args, **options):
        count = expire_due_reservations()
        ambiguous = mark_abandoned_payment_initiations()
        self.stdout.write(self.style.SUCCESS(f"Expired reservations: {count}"))
        self.stdout.write(self.style.SUCCESS(f"Abandoned payment initiations marked ambiguous: {ambiguous}"))
