from decimal import Decimal
from django.conf import settings
from django.db import models


class Enrollment(models.Model):
    """A student sits in this group.

    A student can be in more than one group - one per subject he actually attends -
    and each of those is what the barcode ``<student code>#<group code>`` means.
    ``Student.group`` stays as the main group so the fee and report code keeps
    working unchanged.

    The month is paid per subject, so the amount of this student's subscription
    in this subject lives here when it differs from the subject's own price.
    """

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="enrollments"
    )
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="enrollments"
    )
    fee = models.DecimalField(
        "اشتراك الطالب في المادة",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="اتركه فاضي والمادة تاخد اشتراكها اللي في إعدادات المجموعة.",
    )
    active = models.BooleanField("مفعّل", default=True)
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    class Meta:
        ordering = ("student", "group")
        verbose_name = "تسجيل في مجموعة"
        verbose_name_plural = "تسجيلات المجموعات"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "group"], name="uniq_enrollment_student_group"
            )
        ]

    def __str__(self):
        return f"{self.student} — {self.group}"

    @property
    def barcode(self):
        return f"{self.student.code}#{self.group.code}"

    @property
    def due(self):
        """What this student pays for this subject's month."""
        if self.fee is not None:
            return self.fee
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return self.student.monthly_fee or Decimal("0")
