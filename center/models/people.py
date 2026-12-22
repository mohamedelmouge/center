from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Teacher(models.Model):
    name = models.CharField("الاسم", max_length=120)
    subject = models.CharField("المادة", max_length=80, blank=True)
    phone = models.CharField("الموبايل", max_length=30, blank=True)
    session_pay = models.DecimalField("أجر الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("name",)
        verbose_name = "مدرس"
        verbose_name_plural = "المدرسون"

    def __str__(self):
        return self.name


class Assistant(models.Model):
    """An account that works the counter: attendance and collecting, nothing else.

    The manager creates it from the accounts screen and can point it at the
    classes that assistant works on. An empty list means every class. What the
    account may do is decided in the API, not here: attendance, a scanned card
    to collect a subscription, and the read-only student and class lists.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="assistant_profile",
    )
    groups = models.ManyToManyField("center.Group",
        verbose_name="الفصول",
        blank=True,
        related_name="assistants",
        help_text="الفصول اللي المساعد بيشتغل عليها. من غير اختيار = كل الفصول.",
    )
    shift_start = models.TimeField(
        "بداية الشغل",
        null=True,
        blank=True,
        help_text="لو محدد، أي حضور بعده بيتحسب تأخير. سيبه فاضي = من غير حساب تأخير.",
    )
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        verbose_name = "مساعد"
        verbose_name_plural = "المساعدون"

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def group_ids(self):
        return set(self.groups.values_list("pk", flat=True))

    def sees_group(self, group):
        """Every class when nothing was picked, otherwise only the picked ones."""
        ids = self.group_ids()
        if not ids:
            return True
        return group is not None and group.pk in ids


class AssistantShift(models.Model):
    """One stretch of work: the moment the assistant pressed حضور and انصراف.

    A day can hold more than one row — he goes home and comes back. ``work_date``
    is the local calendar day of the check-in, so the log and the monthly figure
    follow the clock on the wall, not UTC. A row with no check-out is still open:
    the assistant forgot to press انصراف, and the month figure says so instead
    of inventing an end time.
    """

    assistant = models.ForeignKey("center.Assistant",
        verbose_name="المساعد",
        on_delete=models.CASCADE,
        related_name="shifts",
    )
    work_date = models.DateField("اليوم", db_index=True)
    checked_in_at = models.DateTimeField("وقت الحضور")
    checked_out_at = models.DateTimeField("وقت الانصراف", null=True, blank=True)
    device = models.CharField("الجهاز", max_length=60, blank=True)
    note = models.CharField("ملاحظة", max_length=200, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-work_date", "-checked_in_at")
        verbose_name = "حضور مساعد"
        verbose_name_plural = "حضور المساعدين"
        indexes = [models.Index(fields=["assistant", "work_date"], name="shift_assist_day")]

    def __str__(self):
        return f"{self.assistant} — {self.work_date}"

    @property
    def is_open(self):
        return self.checked_out_at is None

    def minutes(self):
        """Minutes between the two presses; 0 while the row is still open."""
        if self.checked_in_at is None or self.checked_out_at is None:
            return 0
        return max(0, int((self.checked_out_at - self.checked_in_at).total_seconds() // 60))

    def in_clock(self):
        return timezone.localtime(self.checked_in_at).strftime("%H:%M")

    def out_clock(self):
        if self.checked_out_at is None:
            return ""
        return timezone.localtime(self.checked_out_at).strftime("%H:%M")


class AssistantMonthNotice(models.Model):
    """One row per assistant per month: the month-end notice was already sent.

    The notice itself lives in ``Notice`` like every other message the app
    shows. This row is what stops the same month from being announced twice
    when the manager opens the app ten times on the first day.
    """

    assistant = models.ForeignKey("center.Assistant",
        verbose_name="المساعد",
        on_delete=models.CASCADE,
        related_name="month_notices",
    )
    month = models.CharField("الشهر", max_length=7)
    notice = models.ForeignKey(
        "Notice",
        verbose_name="الإشعار",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assistant_months",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-month",)
        verbose_name = "إشعار شهر مساعد"
        verbose_name_plural = "إشعارات شهور المساعدين"
        constraints = [
            models.UniqueConstraint(fields=["assistant", "month"], name="one_notice_per_assistant_month")
        ]

    def __str__(self):
        return f"{self.assistant} — {self.month}"


# Imported last: these two model modules refer to each other.


# Imported last: these modules use each other.
from center.models.groups import Group
