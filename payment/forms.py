from django import forms

from center.forms import MoneyAmountMixin
from payment.models.payment import Payment
from student.models.student import Student
from exam.forms import _TodayForm

class PaymentForm(MoneyAmountMixin, _TodayForm):
    class Meta:
        model = Payment
        fields = ["student", "kind", "amount", "note"]
        widgets = {
            "amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.filter(active=True).select_related("group")
