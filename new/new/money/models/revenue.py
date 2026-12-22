from decimal import Decimal
from django.db import models


class Revenue(models.Model):
    date = models.DateField("التاريخ")
    title = models.CharField("البيان", max_length=120)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    category = models.CharField("التصنيف", max_length=60, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "إيراد"
        verbose_name_plural = "إيرادات إضافية"

    def __str__(self):
        return self.title
