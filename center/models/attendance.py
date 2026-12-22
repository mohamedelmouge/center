from decimal import Decimal

from django.db import models

from center.models.groups import Group
from center.models.students import Student
from center.models.tokens import Session

class Attendance(models.Model):
    STATUS_PRESENT = "present"
    STATUS_MAKEUP = "makeup"
    STATUS_CHOICES = [(STATUS_PRESENT, "حضور"), (STATUS_MAKEUP, "تعويض")]

    student = models.ForeignKey("center.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="attendance")
    group = models.ForeignKey("center.Group", verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance")
    session = models.ForeignKey("center.Session",
        verbose_name="الحصة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attendance",
    )
    date = models.DateField("التاريخ")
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
                name="uniq_attendance_student_session",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.date}"


class SyncMark(models.Model):
    """One attendance mark a phone sent, so a retry cannot record it twice.

    The client id is the phone's own id for that scan: the same scan re-sent after
    a dropped connection finds its row here and is answered instead of recorded
    again. Two different phones scanning the same student are kept apart by the
    uniqueness rule on the attendance row itself, not by this table.
    """

    OUTCOME_SYNCED = "synced"
    OUTCOME_DUPLICATE = "duplicate"
    OUTCOME_REJECTED = "rejected"

    client_id = models.CharField("معرّف التسجيل من الجهاز", max_length=64, unique=True)
    device = models.CharField("الجهاز", max_length=40, blank=True)
    attendance = models.ForeignKey("center.Attendance",
        verbose_name="سجل الحضور",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sync_marks",
    )
    outcome = models.CharField("النتيجة", max_length=12, blank=True)
    created_at = models.DateTimeField("وقت الاستلام", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "تسجيل من جهاز"
        verbose_name_plural = "تسجيلات الأجهزة"

    def __str__(self):
        return f"{self.client_id} — {self.outcome}"
