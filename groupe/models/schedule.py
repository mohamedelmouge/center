from decimal import Decimal
from django.db import models


class Schedule(models.Model):
    """One weekly lesson of one group.

    A group is a subject for one stage, and the center runs two lessons of every
    subject a week, so a group normally has exactly two rows here. The day and
    the time live in this table only; nothing else keeps a copy of them.
    """

    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="schedule"
    )
    weekday = models.ForeignKey("center.Reference",
        verbose_name="اليوم",
        on_delete=models.PROTECT,
        related_name="schedule_rows",
        limit_choices_to={"kind": "weekday"},
    )
    time = models.TimeField("الميعاد", null=True, blank=True)
    room = models.CharField("القاعة", max_length=40, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("group", "weekday__sort", "time")
        verbose_name = "ميعاد حصة"
        verbose_name_plural = "مواعيد الحصص"
        constraints = [
            models.UniqueConstraint(fields=["group", "weekday"], name="uniq_schedule_group_day")
        ]

    def __str__(self):
        return f"{self.group} — {self.weekday.label}"
