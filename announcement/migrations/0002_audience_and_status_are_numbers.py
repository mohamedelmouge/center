"""An announcement's audience and status are stored as numbers."""
from django.db import migrations
from django.db import models

AUDIENCES = {"center": 1, "group": 2, "student": 3, "parents": 4}
STATUSES = {"draft": 1, "published": 2, "stopped": 3}


def to_numbers(apps, schema_editor):
    alias = schema_editor.connection.alias
    Row = apps.get_model("announcement", "Announcement")
    for text, number in AUDIENCES.items():
        Row.objects.using(alias).filter(audience=text).update(audience=str(number))
    for text, number in STATUSES.items():
        Row.objects.using(alias).filter(status=text).update(status=str(number))


def to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Row = apps.get_model("announcement", "Announcement")
    for text, number in AUDIENCES.items():
        Row.objects.using(alias).filter(audience=str(number)).update(audience=text)
    for text, number in STATUSES.items():
        Row.objects.using(alias).filter(status=str(number)).update(status=text)


class Migration(migrations.Migration):
    dependencies = [("announcement", "0001_initial")]
    operations = [
        migrations.AlterField(
            model_name="announcement", name="audience",
            field=models.CharField(db_index=True, default="center", max_length=10),
        ),
        migrations.AlterField(
            model_name="announcement", name="status",
            field=models.CharField(db_index=True, default="draft", max_length=10),
        ),
        migrations.RunPython(to_numbers, to_text),
        migrations.AlterField(
            model_name="announcement", name="audience",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "السنتر كله"), (2, "مجموعة / مادة"), (3, "طالب واحد"), (4, "أولياء الأمور فقط")],
                db_index=True, default=1, verbose_name="الجمهور",
            ),
        ),
        migrations.AlterField(
            model_name="announcement", name="status",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "مسودة"), (2, "منشور"), (3, "متوقف")],
                db_index=True, default=1, verbose_name="الحالة",
            ),
        ),
    ]
