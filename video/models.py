"""Videos: a lesson lives on YouTube as unlisted, and the server keeps only its id.

An unlisted link plays for anyone who has it, so the link is never put in a
payload a student is not entitled to: access is decided by the subject the video
belongs to. A local file stays possible, so nothing that already exists breaks.
"""
from django.db import models

from center import labels

# Numbers in the database; the words come from center/labels.json.
SOURCE_YOUTUBE = 1
SOURCE_FILE = 2
SOURCE_LINK = 3
SOURCE_KIND = "video_source"
SOURCE_CHOICES = labels.choices(SOURCE_KIND)
SOURCE_CODES = {SOURCE_YOUTUBE: "youtube", SOURCE_FILE: "file", SOURCE_LINK: "link"}
SOURCE_NUMBERS = {code: number for number, code in SOURCE_CODES.items()}


class Video(models.Model):
    title = models.CharField("العنوان", max_length=160)
    note = models.CharField("وصف قصير", max_length=200, blank=True)
    group = models.ForeignKey(
        "groupe.Group",
        verbose_name="المادة / المجموعة",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="videos",
        help_text="فاضي = لكل الطلبة. لو محدد، بيوصل لطلبة المادة دي وأولياء أمورهم بس.",
    )
    source = models.PositiveSmallIntegerField("المصدر", choices=SOURCE_CHOICES, default=SOURCE_YOUTUBE, db_index=True)
    youtube_id = models.CharField("معرّف يوتيوب", max_length=32, blank=True, db_index=True)
    url = models.URLField("لينك خارجي", max_length=500, blank=True)
    file = models.FileField("ملف", upload_to="videos/", blank=True)
    active = models.BooleanField("ظاهر للطلبة", default=True, db_index=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)
    created_by = models.ForeignKey(
        "auth.User", verbose_name="أضافه", on_delete=models.SET_NULL, null=True, blank=True, related_name="videos"
    )

    def __init__(self, *args, **kwargs):
        source = kwargs.get("source")
        if isinstance(source, str):
            kwargs["source"] = SOURCE_NUMBERS.get(source, SOURCE_YOUTUBE)
        super().__init__(*args, **kwargs)

    @property
    def source_code(self):
        """The word the app and the old code use for the stored number."""
        return SOURCE_CODES.get(self.source, "")

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "فيديو"
        verbose_name_plural = "فيديوهات الطلبة"
        indexes = [models.Index(fields=["active", "group"], name="idx_video_active_group")]

    def __str__(self):
        return self.title

    @property
    def watch_url(self):
        """The link the phone opens. Empty when the video is a local file."""
        if self.youtube_id:
            return f"https://www.youtube.com/watch?v={self.youtube_id}"
        return self.url

    @property
    def embed_url(self):
        """Privacy-friendly embed URL for the in-app player."""
        if self.youtube_id:
            return f"https://www.youtube-nocookie.com/embed/{self.youtube_id}"
        return ""


class VideoGrant(models.Model):
    """A permanent right to watch one video.

    Written the first time a student is entitled to it — while he is enrolled in
    the subject — and never removed. Leaving the subject or letting the
    subscription lapse does not take away what he already had; it only stops new
    videos of that subject from being granted.
    """

    student = models.ForeignKey(
        "student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="video_grants"
    )
    video = models.ForeignKey(
        "video.Video", verbose_name="الفيديو", on_delete=models.PROTECT, related_name="grants"
    )
    granted_at = models.DateTimeField("وقت المنح", auto_now_add=True)

    class Meta:
        verbose_name = "حق مشاهدة"
        verbose_name_plural = "حقوق المشاهدة"
        ordering = ("-granted_at",)
        constraints = [models.UniqueConstraint(fields=["student", "video"], name="uniq_video_grant")]
        indexes = [models.Index(fields=["student", "video"], name="idx_grant_student_video")]
