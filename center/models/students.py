from center.models.choices import SCHOOL_GRADES, SCHOOL_STAGE_CHOICES
from decimal import Decimal

from django.conf import settings
from django.db import models

from center.models.groups import Group

class Student(models.Model):
    PAY_MONTH = "month"
    PAY_SESSION = "session"
    PAY_CHOICES = [(PAY_MONTH, "شهري"), (PAY_SESSION, "بالحصة")]

    STAGE_PRIMARY = "primary"
    STAGE_PREP = "prep"
    STAGE_SECONDARY = "secondary"
    SCHOOL_STAGE_CHOICES = SCHOOL_STAGE_CHOICES

    code = models.CharField("الكود", max_length=30, unique=True)
    name = models.CharField("الاسم", max_length=120)
    school_stage = models.CharField(
        "المرحلة الدراسية",
        max_length=10,
        choices=SCHOOL_STAGE_CHOICES,
        blank=True,
        help_text="ابتدائي / إعدادي / ثانوي. اختيارية، والطلاب القدام بيفضلوا فاضيين.",
    )
    school_grade = models.CharField(
        "السنة الدراسية",
        max_length=2,
        blank=True,
        help_text="السنة جوه المرحلة: 1 لـ6 في الابتدائي، و1 لـ3 في الإعدادي والثانوي.",
    )
    group = models.ForeignKey("center.Group", verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="students")
    phone = models.CharField("موبايل الطالب", max_length=30, blank=True)
    guardian_phone = models.CharField("موبايل ولي الأمر", max_length=30, blank=True)
    pay_type = models.CharField("نوع الدفع", max_length=10, choices=PAY_CHOICES, default=PAY_MONTH)
    session_price = models.DecimalField("قيمة الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))
    monthly_fee = models.DecimalField("اشتراك الشهر", max_digits=10, decimal_places=2, default=Decimal("0"))
    paid_through = models.CharField("مدفوع حتى شهر", max_length=7, blank=True, help_text="YYYY-MM")
    active = models.BooleanField("نشط", default=True)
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

    def __str__(self):
        return self.name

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

    @property
    def monthly_due(self):
        """What this student's month costs in total: every subject added up."""
        rows = self.enrollments.filter(active=True).select_related("group")
        if not rows.exists():
            return self.main_due
        return sum((row.due for row in rows), Decimal("0"))

    @property
    def main_due(self):
        """The main subject's price: his own amount, else the subject's price."""
        if self.monthly_fee:
            return self.monthly_fee
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return Decimal("0")

    def save(self, *args, **kwargs):
        """Every student is enrolled in his main subject, whoever created him.

        The web form and the app write the enrollments themselves; this is the
        safety net for a client built before subjects existed, so a student it
        adds is never invisible on the group's own screen.
        """
        super().save(*args, **kwargs)
        if not self.group_id:
            return
        enrollment, _created = Enrollment.objects.get_or_create(
            student=self, group_id=self.group_id
        )
        # his own amount, when it differs from the subject's price, is the
        # amount his main subject's month costs him.
        own = self.monthly_fee or Decimal("0")
        if own and self.group and own != self.group.monthly_fee and enrollment.fee is None:
            enrollment.fee = own
            enrollment.save(update_fields=["fee"])


class Enrollment(models.Model):
    """A student sits in this group.

    A student can be in more than one group - one per subject he actually attends -
    and each of those is what the barcode ``<student code>#<group code>`` means.
    ``Student.group`` stays as the main group so the fee and report code keeps
    working unchanged.

    The month is paid per subject, so the amount of this student's subscription
    in this subject lives here when it differs from the subject's own price.
    """

    student = models.ForeignKey("center.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="enrollments"
    )
    group = models.ForeignKey("center.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="enrollments"
    )
    fee = models.DecimalField(
        "اشتراك الطالب في المادة",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="اتركه فاضي والمادة تاخد اشتراكها اللي في إعدادات المجموعة.",
    )
    active = models.BooleanField("مفعّل", default=True)
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    class Meta:
        ordering = ("student", "group")
        verbose_name = "تسجيل في مجموعة"
        verbose_name_plural = "تسجيلات المجموعات"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "group"], name="uniq_enrollment_student_group"
            )
        ]

    def __str__(self):
        return f"{self.student} — {self.group}"

    @property
    def barcode(self):
        return f"{self.student.code}#{self.group.code}"

    @property
    def due(self):
        """What this student pays for this subject's month."""
        if self.fee is not None:
            return self.fee
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return self.student.monthly_fee or Decimal("0")
