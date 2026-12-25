"""A video's source is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"youtube": 1, "file": 2, "link": 3}


def to_numbers(apps, schema_editor):
    alias = schema_editor.connection.alias
    Video = apps.get_model("video", "Video")
    for text, number in NUMBERS.items():
        Video.objects.using(alias).filter(source=text).update(source=str(number))


def to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Video = apps.get_model("video", "Video")
    for text, number in NUMBERS.items():
        Video.objects.using(alias).filter(source=str(number)).update(source=text)


class Migration(migrations.Migration):
    dependencies = [("video", "0002_videogrant")]
    operations = [
        migrations.AlterField(
            model_name="video", name="source",
            field=models.CharField(default="youtube", db_index=True, max_length=10),
        ),
        migrations.RunPython(to_numbers, to_text),
        migrations.AlterField(
            model_name="video", name="source",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "يوتيوب (غير مدرج)"), (2, "ملف على السيرفر"), (3, "لينك خارجي")],
                db_index=True, default=1, verbose_name="المصدر",
            ),
        ),
    ]
