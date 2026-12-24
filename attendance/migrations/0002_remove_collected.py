"""A lesson no longer collects money, so the amount on the attendance row goes.

The money itself is not lost: every collection the old scan made wrote a
Payment row of its own, and that row is the receipt the reports read.
"""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("attendance", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(model_name="attendance", name="collected"),
    ]
