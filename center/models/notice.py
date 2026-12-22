from django.conf import settings
from django.db import models


class Notice(models.Model):
    """A numbered message for the management app.

    ``seq`` is the number the phone asks after: "give me everything after 12".
    Nothing is re-sent, and the number is the database's own, so two phones can
    never disagree about the order.
    """

    KIND_SYNC = "sync"
    KIND_REJECTED = "rejected"
    KIND_PAYMENT = "payment"
    KIND_ENROLL = "enroll"
    KIND_ASSISTANT_MONTH = "assistant_month"

    seq = models.BigAutoField(primary_key=True)
    kind = models.CharField("النوع", max_length=16, blank=True, db_index=True)
    title = models.CharField("العنوان", max_length=160)
    body = models.CharField("التفاصيل", max_length=400, blank=True)
    created_at = models.DateTimeField("وقت الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("seq",)
        verbose_name = "رسالة"
        verbose_name_plural = "الرسايل"

    def __str__(self):
        return f"{self.seq} — {self.title}"


class NoticeRead(models.Model):
    """How far this manager has read. Kept on the server, not on the phone."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="notice_read",
    )
    up_to = models.BigIntegerField("مقروء حتى رقم", default=0)
    updated_at = models.DateTimeField("آخر تحديث", auto_now=True)

    class Meta:
        verbose_name = "آخر قراءة"
        verbose_name_plural = "آخر قراءة"

    def __str__(self):
        return f"{self.user} — {self.up_to}"
