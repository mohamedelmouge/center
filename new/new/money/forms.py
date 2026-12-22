from django import forms

from money.models.expense import Expense
from money.models.revenue import Revenue
from exam.forms import _TodayForm

class ExpenseForm(_TodayForm):
    class Meta:
        model = Expense
        fields = ["title", "amount", "category"]
        widgets = {
            "amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }


class RevenueForm(_TodayForm):
    class Meta:
        model = Revenue
        fields = ["title", "amount", "category"]
        widgets = {
            "amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }
