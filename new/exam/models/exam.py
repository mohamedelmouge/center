from decimal import Decimal
from django.db import models


class Exam(models.Model):
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="exams")
    title = models.CharField("عنوان الامتحان", max_length=120)
    date = models.DateField("التاريخ")
    max_score = models.DecimalField("الدرجة من", max_digits=6, decimal_places=2, default=Decimal("20"))

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "امتحان"
        verbose_name_plural = "الامتحانات"

    def __str__(self):
        return self.title
