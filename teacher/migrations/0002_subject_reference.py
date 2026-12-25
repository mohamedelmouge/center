"""The teacher's specialty points at the subject row instead of repeating its name."""
import django.db.models.deletion
from django.db import migrations
from django.db import models


def text_to_subject(apps, schema_editor):
    alias = schema_editor.connection.alias
    Teacher = apps.get_model("teacher", "Teacher")
    Subject = apps.get_model("groupe", "Subject")
    for teacher in Teacher.objects.using(alias).exclude(subject_text="").exclude(subject_text__isnull=True):
        text = " ".join((teacher.subject_text or "").split())
        if not text:
            continue
        subject = Subject.objects.using(alias).filter(name__iexact=text).first()
        if subject is None:
            subject = Subject.objects.using(alias).create(name=text)
        teacher.subject_ref_id = subject.pk
        teacher.save(update_fields=["subject_ref"])


class Migration(migrations.Migration):

    dependencies = [
        ("teacher", "0001_initial"),
        ("groupe", "0003_subject_table"),
    ]

    operations = [
        migrations.RenameField(model_name="teacher", old_name="subject", new_name="subject_text"),
        migrations.AddField(
            model_name="teacher",
            name="subject_ref",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="teachers",
                to="groupe.subject",
                verbose_name="المادة",
            ),
        ),
        migrations.RunPython(text_to_subject, migrations.RunPython.noop),
        migrations.RemoveField(model_name="teacher", name="subject_text"),
        migrations.RenameField(model_name="teacher", old_name="subject_ref", new_name="subject"),
    ]
