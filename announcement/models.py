"""Center announcements: who they are for, when they go out, and who has read them."""
from django.conf import settings
from django.db import models

from center import labels

# Numbers in the database; the words come from center/labels.json.
AUDIENCE_CENTER = 1
AUDIENCE_GROUP = 2
AUDIENCE_STUDENT = 3
AUDIENCE_PARENTS = 4
AUDIENCE_KIND = "announcement_audience"
AUDIENCE_CHOICES = labels.choices(AUDIENCE_KIND)
AUDIENCE_CODES = {1: "center", 2: "group", 3: "student", 4: "parents"}
AUDIENCE_NUMBERS = {code: number for number, code in AUDIENCE_CODES.items()}

STATUS_DRAFT = 1
STATUS_PUBLISHED = 2
STATUS_STOPPED = 3
STATUS_KIND = "announcement_status"
STATUS_CHOICES = labels.choices(STATUS_KIND)
STATUS_CODES = {1: "draft", 2: "published", 3: "stopped"}
STATUS_NUMBERS = {code: number for number, code in STATUS_CODES.items()}


class Announcement(models.Model):
    AUDIENCE_CENTER = AUDIENCE_CENTER
    AUDIENCE_GROUP = AUDIENCE_GROUP
    AUDIENCE_STUDENT = AUDIENCE_STUDENT
    AUDIENCE_PARENTS = AUDIENCE_PARENTS
    STATUS_DRAFT = STATUS_DRAFT
    STATUS_PUBLISHED = STATUS_PUBLISHED
    STATUS_STOPPED = STATUS_STOPPED

    title = models.CharField("العنوان", max_length=160)
    body = models.CharField("النص", max_length=2000, blank=True)
    audience = models.PositiveSmallIntegerField("الجمهور", choices=AUDIENCE_CHOICES, default=AUDIENCE_CENTER, db_index=True)
    group = models.ForeignKey(
        "groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, null=True, blank=True,
        related_name="announcements",
    )
    student = models.ForeignKey(
        "student.Student", verbose_name="الطالب", on_delete=models.CASCADE, null=True, blank=True,
        related_name="announcements",
    )
    status = models.PositiveSmallIntegerField("الحالة", choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True)
    publish_at = models.DateTimeField("وقت النشر", null=True, blank=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="الكاتب", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="announcements",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    updated_at = models.DateTimeField("آخر تعديل", auto_now=True)
    notice = models.OneToOneField(
        "center.Notice", verbose_name="الإشعار القديم", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="announcement",
        help_text="الإشعار اللي بيتعمل تلقائياً لما يتم النشر، علشان تطبيق المدير يفضل شغال زي ما هو.",
    )

    def __init__(self, *args, **kwargs):
        for field, numbers in (("audience", AUDIENCE_NUMBERS), ("status", STATUS_NUMBERS)):
            value = kwargs.get(field)
            if isinstance(value, str):
                kwargs[field] = numbers.get(value, kwargs.get(field))
        super().__init__(*args, **kwargs)

    @property
    def audience_code(self):
        return AUDIENCE_CODES.get(self.audience, "")

    @property
    def status_code(self):
        return STATUS_CODES.get(self.status, "")

    class Meta:
        verbose_name = "إعلان"
        verbose_name_plural = "إعلانات"
        ordering = ("-created_at", "-id")
        indexes = [
            models.Index(fields=["status", "publish_at"], name="idx_ann_status_publish"),
            models.Index(fields=["audience", "group"], name="idx_ann_audience_group"),
        ]

    def __str__(self):
        return self.title

class AnnouncementRead(models.Model):
    """One row per user who has read one announcement."""

    announcement = models.ForeignKey(
        "announcement.Announcement", verbose_name="الإعلان", on_delete=models.CASCADE, related_name="reads"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="الحساب", on_delete=models.CASCADE, related_name="announcement_reads"
    )
    read_at = models.DateTimeField("وقت القراءة", auto_now_add=True)

    class Meta:
        verbose_name = "قراءة إعلان"
        verbose_name_plural = "قراءات الإعلانات"
        constraints = [
            models.UniqueConstraint(fields=["announcement", "user"], name="uniq_announcement_read"),
        ]
