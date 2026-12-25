"""A student's stage and year are stored as numbers; the words live in the dictionary."""
from django.db import migrations
from django.db import models

STAGES = {"primary": 1, "prep": 2, "secondary": 3}


def to_numbers(apps, schema_editor):
    alias = schema_editor.connection.alias
    Student = apps.get_model("student", "Student")
    for text, number in STAGES.items():
        Student.objects.using(alias).filter(school_stage=text).update(school_stage=str(number))
    for student in Student.objects.using(alias).exclude(school_grade=""):
        text = str(student.school_grade or "").strip()
        student.school_grade = text if text.isdigit() else ""
        student.save(update_fields=["school_grade"])


def to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Student = apps.get_model("student", "Student")
    for text, number in STAGES.items():
        Student.objects.using(alias).filter(school_stage=str(number)).update(school_stage=text)


class Migration(migrations.Migration):

    dependencies = [
        ("student", "0002_payment_moves_to_the_subject"),
    ]

    operations = [
        migrations.AlterField(
            model_name="student",
            name="school_stage",
            field=models.CharField(blank=True, default="", max_length=10),
        ),
        migrations.AlterField(
            model_name="student",
            name="school_grade",
            field=models.CharField(blank=True, default="", max_length=2),
        ),
        migrations.RunPython(to_numbers, to_text),
        migrations.AlterField(
            model_name="student",
            name="school_stage",
            field=models.PositiveSmallIntegerField(
                blank=True, choices=[(1, "ابتدائي"), (2, "إعدادي"), (3, "ثانوي")],
                help_text="ابتدائي / إعدادي / ثانوي. اختيارية، والطلاب القدام بيفضلوا فاضيين.",
                null=True, verbose_name="المرحلة الدراسية",
            ),
        ),
        migrations.AlterField(
            model_name="student",
            name="school_grade",
            field=models.PositiveSmallIntegerField(
                blank=True, help_text="السنة جوه المرحلة: 1 لـ6 في الابتدائي، و1 لـ3 في الإعدادي والثانوي.", null=True, verbose_name="السنة الدراسية"
            ),
        ),
    ]
