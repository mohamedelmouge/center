from django.db import models

class Reference(models.Model):
    """Lookup rows kept in the database (weekday names, month names)."""

    KIND_WEEKDAY = "weekday"
    KIND_MONTH = "month"

    kind = models.CharField("النوع", max_length=20)
    key = models.CharField("المفتاح", max_length=10)
    label = models.CharField("الاسم", max_length=60)
    sort = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("kind", "sort")
        verbose_name = "بيان مرجعي"
        verbose_name_plural = "بيانات مرجعية"
        constraints = [
            models.UniqueConstraint(fields=["kind", "key"], name="uniq_reference_kind_key")
        ]

    def __str__(self):
        return self.label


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


class Stage(models.Model):
    name = models.CharField("المرحلة", max_length=80)
    sort = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("sort", "id")
        verbose_name = "مرحلة"
        verbose_name_plural = "المراحل"

    def __str__(self):
        return self.name
