from django import forms

from center.forms import MoneyAmountMixin
from money.models.category import Category
from money.models.expense import Expense
from money.models.revenue import Revenue
from exam.forms import _TodayForm


class CategoryChoiceField(forms.ModelChoiceField):
    """A category chosen from the table - or named, and created on the way in.

    The screen sends the row's number. A client built before the table existed
    sends the word, and that still works: the word becomes the row.
    """

    def __init__(self, kind, *args, **kwargs):
        self.kind = kind
        super().__init__(queryset=Category.objects.none(), *args, **kwargs)

    def to_python(self, value):
        if value in self.empty_values:
            return None
        if isinstance(value, str) and not value.strip().isdigit():
            return Category.for_name(value, self.kind)
        return super().to_python(value)


class _CategorizedForm(_TodayForm):
    """A money form whose category is a row the center owns."""

    kind = Category.KIND_EXPENSE

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current = self.fields["category"]
        field = CategoryChoiceField(
            self.kind,
            required=False,
            label=current.label,
            empty_label="بدون تصنيف",
        )
        field.queryset = Category.objects.filter(kind=self.kind)
        self.fields["category"] = field


class ExpenseForm(MoneyAmountMixin, _CategorizedForm):
    kind = Category.KIND_EXPENSE

    class Meta:
        model = Expense
        fields = ["title", "amount", "category"]
        widgets = {
            "amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }


class RevenueForm(MoneyAmountMixin, _CategorizedForm):
    kind = Category.KIND_REVENUE

    class Meta:
        model = Revenue
        fields = ["title", "amount", "category"]
        widgets = {
            "amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }
