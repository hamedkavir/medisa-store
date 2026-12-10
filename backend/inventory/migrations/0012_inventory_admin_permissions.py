from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("inventory", "0011_reservation_integrity"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="stockmovement",
            options={
                "ordering": ("-created_at", "-id"),
                "permissions": [
                    ("record_stock_movement", "Can record stock movements"),
                    ("change_stock_condition", "Can change stock condition"),
                ],
                "verbose_name": "گردش موجودی",
                "verbose_name_plural": "گردش موجودی",
            },
        ),
        migrations.AlterModelOptions(
            name="warehousetransfer",
            options={
                "ordering": ("-created_at", "-id"),
                "permissions": [
                    ("dispatch_warehousetransfer", "Can dispatch warehouse transfers"),
                    ("receive_warehousetransfer", "Can receive warehouse transfers"),
                    ("close_warehousetransfer_shortage", "Can close warehouse transfer with shortage"),
                ],
                "verbose_name": "انتقال بین انبارها",
                "verbose_name_plural": "انتقال‌های بین انبارها",
            },
        ),
    ]
