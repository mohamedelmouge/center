"""Payment kind is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"month": 1, "other": 2}


def text_to_number(apps, schema_editor):
    alias = schema_editor.connection.alias
    Payment = apps.get_model("payment", "Payment")
    for text, number in NUMBERS.items():
        Payment.objects.using(alias).filter(kind=text).update(kind=str(number))


def number_to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Payment = apps.get_model("payment", "Payment")
    for text, number in NUMBERS.items():
        Payment.objects.using(alias).filter(kind=str(number)).update(kind=text)


class Migration(migrations.Migration):

    dependencies = [
        ("payment", "0002_session_kind_becomes_other"),
    ]

    operations = [
        migrations.AlterField(
            model_name="payment",
            name="kind",
            field=models.CharField(max_length=10, default="month", db_index=True),
        ),
        migrations.RunPython(text_to_number, number_to_text),
        migrations.AlterField(
            model_name="payment",
            name="kind",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "اشتراك شهر"), (2, "أخرى")], db_index=True, default=1, verbose_name="النوع"
            ),
        ),
    ]
