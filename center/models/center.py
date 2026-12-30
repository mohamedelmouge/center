from django.db import models


class Center(models.Model):
    """The center's own settings. A single row, created on first use."""

    name = models.CharField("اسم السنتر", max_length=120, blank=True)
    owner = models.CharField("اسم المدير", max_length=120, blank=True)
    currency = models.CharField("العملة", max_length=20, blank=True)
    code_start = models.PositiveIntegerField("أول كود للطلاب", default=1001)
    phone_code = models.CharField("كود الدولة للموبايل", max_length=6, default="20")
    demo_data = models.BooleanField("بيانات تجريبية محمّلة", default=False)
    demo_password = models.CharField(
        "كلمة مرور الحسابات التجريبية",
        max_length=40,
        blank=True,
        help_text="بتتولد مع البيانات التجريبية، وبتظهر للمدير في شاشة الحسابات.",
    )
    api_base = models.CharField(
        "عنوان السيرفر للتطبيق",
        max_length=120,
        default="http://192.168.1.6:8000",
        blank=True,
        help_text="العنوان اللي التطبيق بيكلم بيه السيرفر. التطبيق بياخده من هنا بس، ومفيش خانة لتغييره على الموبايل.",
    )

    palette = models.CharField(
        "لوحة الألوان",
        max_length=40,
        default="calm-blue",
        blank=True,
        help_text="اسم لوحة جاهزة، أو custom لو المدير اختار ألوانه بنفسه.",
    )
    color_primary = models.CharField("اللون الأساسي", max_length=7, blank=True)
    color_accent = models.CharField("اللون التاني", max_length=7, blank=True)
    color_surface = models.CharField("لون الكروت", max_length=7, blank=True)
    color_background = models.CharField("لون خلفية الصفحة", max_length=7, blank=True)

    logo_name = models.CharField("ملف اللوجو", max_length=120, blank=True)
    logo_small_name = models.CharField("اللوجو الصغير", max_length=120, blank=True)
    logo_large_name = models.CharField("اللوجو الكبير", max_length=120, blank=True)

    # The copy on Drive, which is the one the screens use. The two files on this
    # server are only kept while Drive has not taken them.
    logo_drive_small_id = models.CharField("ملف اللوجو الصغير على الدرايف", max_length=120, blank=True)
    logo_drive_large_id = models.CharField("ملف اللوجو الكبير على الدرايف", max_length=120, blank=True)
    logo_drive_small_url = models.URLField("لينك اللوجو الصغير", max_length=300, blank=True)
    logo_drive_large_url = models.URLField("لينك اللوجو الكبير", max_length=300, blank=True)
    logo_drive_saved_at = models.DateTimeField("وقت الحفظ على الدرايف", null=True, blank=True)
    logo_drive_error = models.CharField("سبب فشل الرفع على الدرايف", max_length=300, blank=True)

    class Meta:
        verbose_name = "بيانات السنتر"
        verbose_name_plural = "بيانات السنتر"

    def __str__(self):
        return self.name or "بيانات السنتر"

    @classmethod
    def get(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj
