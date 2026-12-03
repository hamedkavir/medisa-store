import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("locations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="CustomerAddress",
            fields=[
                (
                    "id",
                    models.BigAutoField(primary_key=True, serialize=False),
                ),
                ("title", models.CharField(blank=True, max_length=50, null=True)),
                ("recipient_first_name", models.CharField(max_length=100)),
                ("recipient_last_name", models.CharField(max_length=100)),
                (
                    "recipient_phone",
                    models.CharField(blank=True, max_length=16, null=True),
                ),
                (
                    "postal_code",
                    models.CharField(
                        max_length=10,
                        validators=[
                            django.core.validators.RegexValidator(r"\A[0-9]{10}\Z")
                        ],
                    ),
                ),
                ("address_line", models.CharField(max_length=500)),
                ("plaque", models.CharField(max_length=20)),
                ("unit", models.CharField(blank=True, max_length=20, null=True)),
                ("alley", models.CharField(blank=True, max_length=100, null=True)),
                (
                    "additional_info",
                    models.CharField(blank=True, max_length=500, null=True),
                ),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "city",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="customer_addresses",
                        to="locations.city",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="customer_addresses",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ("-is_default", "-created_at", "-id"),
            },
        ),
        migrations.AddConstraint(
            model_name="customeraddress",
            constraint=models.UniqueConstraint(
                condition=Q(is_default=True),
                fields=("user",),
                name="addr_user_default_uniq",
            ),
        ),
    ]
