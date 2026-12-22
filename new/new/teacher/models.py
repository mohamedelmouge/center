from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class Teacher(models.Model):
    name = models.CharField("الاسم", max_length=120)
    subject = models.CharField("المادة", max_length=80, blank=True)
    phone = models.CharField("الموبايل", max_length=30, blank=True)
    session_pay = models.DecimalField("أجر الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("name",)
        verbose_name = "مدرس"
        verbose_name_plural = "المدرسون"

    def __str__(self):
        return self.name
