"""One question in the center's bank, with the answer it is graded against."""
from decimal import Decimal

from django.db import models

from center import labels

# Numbers in the database; the words come from center/labels.json.
MCQ = 1
TRUE_FALSE = 2
SHORT = 3
KIND_KIND = "question_kind"
KIND_CHOICES = labels.choices(KIND_KIND)
KIND_CODES = {MCQ: "mcq", TRUE_FALSE: "true_false", SHORT: "short"}
KIND_NUMBERS = {code: number for number, code in KIND_CODES.items()}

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
    kind = models.PositiveSmallIntegerField("النوع", choices=KIND_CHOICES, default=MCQ)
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

    def __init__(self, *args, **kwargs):
        kind = kwargs.get("kind")
        if isinstance(kind, str):
            kwargs["kind"] = KIND_NUMBERS.get(kind, MCQ)
        super().__init__(*args, **kwargs)

    @property
    def kind_code(self):
        """The word the app and the templates use for the stored number."""
        return KIND_CODES.get(self.kind, "")

    def clean(self):
        from django.core.exceptions import ValidationError

        choices = [str(c).strip() for c in (self.choices or []) if str(c).strip()]
        if self.kind == MCQ and len(choices) < 2:
            raise ValidationError({"choices": "سؤال الاختيار محتاج اختيارين على الأقل."})
        if self.kind in AUTO_KINDS and not str(self.answer or "").strip():
            raise ValidationError({"answer": "السؤال ده بيتصحح لوحده، فلازم تكون الإجابة مكتوبة."})
        if self.kind == MCQ and choices:
            # An answer key that is not one of the choices marks every student
            # wrong, silently, on every exam the question is put on.
            if _tidy(self.answer) not in [_tidy(choice) for choice in choices]:
                raise ValidationError(
                    {"answer": "الإجابة الصحيحة لازم تكون واحدة من الاختيارات، زي ما هي مكتوبة."}
                )

    def correct(self, given):
        """True when the student's answer is the right one."""
        mine = str(given or "").strip()
        right = str(self.answer or "").strip()
        if not right:
            return False
        if self.kind == TRUE_FALSE:
            given_value = _as_bool(mine)
            # An empty or unrecognised answer is not "false": it is no answer at
            # all, and must never score against a key that says false.
            return given_value is not None and given_value == _as_bool(right)
        if self.kind == MCQ:
            # the phone sends the choice's own text and the manager typed the key
            # the same way, so a doubled space or a capital letter must not cost
            # the student the mark
            return _tidy(mine) == _tidy(right)
        return _tidy(mine) == _tidy(right)


def _tidy(value):
    """One reading of a typed answer: no edge spaces, no doubled spaces, no case."""
    return " ".join(str(value or "").split()).casefold()


def _as_bool(value):
    """True, False, or None when the text is not an answer at all."""
    text = str(value or "").strip().casefold()
    if text in ("true", "1", "صح", "نعم", "yes", "t"):
        return True
    if text in ("false", "0", "خطأ", "غلط", "لا", "no", "f"):
        return False
    return None
