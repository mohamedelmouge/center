from django.db import models


class Device(models.Model):
    """A phone that has talked to this server, as last seen."""

    key = models.CharField("معرّف الجهاز", max_length=80, unique=True)
    name = models.CharField("اسم الجهاز", max_length=120, blank=True)
    version_code = models.IntegerField("رقم النسخة", default=0)
    version_name = models.CharField("اسم النسخة", max_length=40, blank=True)
    pending = models.IntegerField("بانتظار المزامنة", default=0)
    address = models.CharField("العنوان", max_length=60, blank=True)
    last_seen = models.DateTimeField("آخر ظهور", auto_now=True, db_index=True)
    update_asked_at = models.DateTimeField("اتطلب منه تحديث", null=True, blank=True)

    class Meta:
        ordering = ("-last_seen",)
        verbose_name = "جهاز"
        verbose_name_plural = "الأجهزة"

    def __str__(self):
        return self.name or self.key
