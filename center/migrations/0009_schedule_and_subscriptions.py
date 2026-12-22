"""The timetable and the monthly subscription become tables of their own.

- Schedule: one row per weekly lesson. A group runs two lessons a week, so a
  group normally has two rows. The days and the time are copied here from the
  old many-to-many before those columns are dropped.
- Subscription: one row per student per month, copied from the old
  ``Student.paid_through`` marker.
"""
from django.db import migrations, models
import django.db.models.deletion


def copy_schedule(apps, schema_editor):
    Group = apps.get_model("center", "Group")
    Schedule = apps.get_model("center", "Schedule")
    for group in Group.objects.all():
        for ref in group.weekdays.all():
            Schedule.objects.get_or_create(group=group, weekday=ref, defaults={"time": group.time})


def copy_subscriptions(apps, schema_editor):
    Student = apps.get_model("center", "Student")
    Subscription = apps.get_model("center", "Subscription")
    for student in Student.objects.exclude(paid_through=""):
        Subscription.objects.get_or_create(
            student=student,
            month=student.paid_through,
            defaults={"amount": student.monthly_fee, "sessions_allowed": 8},
        )


def drop(apps, schema_editor):
    """Going back: put the first weekday back on the group."""
    Group = apps.get_model("center", "Group")
    for row in apps.get_model("center", "Schedule").objects.select_related("weekday").order_by("id"):
        group = Group.objects.get(pk=row.group_id)
        if not group.weekdays.filter(pk=row.weekday_id).exists():
            group.weekdays.add(row.weekday)
        if group.time is None:
            group.time = row.time
            group.save(update_fields=["time"])


class Migration(migrations.Migration):

    dependencies = [("center", "0008_device")]

    operations = [
        migrations.CreateModel(
            name="Schedule",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("time", models.TimeField(blank=True, null=True, verbose_name="الميعاد")),
                ("room", models.CharField(blank=True, max_length=40, verbose_name="القاعة")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")),
                ("group", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="schedule", to="center.group", verbose_name="المجموعة")),
                ("weekday", models.ForeignKey(limit_choices_to={"kind": "weekday"}, on_delete=django.db.models.deletion.PROTECT, related_name="schedule_rows", to="center.reference", verbose_name="اليوم")),
            ],
            options={
                "verbose_name": "ميعاد حصة",
                "verbose_name_plural": "مواعيد الحصص",
                "ordering": ("group", "weekday__sort", "time"),
            },
        ),
        migrations.AddConstraint(
            model_name="schedule",
            constraint=models.UniqueConstraint(fields=("group", "weekday"), name="uniq_schedule_group_day"),
        ),
        migrations.CreateModel(
            name="Subscription",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("month", models.CharField(help_text="YYYY-MM", max_length=7, verbose_name="الشهر")),
                ("amount", models.DecimalField(decimal_places=2, default=0, max_digits=10, verbose_name="المبلغ")),
                ("paid_on", models.DateField(blank=True, null=True, verbose_name="تاريخ الدفع")),
                ("sessions_allowed", models.PositiveIntegerField(default=8, verbose_name="حصص الشهر")),
                ("note", models.CharField(blank=True, max_length=120, verbose_name="ملاحظة")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="تاريخ الإنشاء")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subscriptions", to="center.student", verbose_name="الطالب")),
            ],
            options={
                "verbose_name": "اشتراك شهر",
                "verbose_name_plural": "اشتراكات الشهور",
                "ordering": ("-month", "student"),
            },
        ),
        migrations.AddConstraint(
            model_name="subscription",
            constraint=models.UniqueConstraint(fields=("student", "month"), name="uniq_subscription_student_month"),
        ),
        migrations.RunPython(copy_schedule, drop),
        migrations.RunPython(copy_subscriptions, migrations.RunPython.noop),
        migrations.RemoveField(model_name="group", name="weekdays"),
        migrations.RemoveField(model_name="group", name="time"),
    ]
