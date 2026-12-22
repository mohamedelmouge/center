from decimal import Decimal
from django.db import models


class Grade(models.Model):
    exam = models.ForeignKey("exam.Exam", verbose_name="الامتحان", on_delete=models.CASCADE, related_name="grades")
    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="grades")
    score = models.DecimalField("الدرجة", max_digits=6, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("-id",)
        verbose_name = "درجة"
        verbose_name_plural = "الدرجات"
        constraints = [
            models.UniqueConstraint(fields=["exam", "student"], name="uniq_grade_exam_student")
        ]

    def __str__(self):
        return f"{self.student} - {self.score}"
