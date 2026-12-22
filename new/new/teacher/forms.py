from django import forms

from teacher.models import Teacher

class TeacherForm(forms.ModelForm):
    class Meta:
        model = Teacher
        fields = ["name", "subject", "phone", "session_pay"]
        widgets = {"session_pay": forms.NumberInput(attrs={"min": 0, "step": "0.01"})}
