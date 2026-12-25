"""A comment's entity and author role are stored as numbers."""
from django.db import migrations
from django.db import models

ENTITIES = {"attendance": 1, "payment": 2, "grade": 3, "notice": 4}
ROLES = {"parent": 1, "center": 2}


def to_numbers(apps, schema_editor):
    alias = schema_editor.connection.alias
    Comment = apps.get_model("comments", "Comment")
    for text, number in ENTITIES.items():
        Comment.objects.using(alias).filter(entity=text).update(entity=str(number))
    for text, number in ROLES.items():
        Comment.objects.using(alias).filter(author_role=text).update(author_role=str(number))


def to_text(apps, schema_editor):
    alias = schema_editor.connection.alias
    Comment = apps.get_model("comments", "Comment")
    for text, number in ENTITIES.items():
        Comment.objects.using(alias).filter(entity=str(number)).update(entity=text)
    for text, number in ROLES.items():
        Comment.objects.using(alias).filter(author_role=str(number)).update(author_role=text)


class Migration(migrations.Migration):
    dependencies = [("comments", "0001_initial")]
    operations = [
        migrations.AlterField(
            model_name="comment", name="entity",
            field=models.CharField(db_index=True, max_length=16),
        ),
        migrations.AlterField(
            model_name="comment", name="author_role",
            field=models.CharField(max_length=10),
        ),
        migrations.RunPython(to_numbers, to_text),
        migrations.AlterField(
            model_name="comment", name="entity",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "حضور"), (2, "دفعة"), (3, "درجة"), (4, "إشعار")],
                db_index=True, verbose_name="النوع",
            ),
        ),
        migrations.AlterField(
            model_name="comment", name="author_role",
            field=models.PositiveSmallIntegerField(
                choices=[(1, "ولي أمر"), (2, "السنتر")], verbose_name="صفة الكاتب"
            ),
        ),
    ]
