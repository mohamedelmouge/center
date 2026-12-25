"""Calendar reference rows: weekday names and month names live in the database,
so no view has to carry its own copy of them."""
from django.db import migrations

WEEKDAYS = [
    ("0", "الأحد", 0),
    ("1", "الاثنين", 1),
    ("2", "الثلاثاء", 2),
    ("3", "الأربعاء", 3),
    ("4", "الخميس", 4),
    ("5", "الجمعة", 5),
    ("6", "السبت", 6),
]
MONTHS = [
    ("01", "يناير"), ("02", "فبراير"), ("03", "مارس"), ("04", "أبريل"),
    ("05", "مايو"), ("06", "يونيو"), ("07", "يوليو"), ("08", "أغسطس"),
    ("09", "سبتمبر"), ("10", "أكتوبر"), ("11", "نوفمبر"), ("12", "ديسمبر"),
]


def seed(apps, schema_editor):
    alias = schema_editor.connection.alias
    Reference = apps.get_model("center", "Reference")
    for key, label, sort in WEEKDAYS:
        Reference.objects.using(alias).update_or_create(
            kind="weekday", key=key, defaults={"label": label, "sort": sort}
        )
    for index, (key, label) in enumerate(MONTHS):
        Reference.objects.using(alias).update_or_create(
            kind="month", key=key, defaults={"label": label, "sort": index}
        )


def unseed(apps, schema_editor):
    alias = schema_editor.connection.alias
    Reference = apps.get_model("center", "Reference")
    Reference.objects.using(alias).filter(kind__in=["weekday", "month"]).delete()


class Migration(migrations.Migration):
    dependencies = [("center", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
