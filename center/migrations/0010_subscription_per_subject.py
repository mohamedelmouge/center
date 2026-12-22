"""A student attends several subjects, and pays each of them separately.

Three things change together:

- every active student gets an enrollment row for the group he is already in,
  so the group's own screen, the cards and the ``#<group code>`` barcode all
  keep showing him without anybody retyping the roster;
- an enrollment can carry this student's own monthly amount for that subject,
  for the family that pays something different from the subject's price;
- a subscription belongs to a subject: the unique rule moves from
  (student, month) to (student, group, month), and the rows already recorded
  are pinned to the student's own group, which is the subject they were for.

Nothing is deleted. A subscription whose student has no group keeps a null
subject and still counts as that student's month.
"""
from django.db import migrations, models
import django.db.models.deletion


def enroll_everyone(apps, schema_editor):
    """Write the enrollment rows the screens read, and pin old subscriptions."""
    Student = apps.get_model("center", "Student")
    Enrollment = apps.get_model("center", "Enrollment")
    Subscription = apps.get_model("center", "Subscription")
    Group = apps.get_model("center", "Group")

    prices = {row.pk: row.monthly_fee for row in Group.objects.all()}

    for student in Student.objects.exclude(group_id=None):
        enrollment, _created = Enrollment.objects.get_or_create(
            student_id=student.pk,
            group_id=student.group_id,
            defaults={"active": student.active},
        )
        # his own amount was the amount he actually paid: keep it on the
        # enrollment so the month's due does not change under his feet.
        own = student.monthly_fee
        if own is not None and own > 0 and own != prices.get(student.group_id):
            if enrollment.fee is None:
                enrollment.fee = own
                enrollment.save(update_fields=["fee"])
        elif not student.active and enrollment.active:
            enrollment.active = False
            enrollment.save(update_fields=["active"])

    for row in Subscription.objects.filter(group__isnull=True).select_related("student"):
        if row.student.group_id:
            row.group_id = row.student.group_id
            row.save(update_fields=["group"])


def unenroll(apps, schema_editor):
    """Going back: the enrollment rows are left in place, they are harmless."""
    Subscription = apps.get_model("center", "Subscription")
    for row in Subscription.objects.filter(group__isnull=False).select_related("student"):
        if row.student.group_id and row.group_id == row.student.group_id:
            row.group_id = None
            row.save(update_fields=["group"])


class Migration(migrations.Migration):

    dependencies = [
        ("center", "0009_schedule_and_subscriptions"),
    ]

    operations = [
        migrations.AddField(
            model_name="enrollment",
            name="fee",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                help_text="اتركه فاضي والمادة تاخد اشتراكها اللي في إعدادات المجموعة.",
                max_digits=10,
                null=True,
                verbose_name="اشتراك الطالب في المادة",
            ),
        ),
        migrations.AddField(
            model_name="subscription",
            name="group",
            field=models.ForeignKey(
                blank=True,
                help_text="المادة اللي الاشتراك ده عليها. فاضي في صفوف قديمة اتسجلت قبل ما الاشتراك يبقى لكل مادة.",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="subscriptions",
                to="center.group",
                verbose_name="المادة",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="subscription",
            name="uniq_subscription_student_month",
        ),
        migrations.AddConstraint(
            model_name="subscription",
            constraint=models.UniqueConstraint(
                fields=("student", "group", "month"), name="uniq_subscription_student_group_month"
            ),
        ),
        migrations.RunPython(enroll_everyone, unenroll),
    ]
