"""Question kind is stored as a number; the words live in center/labels.json."""
from django.db import migrations
from django.db import models

NUMBERS = {"mcq": 1, "true_false": 2, "short": 3}


def text_to_number(apps, schema_editor):
    alias = schema_editor.connection.alias
    Question = apps.get_model("exam", "Question")
    for text, number in NUMBERS.items():
        Question.objects.using(alias).filter(kind=text).update(kind=str(number))


def number_to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Question = apps.get_model("exam", "Question")
    for text, number in NUMBERS.items():
        Question.objects.using(alias).filter(kind=str(number)).update(kind=text)


class Migration(migrations.Migration):

    dependencies = [
        ("exam", "0003_attempt_status_is_a_number"),
    ]

    operations = [
        migrations.AlterField(
            model_name="question",
            name="kind",
            field=models.CharField(max_length=12, default="mcq"),
        ),
        migrations.RunPython(text_to_number, number_to_text),
        migrations.AlterField(
            model_name="question",
            name="kind",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "اختيار من متعدد"), (2, "صح أو خطأ"), (3, "إجابة قصيرة")],
                default=1, verbose_name="النوع",
            ),
        ),
    ]
