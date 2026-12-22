from django.db import models


class Reference(models.Model):
    """Lookup rows kept in the database (weekday names, month names)."""

    KIND_WEEKDAY = "weekday"
    KIND_MONTH = "month"

    kind = models.CharField("النوع", max_length=20)
    key = models.CharField("المفتاح", max_length=10)
    label = models.CharField("الاسم", max_length=60)
    sort = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("kind", "sort")
        verbose_name = "بيان مرجعي"
        verbose_name_plural = "بيانات مرجعية"
        constraints = [
            models.UniqueConstraint(fields=["kind", "key"], name="uniq_reference_kind_key")
        ]

    def __str__(self):
        return self.label
