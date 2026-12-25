"""Payments taken per lesson become plain "other" receipts.

Billing is monthly only now, so the "حصة" kind leaves the model. Rows already
written keep their amount, date and note - the note already says which lesson
the money was for - and only the kind is re-tagged, because deleting a record
of money actually taken would lose the center's history.
"""
from django.db import migrations
from django.db import models


def session_kind_to_other(apps, schema_editor):
    alias = schema_editor.connection.alias
    Payment = apps.get_model("payment", "Payment")
    Payment.objects.using(alias).filter(kind="session").update(kind="other")


class Migration(migrations.Migration):

    dependencies = [
        ("payment", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(session_kind_to_other, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="payment",
            name="kind",
            field=models.CharField(
                choices=[("month", "اشتراك شهر"), ("other", "أخرى")],
                db_index=True,
                default="month",
                max_length=10,
                verbose_name="النوع",
            ),
        ),
    ]
