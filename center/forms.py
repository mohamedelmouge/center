"""Small pieces the web forms share."""
from django import forms

from center import services


class MoneyAmountMixin:
    """A money field the server checks, not just the browser.

    The number inputs carry ``min=0`` for the browser, but that is a hint: a
    posted ``-10`` reached the row and took the day's total down. The same
    reading of a figure the phone gets is applied here, and a payment of nothing
    is refused - a row of zero is not money taken.
    """

    amount_label = "المبلغ"

    def clean_amount(self):
        try:
            amount = services.amount_from(self.cleaned_data.get("amount"), self.amount_label)
        except ValueError as exc:
            raise forms.ValidationError(str(exc))
        if amount <= services.ZERO:
            raise forms.ValidationError(f"{self.amount_label} لازم يكون أكبر من صفر")
        return amount
