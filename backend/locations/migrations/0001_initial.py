"""Initial schema for geographic reference data and source releases."""

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models
import locations.models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Province",
            fields=[
                (
                    "id",
                    models.BigAutoField(primary_key=True, serialize=False),
                ),
                ("name", models.CharField(max_length=255, unique=True)),
                ("is_active", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="City",
            fields=[
                (
                    "id",
                    models.BigAutoField(primary_key=True, serialize=False),
                ),
                ("name", models.CharField(max_length=255)),
                ("is_active", models.BooleanField(default=True)),
                (
                    "province",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="cities",
                        to="locations.province",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("province", "name"),
                        name="loc_city_province_name_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="GeographicDataRelease",
            fields=[
                (
                    "id",
                    models.BigAutoField(primary_key=True, serialize=False),
                ),
                ("source_url", models.URLField(max_length=2000)),
                ("release_year", models.PositiveSmallIntegerField()),
                ("retrieval_date", models.DateField()),
                (
                    "sha256",
                    models.CharField(
                        max_length=64,
                        validators=[
                            django.core.validators.RegexValidator(r"\A[0-9a-f]{64}\Z")
                        ],
                    ),
                ),
                (
                    "source_counts",
                    models.JSONField(
                        default=dict,
                        validators=[locations.models.validate_source_counts],
                    ),
                ),
                (
                    "transformation_details",
                    models.JSONField(
                        default=dict,
                        validators=[locations.models.validate_json_object],
                    ),
                ),
                ("attribution", models.TextField()),
                (
                    "validation_state",
                    models.CharField(
                        choices=[
                            ("pending", "Pending"),
                            ("passed", "Passed"),
                            ("failed", "Failed"),
                        ],
                        default="pending",
                        max_length=8,
                    ),
                ),
                (
                    "lifecycle_state",
                    models.CharField(
                        choices=[
                            ("draft", "Draft"),
                            ("validated", "Validated"),
                            ("approved", "Approved"),
                            ("applied", "Applied"),
                        ],
                        default="draft",
                        max_length=9,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(("release_year__gt", 0)),
                        name="loc_release_year_positive",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("sha256__regex", r"\A[0-9a-f]{64}\Z")
                        ),
                        name="loc_release_sha256_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "lifecycle_state__in",
                                ("draft", "validated", "approved", "applied"),
                            )
                        ),
                        name="loc_release_state_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("validation_state__in", ("pending", "passed", "failed"))
                        ),
                        name="loc_release_validation_valid",
                    ),
                    models.UniqueConstraint(
                        fields=("release_year", "sha256"),
                        name="loc_release_year_sha_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="ProvinceSourceRecord",
            fields=[
                (
                    "id",
                    models.BigAutoField(primary_key=True, serialize=False),
                ),
                ("source_id", models.CharField(max_length=128)),
                ("source_code", models.CharField(max_length=64)),
                ("source_name", models.CharField(max_length=255)),
                (
                    "province",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="source_records",
                        to="locations.province",
                    ),
                ),
                (
                    "release",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="province_source_records",
                        to="locations.geographicdatarelease",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=~models.Q(("source_id", "")),
                        name="loc_prov_src_id_nonempty",
                    ),
                    models.CheckConstraint(
                        condition=~models.Q(("source_code", "")),
                        name="loc_prov_src_code_nonempty",
                    ),
                    models.CheckConstraint(
                        condition=~models.Q(("source_name", "")),
                        name="loc_prov_src_name_nonempty",
                    ),
                    models.UniqueConstraint(
                        fields=("release", "source_id"),
                        name="loc_prov_src_release_id_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("release", "source_code"),
                        name="loc_prov_src_release_code_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("release", "province"),
                        name="loc_prov_src_release_prov_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="CitySourceRecord",
            fields=[
                (
                    "id",
                    models.BigAutoField(primary_key=True, serialize=False),
                ),
                ("source_id", models.CharField(max_length=128)),
                ("source_code", models.CharField(max_length=64)),
                ("source_name", models.CharField(max_length=255)),
                (
                    "city",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="source_records",
                        to="locations.city",
                    ),
                ),
                (
                    "release",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="city_source_records",
                        to="locations.geographicdatarelease",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.CheckConstraint(
                        condition=~models.Q(("source_id", "")),
                        name="loc_city_src_id_nonempty",
                    ),
                    models.CheckConstraint(
                        condition=~models.Q(("source_code", "")),
                        name="loc_city_src_code_nonempty",
                    ),
                    models.CheckConstraint(
                        condition=~models.Q(("source_name", "")),
                        name="loc_city_src_name_nonempty",
                    ),
                    models.UniqueConstraint(
                        fields=("release", "source_id"),
                        name="loc_city_src_release_id_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("release", "source_code"),
                        name="loc_city_src_release_code_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("release", "city"),
                        name="loc_city_src_release_city_uniq",
                    ),
                ],
            },
        ),
    ]
