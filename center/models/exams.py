from decimal import Decimal

from django.db import models

from center.models.groups import Group
from center.models.students import Student

class Exam(models.Model):
    group = models.ForeignKey("center.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="exams")
    title = models.CharField("عنوان الامتحان", max_length=120)
    date = models.DateField("التاريخ")
    max_score = models.DecimalField("الدرجة من", max_digits=6, decimal_places=2, default=Decimal("20"))

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "امتحان"
        verbose_name_plural = "الامتحانات"

    def __str__(self):
        return self.title


class Grade(models.Model):
    exam = models.ForeignKey("center.Exam", verbose_name="الامتحان", on_delete=models.CASCADE, related_name="grades")
    student = models.ForeignKey("center.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="grades")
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
