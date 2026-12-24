from decimal import Decimal
from django.db import models


class Payment(models.Model):
    # Billing is monthly only. "حصة" used to be a kind here; migration 0002
    # re-tags those old rows as "أخرى" and leaves their note, so no receipt of
    # money actually taken is lost.
    KIND_MONTH = "month"
    KIND_OTHER = "other"
    KIND_CHOICES = [(KIND_MONTH, "اشتراك شهر"), (KIND_OTHER, "أخرى")]

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="payments")
    date = models.DateField("التاريخ", db_index=True)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    kind = models.CharField("النوع", max_length=10, choices=KIND_CHOICES, default=KIND_MONTH, db_index=True)
    note = models.CharField("ملاحظة", max_length=200, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "دفعة"
        verbose_name_plural = "الدفعات"

    def __str__(self):
        return f"{self.student} - {self.amount}"
