from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class AssistantMonthNotice(models.Model):
    """One row per assistant per month: the month-end notice was already sent.

    The notice itself lives in ``Notice`` like every other message the app
    shows. This row is what stops the same month from being announced twice
    when the manager opens the app ten times on the first day.
    """

    assistant = models.ForeignKey("assistant.Assistant",
        verbose_name="المساعد",
        on_delete=models.CASCADE,
        related_name="month_notices",
    )
    month = models.CharField("الشهر", max_length=7)
    notice = models.ForeignKey("center.Notice",
        verbose_name="الإشعار",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assistant_months",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-month",)
        verbose_name = "إشعار شهر مساعد"
        verbose_name_plural = "إشعارات شهور المساعدين"
        constraints = [
            models.UniqueConstraint(fields=["assistant", "month"], name="one_notice_per_assistant_month")
        ]

    def __str__(self):
        return f"{self.assistant} — {self.month}"
