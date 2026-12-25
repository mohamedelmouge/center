from django.db import models

from center import labels


class Category(models.Model):
    """A kind of money movement he adds and renames from the money screen.

    A category is not a fixed list: the center invents its own ("إيجار",
    "مستلزمات", "مذكرات"), so it is a table, and every expense and extra
    revenue points at a row of it. Which side of the ledger it belongs to is a
    closed set - expense or revenue - so that is a number with its word in
    center/labels.json.
    """

    KIND_EXPENSE = 1
    KIND_REVENUE = 2
    KIND_KIND = "money_kind"
    KIND_CHOICES = labels.choices(KIND_KIND)

    kind = models.PositiveSmallIntegerField(
        "النوع", choices=KIND_CHOICES, default=KIND_EXPENSE, db_index=True
    )
    name = models.CharField("الاسم", max_length=60)
    sort = models.PositiveSmallIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("kind", "sort", "name")
        verbose_name = "تصنيف"
        verbose_name_plural = "التصنيفات"
        constraints = [
            models.UniqueConstraint(
                fields=["kind", "name"], name="uniq_category_kind_name"
            )
        ]

    def __str__(self):
        return self.name

    @property
    def kind_label(self):
        return labels.label(self.KIND_KIND, self.kind)

    @classmethod
    def for_name(cls, name, kind=KIND_EXPENSE):
        """The category with this name on this side, created the first time it is used."""
        text = str(name or "").strip()
        if not text:
            return None
        row, _created = cls.objects.get_or_create(kind=kind, name=text)
        return row
