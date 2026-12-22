from django.conf import settings
from django.db import models


class Session(models.Model):
    """One lesson of one group on one day.

    The slot is what makes a group that meets twice in a day two different
    lessons instead of one, and it is the thing attendance is unique against.
    """

    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="sessions"
    )
    date = models.DateField("التاريخ")
    slot = models.PositiveSmallIntegerField("رقم الحصة في اليوم", default=1)
    starts_at = models.TimeField("بداية الحصة", null=True, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-date", "slot")
        verbose_name = "حصة"
        verbose_name_plural = "الحصص"
        constraints = [
            models.UniqueConstraint(
                fields=["group", "date", "slot"], name="uniq_session_group_date_slot"
            )
        ]

    def __str__(self):
        return f"{self.group} — {self.date} — حصة {self.slot}"
