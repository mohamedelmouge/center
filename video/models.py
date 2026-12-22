from django.db import models


class Video(models.Model):
    """A video the center shares with its students.

    The center pastes a link (YouTube, Drive, anything that plays in a browser)
    and it shows up in the student app on every phone without touching a phone:
    the list lives here, the app reads it, and the video itself is played by the
    phone's own browser or player, never inside this app.
    """

    title = models.CharField("العنوان", max_length=160)
    url = models.URLField("اللينك", max_length=500)
    note = models.CharField("وصف قصير", max_length=200, blank=True)
    active = models.BooleanField("ظاهر للطلبة", default=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "فيديو"
        verbose_name_plural = "فيديوهات الطلبة"

    def __str__(self):
        return self.title
