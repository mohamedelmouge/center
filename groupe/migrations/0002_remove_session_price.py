"""A subject bills by the month, so a per-lesson price goes away."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("groupe", "0001_initial"),
    ]

    operations = [
        migrations.RemoveField(model_name="group", name="session_price"),
    ]
