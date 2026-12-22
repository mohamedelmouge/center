from decimal import Decimal
from django.db import models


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
    attendance = models.ForeignKey("attendance.Attendance",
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
