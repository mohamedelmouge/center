from django import forms

from center.models.money import Expense
from center.models.money import Revenue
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
