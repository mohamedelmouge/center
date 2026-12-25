from decimal import Decimal
from django.db import models


class Enrollment(models.Model):
    """A student sits in this group.

    A student can be in more than one group - one per subject he actually attends -
    and each of those is what the barcode ``<student code>#<group code>`` means.
    ``Student.group`` stays as the main group so the report code keeps working
    unchanged. What the month costs comes from the group's own settings - one
    price per subject, not a price per student.
    """

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="enrollments"
    )
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="enrollments"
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
        indexes = [
            models.Index(fields=["group", "active"], name="enroll_group_active"),
            models.Index(fields=["student", "active"], name="enroll_student_active"),
        ]

    def __str__(self):
        return f"{self.student} — {self.group}"

    @property
    def barcode(self):
        return f"{self.student.code}#{self.group.code}"

    @property
    def due(self):
        """What this subject's month costs: the subject's own price."""
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return Decimal("0")
