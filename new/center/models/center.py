from django.db import models


class Center(models.Model):
    """The center's own settings. A single row, created on first use."""

    name = models.CharField("اسم السنتر", max_length=120, blank=True)
    owner = models.CharField("اسم المدير", max_length=120, blank=True)
    currency = models.CharField("العملة", max_length=20, blank=True)
    code_start = models.PositiveIntegerField("أول كود للطلاب", default=1001)
    phone_code = models.CharField("كود الدولة للموبايل", max_length=6, default="20")
    demo_data = models.BooleanField("بيانات تجريبية محمّلة", default=False)
    api_base = models.CharField(
        "عنوان السيرفر للتطبيق",
        max_length=120,
        default="http://192.168.1.6:8000",
        blank=True,
        help_text="العنوان اللي التطبيق بيكلم بيه السيرفر. التطبيق بياخده من هنا بس، ومفيش خانة لتغييره على الموبايل.",
    )

    class Meta:
        verbose_name = "بيانات السنتر"
        verbose_name_plural = "بيانات السنتر"

    def __str__(self):
        return self.name or "بيانات السنتر"

    @classmethod
    def get(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj
