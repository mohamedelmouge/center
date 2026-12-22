from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class AssistantShift(models.Model):
    """One stretch of work: the moment the assistant pressed حضور and انصراف.

    A day can hold more than one row — he goes home and comes back. ``work_date``
    is the local calendar day of the check-in, so the log and the monthly figure
    follow the clock on the wall, not UTC. A row with no check-out is still open:
    the assistant forgot to press انصراف, and the month figure says so instead
    of inventing an end time.
    """

    assistant = models.ForeignKey("assistant.Assistant",
        verbose_name="المساعد",
        on_delete=models.CASCADE,
        related_name="shifts",
    )
    work_date = models.DateField("اليوم", db_index=True)
    checked_in_at = models.DateTimeField("وقت الحضور")
    checked_out_at = models.DateTimeField("وقت الانصراف", null=True, blank=True)
    device = models.CharField("الجهاز", max_length=60, blank=True)
    note = models.CharField("ملاحظة", max_length=200, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-work_date", "-checked_in_at")
        verbose_name = "حضور مساعد"
        verbose_name_plural = "حضور المساعدين"
        indexes = [models.Index(fields=["assistant", "work_date"], name="shift_assist_day")]

    def __str__(self):
        return f"{self.assistant} — {self.work_date}"

    @property
    def is_open(self):
        return self.checked_out_at is None

    def minutes(self):
        """Minutes between the two presses; 0 while the row is still open."""
        if self.checked_in_at is None or self.checked_out_at is None:
            return 0
        return max(0, int((self.checked_out_at - self.checked_in_at).total_seconds() // 60))

    def in_clock(self):
        return timezone.localtime(self.checked_in_at).strftime("%H:%M")

    def out_clock(self):
        if self.checked_out_at is None:
            return ""
        return timezone.localtime(self.checked_out_at).strftime("%H:%M")
