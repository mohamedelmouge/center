from decimal import Decimal
from django.db import models


class Revenue(models.Model):
    date = models.DateField("التاريخ")
    title = models.CharField("البيان", max_length=120)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    category = models.ForeignKey(
        "money.Category",
        verbose_name="التصنيف",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revenues",
    )

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "إيراد"
        verbose_name_plural = "إيرادات إضافية"

    def __init__(self, *args, **kwargs):
        # A caller that still names a category in words gets (or creates) its row.
        category = kwargs.get("category")
        if isinstance(category, str):
            from money.models.category import Category

            kwargs["category"] = Category.for_name(category, Category.KIND_REVENUE)
        super().__init__(*args, **kwargs)

    def __str__(self):
        return self.title

    @property
    def category_name(self):
        return self.category.name if self.category_id else ""
