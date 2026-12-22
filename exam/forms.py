from django import forms

from center import services
from center.models.exams import Exam
from center.models.groups import Group

class _TodayForm(forms.ModelForm):
    """A money or exam row dated by the center's own today, never typed.

    The date fields were taken off these forms: the day is read from the server
    when the row is saved, so nobody has to pick a date on the counter or on the
    phone. The date still appears on every list, it is just never entered.
    """

    def save(self, commit=True):
        instance = super().save(commit=False)
        if not instance.date:
            instance.date = services.today()
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class ExamForm(_TodayForm):
    class Meta:
        model = Exam
        fields = ["title", "group", "max_score"]
        widgets = {
            "max_score": forms.NumberInput(attrs={"min": 1, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = Group.objects.all()
