"""Attendance status is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"present": 1, "makeup": 2}


def text_to_number(apps, schema_editor):
    alias = schema_editor.connection.alias
    Attendance = apps.get_model("attendance", "Attendance")
    for text, number in NUMBERS.items():
        Attendance.objects.using(alias).filter(status=text).update(status=number)


def number_to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Attendance = apps.get_model("attendance", "Attendance")
    for text, number in NUMBERS.items():
        Attendance.objects.using(alias).filter(status=number).update(status=text)


class Migration(migrations.Migration):

    dependencies = [
        ("attendance", "0002_remove_collected"),
    ]

    operations = [
        migrations.AlterField(
            model_name="attendance",
            name="status",
            field=models.CharField(max_length=10, default="present"),
        ),
        migrations.RunPython(text_to_number, number_to_text),
        migrations.AlterField(
            model_name="attendance",
            name="status",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "حضور"), (2, "تعويض")], default=1, verbose_name="الحالة"
            ),
        ),
    ]
