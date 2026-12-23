"""Which questions are on an exam, in which order, for how many marks."""
from django.db import models


class PaperQuestion(models.Model):
    """One question on one exam.

    The marks sit here as well as on the question, because the same question
    can be worth two marks on a quiz and five on a final.
    """

    exam = models.ForeignKey("exam.Exam", verbose_name="الامتحان", on_delete=models.CASCADE, related_name="paper")
    question = models.ForeignKey("exam.Question", verbose_name="السؤال", on_delete=models.PROTECT, related_name="papers")
    order = models.PositiveIntegerField("الترتيب", default=1)
    points = models.DecimalField("الدرجة", max_digits=5, decimal_places=2, default=1)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "سؤال في الامتحان"
        verbose_name_plural = "أسئلة الامتحان"
        constraints = [
            models.UniqueConstraint(fields=["exam", "question"], name="uniq_paper_exam_question")
        ]

    def __str__(self):
        return f"{self.exam} - {self.question}"
