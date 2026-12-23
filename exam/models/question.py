"""One question in the center's bank, with the answer it is graded against."""
from decimal import Decimal

from django.db import models

MCQ = "mcq"
TRUE_FALSE = "true_false"
SHORT = "short"
KIND_CHOICES = [
    (MCQ, "اختيار من متعدد"),
    (TRUE_FALSE, "صح أو خطأ"),
    (SHORT, "إجابة قصيرة"),
]

# The two kinds a machine can grade; a short answer needs the teacher.
AUTO_KINDS = (MCQ, TRUE_FALSE)


class Question(models.Model):
    """A question that can be put on any number of exams.

    The answer lives here, never on the paper: an exam that is being sat sends
    the questions without it, so a student who inspects the traffic finds
    nothing to copy.
    """

    group = models.ForeignKey(
        "groupe.Group", verbose_name="المجموعة", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="questions",
    )
    teacher = models.ForeignKey(
        "teacher.Teacher", verbose_name="المدرس", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="questions",
    )
    text = models.TextField("نص السؤال")
    kind = models.CharField("النوع", max_length=12, choices=KIND_CHOICES, default=MCQ)
    choices = models.JSONField("الاختيارات", default=list, blank=True)
    answer = models.CharField("الإجابة الصحيحة", max_length=400, blank=True)
    points = models.DecimalField("الدرجة", max_digits=5, decimal_places=2, default=Decimal("1"))
    active = models.BooleanField("متاح", default=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "سؤال"
        verbose_name_plural = "بنك الأسئلة"
        indexes = [models.Index(fields=["group", "active"], name="idx_question_group_active")]

    def __str__(self):
        return self.text[:60]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.kind == MCQ and len([c for c in (self.choices or []) if str(c).strip()]) < 2:
            raise ValidationError({"choices": "سؤال الاختيار محتاج اختيارين على الأقل."})
        if self.kind in AUTO_KINDS and not str(self.answer or "").strip():
            raise ValidationError({"answer": "السؤال ده بيتصحح لوحده، فلازم تكون الإجابة مكتوبة."})

    def correct(self, given):
        """True when the student's answer is the right one."""
        mine = str(given or "").strip()
        right = str(self.answer or "").strip()
        if not right:
            return False
        if self.kind == TRUE_FALSE:
            return _as_bool(mine) == _as_bool(right)
        if self.kind == MCQ:
            return mine == right
        return mine.casefold() == right.casefold()


def _as_bool(value):
    return str(value).strip().casefold() in ("true", "1", "صح", "نعم", "yes", "t")
