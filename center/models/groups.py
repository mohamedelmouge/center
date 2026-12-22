from center.models.choices import SCHOOL_GRADES, SCHOOL_STAGE_CHOICES
from decimal import Decimal

from django.db import models

from center.models.center import Reference
from center.models.center import Stage

class Group(models.Model):
    name = models.CharField("اسم المجموعة", max_length=120)
    code = models.CharField(
        "كود المجموعة",
        max_length=12,
        unique=True,
        blank=True,
        help_text="بيتحط في باركود الطالب بعد #، مثال 1001#G3. حروف وأرقام إنجليزي، من غير #.",
    )
    stage = models.ForeignKey("center.Stage", verbose_name="المرحلة", on_delete=models.SET_NULL, null=True, blank=True)
    school_stage = models.CharField(
        "المرحلة الدراسية",
        max_length=10,
        choices=SCHOOL_STAGE_CHOICES,
        blank=True,
        help_text="ابتدائي / إعدادي / ثانوي. اختيارية.",
    )
    school_grade = models.CharField(
        "السنة الدراسية",
        max_length=2,
        blank=True,
        help_text="السنة جوه المرحلة: 1 لـ6 في الابتدائي، و1 لـ3 في الإعدادي والثانوي.",
    )
    teacher = models.ForeignKey("center.Teacher", verbose_name="المدرس", on_delete=models.SET_NULL, null=True, blank=True, related_name="groups")
    sessions_per_month = models.PositiveIntegerField("حصص الشهر", default=8)
    session_price = models.DecimalField("سعر الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))
    monthly_fee = models.DecimalField("اشتراك الشهر", max_digits=10, decimal_places=2, default=Decimal("0"))
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "مجموعة"
        verbose_name_plural = "المجموعات"

    def __str__(self):
        return self.name

    # The timetable lives in Schedule (one row per weekly lesson). These read it
    # so every screen shows the schedule without keeping a copy of it.
    def schedule_rows(self):
        return list(self.schedule.select_related("weekday").order_by("weekday__sort", "time"))

    def weekday_keys(self):
        return [row.weekday.key for row in self.schedule_rows()]

    def weekday_labels(self):
        return [row.weekday.label for row in self.schedule_rows()]

    @property
    def time(self):
        """Earliest lesson of the week, so old screens keep working."""
        rows = [row.time for row in self.schedule_rows() if row.time]
        return min(rows) if rows else None

    def schedule_text(self):
        return " · ".join(
            (row.weekday.label + " " + (row.time.strftime("%H:%M") if row.time else "")).strip()
            for row in self.schedule_rows()
        )

    def school_grade_label(self):
        for value, label in SCHOOL_GRADES.get(self.school_stage, []):
            if value == self.school_grade:
                return label
        return ""

    def school_label(self):
        """«الثانية الثانوي» أو المرحلة لوحدها، وفاضي لو مفيش حاجة."""
        return self.school_grade_label() or self.get_school_stage_display() or ""

    @classmethod
    def next_code(cls):
        """A short unused code: G1, G2, ... It is the part after # in a card barcode."""
        taken = set(cls.objects.values_list("code", flat=True))
        number = 1
        while f"G{number}" in taken:
            number += 1
        return f"G{number}"

    def save(self, *args, **kwargs):
        # Every group needs a code, because every card barcode ends with one.
        if not self.code:
            self.code = Group.next_code()
            update_fields = kwargs.get("update_fields")
            if update_fields:
                kwargs["update_fields"] = set(update_fields) | {"code"}
        super().save(*args, **kwargs)


class Schedule(models.Model):
    """One weekly lesson of one group.

    A group is a subject for one stage, and the center runs two lessons of every
    subject a week, so a group normally has exactly two rows here. The day and
    the time live in this table only; nothing else keeps a copy of them.
    """

    group = models.ForeignKey("center.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="schedule"
    )
    weekday = models.ForeignKey("center.Reference",
        verbose_name="اليوم",
        on_delete=models.PROTECT,
        related_name="schedule_rows",
        limit_choices_to={"kind": Reference.KIND_WEEKDAY},
    )
    time = models.TimeField("الميعاد", null=True, blank=True)
    room = models.CharField("القاعة", max_length=40, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("group", "weekday__sort", "time")
        verbose_name = "ميعاد حصة"
        verbose_name_plural = "مواعيد الحصص"
        constraints = [
            models.UniqueConstraint(fields=["group", "weekday"], name="uniq_schedule_group_day")
        ]

    def __str__(self):
        return f"{self.group} — {self.weekday.label}"


# Imported last: these two model modules refer to each other.


# Imported last: these modules use each other.
from center.models.people import Teacher
