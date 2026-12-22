from django.conf import settings
from django.db import models

from center.models.groups import Group

class ApiToken(models.Model):
    """A device token for the student app.

    One row per signed-in phone. The token belongs to a Django account, and the
    app's access is decided from that account's Student row, never from
    anything the request sends.
    """

    key = models.CharField("المفتاح", max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="api_tokens",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    last_used_at = models.DateTimeField("آخر استخدام", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "مفتاح تطبيق"
        verbose_name_plural = "مفاتيح التطبيق"

    def __str__(self):
        return f"{self.user} — {self.created_at:%Y-%m-%d %H:%M}"


class Session(models.Model):
    """One lesson of one group on one day.

    The slot is what makes a group that meets twice in a day two different
    lessons instead of one, and it is the thing attendance is unique against.
    """

    group = models.ForeignKey("center.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="sessions"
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
