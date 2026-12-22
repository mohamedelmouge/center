from django import forms

from center.models.money import Payment
from center.models.students import Student
from exam.forms import _TodayForm

class PaymentForm(_TodayForm):
    class Meta:
        model = Payment
        fields = ["student", "kind", "amount", "note"]
        widgets = {
            "amount": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.filter(active=True).select_related("group")
