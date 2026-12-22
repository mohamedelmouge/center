from django import forms
from django.core.validators import RegexValidator

from center import services
from center.choices import SCHOOL_GRADES
from groupe.models.group import Group
from student.models.student import Student

MONTH_RE = RegexValidator(r"^(\d{4}-\d{2})?$", "اكتب الشهر بالشكل 2026-12 أو اتركه فاضي")


class StudentForm(forms.ModelForm):
    paid_through = forms.CharField(
        label="مدفوع حتى شهر",
        required=False,
        validators=[MONTH_RE],
        widget=forms.TextInput(attrs={"type": "month"}),
    )
    groups = forms.ModelMultipleChoiceField(
        label="المواد",
        queryset=Group.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="اختار كل المواد اللي الطالب بيحضرها. المادة الأساسية بتتضاف لوحدها.",
    )
    school_grade = forms.ChoiceField(
        label="السنة الدراسية",
        required=False,
        choices=[],
        help_text="اختار المرحلة الأول، والسنة بتظهر جواها.",
    )

    class Meta:
        model = Student
        fields = [
            "name",
            "code",
            "school_stage",
            "school_grade",
            "group",
            "phone",
            "guardian_phone",
            "pay_type",
            "session_price",
            "monthly_fee",
            "paid_through",
        ]
        labels = {"group": "المادة الأساسية", "school_stage": "المرحلة الدراسية"}
        help_texts = {
            "group": "المادة اللي الكارت القديم من غير # بيسجل فيها. باقي المواد بتتسجل تحت.",
            "monthly_fee": "لو الطالب بيدفع مبلغ مختلف عن سعر المادة. سيبها صفر وبيتحسب سعر المادة.",
        }
        widgets = {
            "session_price": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
            "monthly_fee": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = Group.objects.all()
        self.fields["group"].empty_label = "— من غير مادة أساسية —"
        # The year choices are grouped by stage, so the page can show only the
        # years of the stage he picked; the server checks the pair on save.
        grouped = []
        for value, label in Student.SCHOOL_STAGE_CHOICES:
            grouped.append((label, services.school_grade_options(value)))
        self.fields["school_grade"].choices = [("", "— من غير سنة —")] + grouped
        if not self.instance.pk:
            # A new student must say his stage and year: the class he joins has
            # to be the same stage and year, and this is what makes that
            # checkable. An older student keeps them optional until he is edited.
            self.fields["school_stage"].required = True
            self.fields["school_grade"].required = True
            self.fields["school_stage"].help_text = (
                "ابتدائي / إعدادي / ثانوي. مطلوبة للطالب الجديد."
            )
            self.fields["school_grade"].help_text = (
                "السنة جوه المرحلة. مطلوبة للطالب الجديد."
            )
            self.fields["code"].initial = services.next_student_code()
        else:
            self.fields["groups"].initial = [
                row.group_id for row in self.instance.enrollments.filter(active=True)
            ]

    def clean(self):
        cleaned = super().clean()
        stage, grade = services.clean_school(
            cleaned.get("school_stage"), cleaned.get("school_grade")
        )
        if cleaned.get("school_grade") and not grade:
            self.add_error("school_grade", "السنة دي مش مناسبة للمرحلة اللي اختارتها.")
        cleaned["school_stage"] = stage
        cleaned["school_grade"] = grade

        # He joins a class of his own stage and year only. This is checked when
        # the class changes, so an old student whose data disagrees still edits.
        group = cleaned.get("group")
        if group is not None:
            old_group = self.instance.group_id if self.instance.pk else None
            if old_group != group.pk:
                g_stage, g_grade = services.clean_school(group.school_stage, group.school_grade)
                if stage and grade and g_stage and g_grade and (stage, grade) != (g_stage, g_grade):
                    label = dict(SCHOOL_GRADES[stage]).get(grade, "")
                    self.add_error(
                        "group",
                        f"الطالب في {label} ومجموعة {group.name} في {group.school_label()} — "
                        "مينفعش يضم إلا لو المرحلة والسنة زي بعض.",
                    )
        return cleaned

    def save(self, commit=True):
        """Keep the enrollments and the subscription table in step.

        The subjects picked here are the enrollments: a subject he is no longer
        in is switched off, not deleted, so his months and lessons there stay
        readable. The month field is a Subscription row for the main subject;
        the field on the student is the shorthand the older screens read.
        """
        student = super().save(commit=commit)
        if not commit:
            return student
        services.sync_enrollments(
            student, list(self.cleaned_data.get("groups") or []), main=student.group
        )
        month = (self.cleaned_data.get("paid_through") or "").strip()
        if month and student.pay_type == Student.PAY_MONTH and student.group_id:
            from payment.models.subscription import Subscription

            Subscription.objects.get_or_create(
                student=student,
                group=student.group,
                month=month,
                defaults={
                    "amount": services.fee_for(student, student.group),
                    "paid_on": services.today(),
                    "sessions_allowed": services.sessions_per_month(student, student.group) or 8,
                },
            )
        return student

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code:
            raise forms.ValidationError("اكتب كود الطالب")
        clash = Student.objects.filter(code=code)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.pk)
        other = clash.first()
        if other:
            raise forms.ValidationError(f"الكود مستخدم بالفعل للطالب {other.name}")
        return code
