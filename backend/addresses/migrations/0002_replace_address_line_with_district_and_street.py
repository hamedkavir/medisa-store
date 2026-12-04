from django.db import migrations, models


def forbid_existing_addresses(apps, schema_editor):
    CustomerAddress = apps.get_model("addresses", "CustomerAddress")
    database = schema_editor.connection.alias
    if CustomerAddress.objects.using(database).exists():
        raise RuntimeError(
            "Cannot replace address_line while customer addresses exist. "
            "Export and map existing address data before applying this migration."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("addresses", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            forbid_existing_addresses,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.AddField(
            model_name="customeraddress",
            name="district",
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        migrations.AddField(
            model_name="customeraddress",
            name="street",
            field=models.CharField(default="", max_length=200),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="customeraddress",
            name="alley",
            field=models.CharField(blank=True, max_length=200, null=True),
        ),
        migrations.RemoveField(
            model_name="customeraddress",
            name="address_line",
        ),
    ]
