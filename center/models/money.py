from decimal import Decimal

from django.db import models

from center.models.groups import Group
from center.models.students import Student

class Subscription(models.Model):
    """A student's monthly subscription in one subject.

    The center bills by the month and by the subject: a student in two subjects
    pays two subscriptions, and each of them is its own row, so the history of
    who paid which month in which subject stays readable.
    """

    student = models.ForeignKey("center.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="subscriptions"
    )
    group = models.ForeignKey("center.Group",
        verbose_name="المادة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subscriptions",
        help_text="المادة اللي الاشتراك ده عليها. فاضي في صفوف قديمة اتسجلت قبل ما الاشتراك يبقى لكل مادة.",
    )
    month = models.CharField("الشهر", max_length=7, help_text="YYYY-MM")
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    paid_on = models.DateField("تاريخ الدفع", null=True, blank=True)
    sessions_allowed = models.PositiveIntegerField("حصص الشهر", default=8)
    note = models.CharField("ملاحظة", max_length=120, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-month", "student")
        verbose_name = "اشتراك شهر"
        verbose_name_plural = "اشتراكات الشهور"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "group", "month"], name="uniq_subscription_student_group_month"
            )
        ]

    def __str__(self):
        subject = f" — {self.group}" if self.group_id else ""
        return f"{self.student}{subject} — {self.month}"


class Payment(models.Model):
    KIND_MONTH = "month"
    KIND_SESSION = "session"
    KIND_OTHER = "other"
    KIND_CHOICES = [(KIND_MONTH, "اشتراك شهر"), (KIND_SESSION, "حصة"), (KIND_OTHER, "أخرى")]

    student = models.ForeignKey("center.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="payments")
    date = models.DateField("التاريخ")
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    kind = models.CharField("النوع", max_length=10, choices=KIND_CHOICES, default=KIND_MONTH)
    note = models.CharField("ملاحظة", max_length=200, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "دفعة"
        verbose_name_plural = "الدفعات"

    def __str__(self):
        return f"{self.student} - {self.amount}"


class Expense(models.Model):
    date = models.DateField("التاريخ")
    title = models.CharField("البيان", max_length=120)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    category = models.CharField("التصنيف", max_length=60, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "مصروف"
        verbose_name_plural = "المصروفات"

    def __str__(self):
        return self.title


class Revenue(models.Model):
    date = models.DateField("التاريخ")
    title = models.CharField("البيان", max_length=120)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    category = models.CharField("التصنيف", max_length=60, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "إيراد"
        verbose_name_plural = "إيرادات إضافية"

    def __str__(self):
        return self.title
