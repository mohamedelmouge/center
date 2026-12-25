"""Exam mode is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"manual": 1, "online": 2}


def text_to_number(apps, schema_editor):
    alias = schema_editor.connection.alias
    Exam = apps.get_model("exam", "Exam")
    for text, number in NUMBERS.items():
        Exam.objects.using(alias).filter(mode=text).update(mode=str(number))


def number_to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Exam = apps.get_model("exam", "Exam")
    for text, number in NUMBERS.items():
        Exam.objects.using(alias).filter(mode=str(number)).update(mode=text)


class Migration(migrations.Migration):

    dependencies = [
        ("exam", "0004_question_kind_is_a_number"),
    ]

    operations = [
        migrations.AlterField(
            model_name="exam",
            name="mode",
            field=models.CharField(max_length=10, default="manual"),
        ),
        migrations.RunPython(text_to_number, number_to_text),
        migrations.AlterField(
            model_name="exam",
            name="mode",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "درجات بإيد المدرس"), (2, "امتحان أونلاين")], default=1, verbose_name="النوع"
            ),
        ),
    ]
