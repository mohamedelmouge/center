"""Center announcements: who they are for, when they go out, and who has read them."""
from django.conf import settings
from django.db import models
from django.utils import timezone

AUDIENCE_CENTER = "center"
AUDIENCE_GROUP = "group"
AUDIENCE_STUDENT = "student"
AUDIENCE_PARENTS = "parents"
AUDIENCE_CHOICES = [
    (AUDIENCE_CENTER, "السنتر كله"),
    (AUDIENCE_GROUP, "مجموعة / مادة"),
    (AUDIENCE_STUDENT, "طالب واحد"),
    (AUDIENCE_PARENTS, "أولياء الأمور فقط"),
]

STATUS_DRAFT = "draft"
STATUS_PUBLISHED = "published"
STATUS_STOPPED = "stopped"
STATUS_CHOICES = [
    (STATUS_DRAFT, "مسودة"),
    (STATUS_PUBLISHED, "منشور"),
    (STATUS_STOPPED, "متوقف"),
]


class Announcement(models.Model):
    title = models.CharField("العنوان", max_length=160)
    body = models.CharField("النص", max_length=2000, blank=True)
    audience = models.CharField("الجمهور", max_length=10, choices=AUDIENCE_CHOICES, default=AUDIENCE_CENTER, db_index=True)
    group = models.ForeignKey(
        "groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, null=True, blank=True,
        related_name="announcements",
    )
    student = models.ForeignKey(
        "student.Student", verbose_name="الطالب", on_delete=models.CASCADE, null=True, blank=True,
        related_name="announcements",
    )
    status = models.CharField("الحالة", max_length=10, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True)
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

    @property
    def is_live(self):
        if self.status != STATUS_PUBLISHED:
            return False
        return self.publish_at is None or self.publish_at <= timezone.now()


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
