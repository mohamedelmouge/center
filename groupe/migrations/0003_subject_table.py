"""The subject's name is stored once; every class points at it by number.

Before this, the word "رياضيات" was written into every class row that taught it.
Now it is one row in groupe_subject, and a class holds that row's number.
"""
import django.db.models.deletion
from django.db import migrations
from django.db import models


def names_to_subjects(apps, schema_editor):
    alias = schema_editor.connection.alias
    Group = apps.get_model("groupe", "Group")
    Subject = apps.get_model("groupe", "Subject")
    seen = {}
    for group in Group.objects.using(alias).all().order_by("pk"):
        text = " ".join((group.name or "").split())
        if not text:
            text = f"مادة {group.pk}"
        key = text.casefold()
        subject = seen.get(key)
        if subject is None:
            subject = Subject.objects.using(alias).filter(name__iexact=text).first()
            if subject is None:
                subject = Subject.objects.using(alias).create(name=text)
            seen[key] = subject
        group.subject_id = subject.pk
        group.save(update_fields=["subject"])


class Migration(migrations.Migration):

    dependencies = [
        ("groupe", "0002_remove_session_price"),
    ]

    operations = [
        migrations.CreateModel(
            name="Subject",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True, verbose_name="اسم المادة")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإضافة")),
            ],
            options={
                "verbose_name": "مادة",
                "verbose_name_plural": "المواد",
                "ordering": ("name",),
            },
        ),
        migrations.AddField(
            model_name="group",
            name="subject",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="groups",
                to="groupe.subject",
                verbose_name="المادة",
            ),
        ),
        migrations.RunPython(names_to_subjects, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="group",
            name="subject",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="groups",
                to="groupe.subject",
                verbose_name="المادة",
            ),
        ),
        migrations.RemoveField(model_name="group", name="name"),
        migrations.AlterModelOptions(
            name="group",
            options={"ordering": ("subject__name",), "verbose_name": "مجموعة", "verbose_name_plural": "المجموعات"},
        ),
    ]
