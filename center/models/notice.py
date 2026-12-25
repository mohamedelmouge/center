from django.conf import settings
from django.db import models

from center import labels


class Notice(models.Model):
    """A numbered message for the management app.

    ``seq`` is the number the phone asks after: "give me everything after 12".
    Nothing is re-sent, and the number is the database's own, so two phones can
    never disagree about the order.
    """

    # The kind is stored as a number; the words come from center/labels.json and
    # the app keeps receiving the code it always received.
    KIND_SYNC = 1
    KIND_REJECTED = 2
    KIND_PAYMENT = 3
    KIND_ENROLL = 4
    KIND_ASSISTANT_MONTH = 5
    KIND_ANNOUNCEMENT = 6
    KIND_PARENT_COMMENT = 7
    KIND_KIND = "notice_kind"
    KIND_CHOICES = labels.choices(KIND_KIND)
    KIND_CODES = {
        KIND_SYNC: "sync",
        KIND_REJECTED: "rejected",
        KIND_PAYMENT: "payment",
        KIND_ENROLL: "enroll",
        KIND_ASSISTANT_MONTH: "assistant_month",
        KIND_ANNOUNCEMENT: "announcement",
        KIND_PARENT_COMMENT: "parent_comment",
    }
    KIND_NUMBERS = {code: number for number, code in KIND_CODES.items()}

    seq = models.BigAutoField(primary_key=True)
    kind = models.PositiveSmallIntegerField(
        "النوع", choices=KIND_CHOICES, blank=True, null=True, db_index=True
    )
    title = models.CharField("العنوان", max_length=160)
    body = models.CharField("التفاصيل", max_length=400, blank=True)
    created_at = models.DateTimeField("وقت الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("seq",)
        verbose_name = "رسالة"
        verbose_name_plural = "الرسايل"

    def __init__(self, *args, **kwargs):
        # A caller that still says kind="sync" gets the number for it.
        kind = kwargs.get("kind")
        if isinstance(kind, str):
            kwargs["kind"] = self.KIND_NUMBERS.get(kind.strip())
        super().__init__(*args, **kwargs)

    def __str__(self):
        return f"{self.seq} — {self.title}"

    @property
    def kind_code(self):
        """The word the app and the older code use for the stored number."""
        return self.KIND_CODES.get(self.kind, "")

    @property
    def kind_label(self):
        return labels.label(self.KIND_KIND, self.kind) if self.kind else ""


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
