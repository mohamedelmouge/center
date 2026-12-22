from django.conf import settings
from django.db import models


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
    device = models.ForeignKey(
        "api.Device",
        verbose_name="الجهاز",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="tokens",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    last_used_at = models.DateTimeField("آخر استخدام", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "مفتاح تطبيق"
        verbose_name_plural = "مفاتيح التطبيق"

    def __str__(self):
        return f"{self.user} — {self.created_at:%Y-%m-%d %H:%M}"
