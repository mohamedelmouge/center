from django import forms

from teacher.models import Teacher

class TeacherForm(forms.ModelForm):
    subject = forms.CharField(
        label="المادة",
        max_length=80,
        required=False,
        help_text="لو المادة موجودة في جدول المواد بتتربط بيها من غير ما تتكرر.",
    )

    class Meta:
        model = Teacher
        fields = ["name", "subject", "phone", "session_pay"]
        widgets = {"session_pay": forms.NumberInput(attrs={"min": 0, "step": "0.01"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].initial = self.instance.subject.name if self.instance.subject_id else ""

    def save(self, commit=True):
        from groupe.models.subject import Subject

        teacher = super().save(commit=False)
        name = (self.cleaned_data.get("subject") or "").strip()
        teacher.subject = Subject.for_name(name) if name else None
        if commit:
            teacher.save()
            self.save_m2m()
        return teacher
