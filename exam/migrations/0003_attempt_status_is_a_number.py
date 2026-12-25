"""Attempt status is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"open": 1, "submitted": 2, "graded": 3}


def text_to_number(apps, schema_editor):
    alias = schema_editor.connection.alias
    Attempt = apps.get_model("exam", "Attempt")
    for text, number in NUMBERS.items():
        Attempt.objects.using(alias).filter(status=text).update(status=str(number))


def number_to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Attempt = apps.get_model("exam", "Attempt")
    for text, number in NUMBERS.items():
        Attempt.objects.using(alias).filter(status=str(number)).update(status=text)


class Migration(migrations.Migration):

    dependencies = [
        ("exam", "0002_exam_closes_at_exam_duration_minutes_exam_mode_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="attempt",
            name="status",
            field=models.CharField(max_length=10, default="open"),
        ),
        migrations.RunPython(text_to_number, number_to_text),
        migrations.AlterField(
            model_name="attempt",
            name="status",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "شغّال"), (2, "اتسلّم"), (3, "اتصحح")], default=1, verbose_name="الحالة"
            ),
        ),
    ]
