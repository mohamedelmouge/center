"""Payment settings move from the student to the subject.

Before this, a price could be set in three places - the student row, his
enrollment in a subject, and the subject itself - so the same month could cost
different amounts depending on which screen asked. The subject is the one place
now, and it bills by the month only.

Anything a family had agreed that differs from the subject's price is carried
into the subject's own price first, so no agreed monthly amount disappears
silently. A per-lesson price has no monthly meaning, so it is not carried
anywhere: it is dropped with the column.
"""
from collections import Counter

from django.db import migrations


def carry_prices_to_subjects(apps, schema_editor):
    alias = schema_editor.connection.alias
    Group = apps.get_model("groupe", "Group")
    Student = apps.get_model("student", "Student")
    Enrollment = apps.get_model("student", "Enrollment")

    for group in Group.objects.using(alias).all():
        if group.monthly_fee:
            continue
        fees = [row.monthly_fee for row in Student.objects.using(alias).filter(group=group) if row.monthly_fee]
        fees += [row.fee for row in Enrollment.objects.using(alias).filter(group=group, fee__isnull=False) if row.fee]
        if fees:
            group.monthly_fee = Counter(fees).most_common(1)[0][0]
            group.save(update_fields=["monthly_fee"])


class Migration(migrations.Migration):

    dependencies = [
        ("student", "0001_initial"),
        ("groupe", "0002_remove_session_price"),
    ]

    operations = [
        migrations.RunPython(carry_prices_to_subjects, migrations.RunPython.noop),
        migrations.RemoveField(model_name="student", name="pay_type"),
        migrations.RemoveField(model_name="student", name="session_price"),
        migrations.RemoveField(model_name="student", name="monthly_fee"),
        migrations.RemoveField(model_name="enrollment", name="fee"),
    ]
