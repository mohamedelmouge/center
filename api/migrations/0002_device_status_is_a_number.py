"""Device status is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"pending": 1, "approved": 2, "revoked": 3}


def to_numbers(apps, schema_editor):
    alias = schema_editor.connection.alias
    Device = apps.get_model("api", "Device")
    for text, number in NUMBERS.items():
        Device.objects.using(alias).filter(status=text).update(status=str(number))


def to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Device = apps.get_model("api", "Device")
    for text, number in NUMBERS.items():
        Device.objects.using(alias).filter(status=str(number)).update(status=text)


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="device",
            name="status",
            field=models.CharField(default="pending", db_index=True, max_length=10),
        ),
        migrations.RunPython(to_numbers, to_text),
        migrations.AlterField(
            model_name="device",
            name="status",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "بانتظار الموافقة"), (2, "موافق عليه"), (3, "موقوف")],
                db_index=True, default=1, verbose_name="الحالة",
            ),
        ),
    ]
