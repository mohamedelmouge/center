from decimal import Decimal
from django.db import models

from center.fields import MonthKeyField


class Subscription(models.Model):
    """A student's monthly subscription in one subject.

    The center bills by the month and by the subject: a student in two subjects
    pays two subscriptions, and each of them is its own row, so the history of
    who paid which month in which subject stays readable.
    """

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="subscriptions"
    )
    group = models.ForeignKey("groupe.Group",
        verbose_name="المادة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subscriptions",
        help_text="المادة اللي الاشتراك ده عليها. فاضي في صفوف قديمة اتسجلت قبل ما الاشتراك يبقى لكل مادة.",
    )
    month = MonthKeyField(
        "الشهر", help_text="سنة وشهر في رقم واحد: 202612 يعني ديسمبر 2026", db_index=True
    )
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    paid_on = models.DateField("تاريخ الدفع", null=True, blank=True)
    sessions_allowed = models.PositiveIntegerField("حصص الشهر", default=8)
    note = models.CharField("ملاحظة", max_length=120, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-month", "student")
        indexes = [
            models.Index(fields=["month", "student"], name="sub_month_student"),
            models.Index(fields=["month", "group"], name="sub_month_group"),
        ]
        verbose_name = "اشتراك شهر"
        verbose_name_plural = "اشتراكات الشهور"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "group", "month"], name="uniq_subscription_student_group_month"
            ),
            # The same month with no subject at all - a student who has no group,
            # or a row written before subjects were split. A unique constraint
            # over a nullable column does not stop repeats (two NULLs are two
            # different rows to the database), so this one names that case.
            models.UniqueConstraint(
                fields=["student", "month"],
                condition=models.Q(group__isnull=True),
                name="uniq_subscription_student_month_nogroup",
            ),
        ]

    def __str__(self):
        subject = f" — {self.group}" if self.group_id else ""
        return f"{self.student}{subject} — {self.month}"
