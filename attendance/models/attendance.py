from decimal import Decimal
from django.db import models


class Attendance(models.Model):
    STATUS_PRESENT = "present"
    STATUS_MAKEUP = "makeup"
    STATUS_CHOICES = [(STATUS_PRESENT, "حضور"), (STATUS_MAKEUP, "تعويض")]

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="attendance")
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance")
    session = models.ForeignKey("api.Session",
        verbose_name="الحصة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attendance",
    )
    date = models.DateField("التاريخ", db_index=True)
    time = models.TimeField("الوقت", null=True, blank=True)
    status = models.CharField("الحالة", max_length=10, choices=STATUS_CHOICES, default=STATUS_PRESENT)
    collected = models.DecimalField("تحصيل الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("-date", "-time", "-id")
        verbose_name = "سجل حضور"
        verbose_name_plural = "سجلات الحضور"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "session"],
                condition=models.Q(session__isnull=False),
                name="attendance_uniq_student_session",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.date}"
