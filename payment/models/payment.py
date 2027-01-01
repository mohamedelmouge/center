from decimal import Decimal
from django.db import models

from center import labels


class Payment(models.Model):
    # Billing is monthly only. "حصة" used to be a kind here; migration 0002
    # re-tags those old rows as "أخرى" and leaves their note, so no receipt of
    # money actually taken is lost. The kind is stored as a number and the
    # words come from center/labels.json.
    KIND_MONTH = 1
    KIND_OTHER = 2
    KIND_KIND = "payment_kind"
    KIND_CHOICES = labels.choices(KIND_KIND)
    # What the phone and the old rows call each kind.
    KIND_CODES = {KIND_MONTH: "month", KIND_OTHER: "other"}
    KIND_NUMBERS = {code: number for number, code in KIND_CODES.items()}

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="payments")
    date = models.DateField("التاريخ", db_index=True)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    kind = models.PositiveSmallIntegerField("النوع", choices=KIND_CHOICES, default=KIND_MONTH, db_index=True)
    note = models.CharField("ملاحظة", max_length=200, blank=True)
    # The month this money paid for. It is what makes collecting the same month
    # twice correct the row instead of adding a second one, and what lets
    # deleting the payment take the month back off "paid".
    subscription = models.ForeignKey(
        "payment.Subscription",
        verbose_name="الاشتراك",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "دفعة"
        verbose_name_plural = "الدفعات"
        constraints = [
            # One month is one payment. Two counters collecting the same month at
            # the same moment both read "no payment yet" and both wrote one; this
            # is what decides that race, not the read before it.
            models.UniqueConstraint(
                fields=["subscription"],
                condition=models.Q(subscription__isnull=False),
                name="uniq_payment_subscription",
            ),
        ]

    def __init__(self, *args, **kwargs):
        # A caller that still says kind="month" gets the number for it.
        kind = kwargs.get("kind")
        if isinstance(kind, str):
            kwargs["kind"] = self.KIND_NUMBERS.get(kind, self.KIND_MONTH)
        super().__init__(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.amount}"

    @property
    def kind_code(self):
        """The word the app and the older code use for the stored number."""
        return self.KIND_CODES.get(self.kind, "")

    @property
    def kind_label(self):
        return labels.label(self.KIND_KIND, self.kind)
