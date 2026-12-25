from center.choices import SCHOOL_GRADES, SCHOOL_STAGE_CHOICES, SCHOOL_STAGE_CODES, SCHOOL_STAGE_NUMBERS
from decimal import Decimal
from django.db import models

from groupe.models.subject import Subject


class GroupQuerySet(models.QuerySet):
    """Queries that say ``name`` read the subject's name.

    The name lives in groupe_subject now, but every screen and test still asks
    for it as the class's name, so the lookup is translated here once.
    """

    @staticmethod
    def _rewrite(kwargs):
        out = {}
        for key, value in kwargs.items():
            if key == "name":
                key = "subject__name"
            elif key.startswith("name__"):
                key = "subject__name__" + key[len("name__"):]
            out[key] = value
        return out

    def filter(self, *args, **kwargs):
        return super().filter(*args, **self._rewrite(kwargs))

    def exclude(self, *args, **kwargs):
        return super().exclude(*args, **self._rewrite(kwargs))

    def get(self, *args, **kwargs):
        return super().get(*args, **self._rewrite(kwargs))

    def order_by(self, *fields):
        return super().order_by(*[("subject__name" if f == "name" else f) for f in fields])

    def create(self, **kwargs):
        name = kwargs.pop("name", None)
        if name is not None:
            kwargs.setdefault("subject", Subject.for_name(name))
        return super().create(**kwargs)


class Group(models.Model):
    # The name of the subject lives once, in Subject; this row points at it by
    # number. ``name`` reads it back, so every screen keeps showing words.
    subject = models.ForeignKey(
        Subject, verbose_name="المادة", on_delete=models.PROTECT, related_name="groups"
    )
    code = models.CharField(
        "كود المجموعة",
        max_length=12,
        unique=True,
        blank=True,
        help_text="بيتحط في باركود الطالب بعد #، مثال 1001#G3. حروف وأرقام إنجليزي، من غير #.",
    )
    stage = models.ForeignKey("center.Stage", verbose_name="المرحلة", on_delete=models.SET_NULL, null=True, blank=True)
    school_stage = models.PositiveSmallIntegerField(
        "المرحلة الدراسية",
        choices=SCHOOL_STAGE_CHOICES,
        null=True,
        blank=True,
        help_text="ابتدائي / إعدادي / ثانوي. اختيارية.",
    )
    school_grade = models.PositiveSmallIntegerField(
        "السنة الدراسية",
        null=True,
        blank=True,
        help_text="السنة جوه المرحلة: 1 لـ6 في الابتدائي، و1 لـ3 في الإعدادي والثانوي.",
    )
    teacher = models.ForeignKey("teacher.Teacher", verbose_name="المدرس", on_delete=models.SET_NULL, null=True, blank=True, related_name="groups")
    # What one month of this subject costs. The price lives here and nowhere
    # else: the student row used to carry its own copy, which meant the same
    # month could cost two different things depending on which screen asked.
    # Billing is monthly only, so there is no per-lesson price.
    sessions_per_month = models.PositiveIntegerField("حصص الشهر", default=8)
    monthly_fee = models.DecimalField("اشتراك الشهر", max_digits=10, decimal_places=2, default=Decimal("0"))
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    objects = GroupQuerySet.as_manager()

    class Meta:
        ordering = ("subject__name",)
        verbose_name = "مجموعة"
        verbose_name_plural = "المجموعات"

    def __init__(self, *args, **kwargs):
        # A caller that passes a name gets the subject row for it, so code and
        # fixtures keep saying ``Group(name="رياضيات")`` while the table stores
        # the number. The stage and year take the word too.
        name = kwargs.pop("name", None)
        if isinstance(kwargs.get("school_stage"), str):
            text = kwargs["school_stage"].strip()
            kwargs["school_stage"] = SCHOOL_STAGE_NUMBERS.get(text) or (int(text) if text.isdigit() else None)
        if isinstance(kwargs.get("school_grade"), str):
            text = str(kwargs["school_grade"]).strip()
            kwargs["school_grade"] = int(text) if text.isdigit() else None
        super().__init__(*args, **kwargs)
        if name is not None and not self.subject_id:
            self.subject = Subject.for_name(name)

    @property
    def school_stage_code(self):
        """The word the app uses for the stored stage number."""
        return SCHOOL_STAGE_CODES.get(self.school_stage, "")

    @property
    def name(self):
        return self.subject.name if self.subject_id else ""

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
        # A stage or year set as text on the way in becomes the number that is
        # stored, so no caller has to know the dictionary.
        if isinstance(self.school_stage, str):
            text = self.school_stage.strip()
            self.school_stage = SCHOOL_STAGE_NUMBERS.get(text) or (int(text) if text.isdigit() else None)
        if isinstance(self.school_grade, str):
            text = self.school_grade.strip()
            self.school_grade = int(text) if text.isdigit() else None
        # Every group needs a code, because every card barcode ends with one.
        if not self.code:
            self.code = Group.next_code()
            update_fields = kwargs.get("update_fields")
            if update_fields:
                kwargs["update_fields"] = set(update_fields) | {"code"}
        super().save(*args, **kwargs)
