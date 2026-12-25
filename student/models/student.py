from center.choices import SCHOOL_GRADES, SCHOOL_STAGE_CHOICES, SCHOOL_STAGE_CODES, SCHOOL_STAGE_NUMBERS
from decimal import Decimal
from django.conf import settings
from django.db import models


class Student(models.Model):
    # Numbers in the database; the words come from center/labels.json.
    STAGE_PRIMARY = 1
    STAGE_PREP = 2
    STAGE_SECONDARY = 3
    SCHOOL_STAGE_CHOICES = SCHOOL_STAGE_CHOICES

    code = models.CharField("الكود", max_length=30, unique=True)
    name = models.CharField("الاسم", max_length=120, db_index=True)
    school_stage = models.PositiveSmallIntegerField(
        "المرحلة الدراسية",
        choices=SCHOOL_STAGE_CHOICES,
        null=True,
        blank=True,
        db_index=True,
        help_text="ابتدائي / إعدادي / ثانوي. اختيارية، والطلاب القدام بيفضلوا فاضيين.",
    )
    school_grade = models.PositiveSmallIntegerField(
        "السنة الدراسية",
        null=True,
        blank=True,
        db_index=True,
        help_text="السنة جوه المرحلة: 1 لـ6 في الابتدائي، و1 لـ3 في الإعدادي والثانوي.",
    )
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="students")
    phone = models.CharField("موبايل الطالب", max_length=30, blank=True, db_index=True)
    guardian_phone = models.CharField(
        "موبايل ولي الأمر", max_length=30, blank=True, db_index=True
    )
    paid_through = models.CharField("مدفوع حتى شهر", max_length=7, blank=True, help_text="YYYY-MM")
    active = models.BooleanField("نشط", default=True, db_index=True)
    # The central account this student came from, when he joined through the
    # platform rather than being typed in at the counter. Empty for a walk-in.
    central_id = models.PositiveIntegerField(
        "حساب المنصة", null=True, blank=True, db_index=True
    )
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="حساب الدخول",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_profile",
        help_text="حساب الدخول اللي الطالب بيدخل بيه على نسخته. من غير حساب، الطالب مش بيقدر يدخل.",
    )
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "طالب"
        verbose_name_plural = "الطلاب"
        indexes = [
            # the stage and the year are always filtered together
            models.Index(fields=["school_stage", "school_grade"], name="student_stage_grade"),
        ]

    def __str__(self):
        return self.name

    def __init__(self, *args, **kwargs):
        # Callers that still say school_stage="secondary" / school_grade="3" get
        # the numbers for them.
        if "school_stage" in kwargs and isinstance(kwargs["school_stage"], str):
            text = kwargs["school_stage"].strip()
            kwargs["school_stage"] = SCHOOL_STAGE_NUMBERS.get(text) or (int(text) if text.isdigit() else None)
        if "school_grade" in kwargs and isinstance(kwargs["school_grade"], str):
            text = kwargs["school_grade"].strip()
            kwargs["school_grade"] = int(text) if text.isdigit() else None
        super().__init__(*args, **kwargs)

    @property
    def school_stage_code(self):
        """The word the app uses for the stored stage number."""
        return SCHOOL_STAGE_CODES.get(self.school_stage, "")

    def school_grade_label(self):
        """The grade's name inside its stage, or empty when not set."""
        for value, label in SCHOOL_GRADES.get(self.school_stage, []):
            if value == self.school_grade:
                return label
        return ""

    def school_label(self):
        """«الثانية الثانوي» or just «ثانوي» or empty, for lists and filters."""
        return self.school_grade_label() or self.get_school_stage_display() or ""

    def initial(self):
        return (self.name or "?").strip()[:1]

    def groups_list(self):
        """The subjects this student is enrolled in, the main one first.

        ``Student.group`` is the main subject (the one a plain card without
        ``#`` marks). The enrollments are the subjects he actually attends, and
        every screen that lists a group's students reads them.
        """
        rows = [
            row.group
            for row in self.enrollments.all()
            if row.active and row.group_id
        ]
        if not rows and self.group_id:
            return [self.group]
        return rows

    def active_enrollments(self):
        """His active subjects, from a prefetch when the screen already read them.

        A list that shows thirty students asks this thirty times; reading it
        again from the database each time is what made that list slow.
        """
        cached = getattr(self, "_prefetched_objects_cache", {}).get("enrollments")
        if cached is not None:
            return [row for row in cached if row.active]
        return list(self.enrollments.filter(active=True).select_related("group"))

    @property
    def monthly_due(self):
        """What this student's month costs in total: every subject added up."""
        rows = self.active_enrollments()
        if not rows:
            return self.main_due
        return sum((row.due for row in rows), Decimal("0"))

    @property
    def main_due(self):
        """What his main subject's month costs: the subject's own price."""
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return Decimal("0")

    def save(self, *args, **kwargs):
        """Every student is enrolled in his main subject, whoever created him.

        The web form and the app write the enrollments themselves; this is the
        safety net for a client built before subjects existed, so a student it
        adds is never invisible on the group's own screen.
        """
        if isinstance(self.school_stage, str):
            text = self.school_stage.strip()
            self.school_stage = SCHOOL_STAGE_NUMBERS.get(text) or (int(text) if text.isdigit() else None)
        if isinstance(self.school_grade, str):
            text = self.school_grade.strip()
            self.school_grade = int(text) if text.isdigit() else None
        super().save(*args, **kwargs)
        if not self.group_id:
            return
        from .enrollment import Enrollment
        Enrollment.objects.get_or_create(student=self, group_id=self.group_id)
