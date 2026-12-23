"""One answer a student saved during a sitting."""
from decimal import Decimal

from django.db import models


class Answer(models.Model):
    """The answer to one question in one attempt.

    Saving the same question again overwrites the row, so the phone can autosave
    as often as it likes without piling up rows or duplicating marks.
    """

    attempt = models.ForeignKey("exam.Attempt", verbose_name="المحاولة", on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey("exam.Question", verbose_name="السؤال", on_delete=models.CASCADE, related_name="answers")
    given = models.CharField("إجابة الطالب", max_length=400, blank=True)
    awarded = models.DecimalField("الدرجة الممنوحة", max_digits=5, decimal_places=2, null=True, blank=True)
    auto = models.BooleanField("اتصحح لوحده", default=False)
    saved_at = models.DateTimeField("آخر حفظ", auto_now=True)

    class Meta:
        ordering = ("question__id",)
        verbose_name = "إجابة"
        verbose_name_plural = "الإجابات"
        constraints = [
            models.UniqueConstraint(fields=["attempt", "question"], name="uniq_answer_attempt_question")
        ]

    def __str__(self):
        return f"{self.attempt} - {self.question_id}"

    def grade(self):
        """Mark it when the question can be marked by machine."""
        from exam.models.question import AUTO_KINDS

        if self.question.kind in AUTO_KINDS:
            points = self.attempt.paper_points(self.question_id)
            self.awarded = points if self.question.correct(self.given) else Decimal("0")
            self.auto = True
            return True
        return False
