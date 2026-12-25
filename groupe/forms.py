from django import forms
from django.forms import inlineformset_factory

from center import services
from center.models.reference import Reference
from center.choices import SCHOOL_STAGE_CHOICES
from center.choices import stage_values
from groupe.models.group import Group
from groupe.models.schedule import Schedule
from groupe.models.subject import Subject

class GroupForm(forms.ModelForm):
    """A subject for one stage. The weekly lessons are a formset of Schedule rows.

    He sets how many lessons a week the group has by filling that many rows, and
    the day and time of each one. Those rows are the schedule: no other column
    keeps a copy of a day or a time.
    """

    # The name is the subject's, stored once in its own table; the form keeps
    # asking for it as text and reuses the row when the name already exists.
    name = forms.CharField(
        label="اسم المادة",
        max_length=120,
        required=False,
        help_text="لو المادة موجودة قبل كده بتتربط بنفس الاسم من غير ما تتكرر.",
    )

    class Meta:
        model = Group
        fields = [
            "name",
            "school_stage",
            "school_grade",
            "stage",
            "teacher",
            "sessions_per_month",
            "monthly_fee",
        ]
        widgets = {
            "sessions_per_month": forms.NumberInput(attrs={"min": 1}),
            "monthly_fee": forms.NumberInput(attrs={"min": 0, "step": "0.01"}),
        }
        labels = {
            "stage": "المرحلة (نص حر — البيانات القديمة)",
            "monthly_fee": "اشتراك المادة الشهري",
        }
        help_texts = {
            "monthly_fee": "الاشتراك الشهري للمادة. ده الرقم الوحيد اللي بيحدد فلوس المادة.",
        }

    school_stage = forms.TypedChoiceField(
        label="المرحلة الدراسية",
        required=False,
        choices=[],
        coerce=lambda value: services.stage_number(value),
        empty_value=None,
    )
    school_grade = forms.TypedChoiceField(
        label="السنة الدراسية",
        required=False,
        choices=[],
        coerce=int,
        empty_value=None,
        help_text="اختار المرحلة الأول، والسنة بتظهر جواها.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].initial = self.instance.name if self.instance.pk else ""
        self.fields["school_stage"].choices = [("", "— من غير مرحلة —")] + stage_values()
        grouped = []
        for number, label in SCHOOL_STAGE_CHOICES:
            grouped.append((label, services.school_grade_options(number)))
        self.fields["school_grade"].choices = [("", "— من غير سنة —")] + grouped
        if not self.instance.pk:
            # A new class must say its stage and year too, otherwise no student
            # could ever match it. An existing class keeps them optional.
            self.fields["school_stage"].required = True
            self.fields["school_grade"].required = True
            self.fields["school_stage"].help_text = (
                "ابتدائي / إعدادي / ثانوي. مطلوبة للمجموعة الجديدة."
            )
            self.fields["school_grade"].help_text = (
                "السنة جوه المرحلة. مطلوبة للمجموعة الجديدة."
            )

    def save(self, commit=True):
        group = super().save(commit=False)
        name = (self.cleaned_data.get("name") or "").strip()
        if name:
            group.subject = Subject.for_name(name)
        if commit:
            group.save()
            self.save_m2m()
        return group

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("name") or "").strip() and not self.instance.subject_id:
            self.add_error("name", "اكتب اسم المادة")
        stage, grade = services.clean_school(
            cleaned.get("school_stage"), cleaned.get("school_grade")
        )
        if cleaned.get("school_grade") and not grade:
            self.add_error("school_grade", "السنة دي مش مناسبة للمرحلة اللي اختارتها.")
        cleaned["school_stage"] = stage
        cleaned["school_grade"] = grade
        return cleaned


class ScheduleForm(forms.ModelForm):
    class Meta:
        model = Schedule
        fields = ["weekday", "time"]
        widgets = {"time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["weekday"].queryset = Reference.objects.filter(kind=Reference.KIND_WEEKDAY)
        self.fields["weekday"].empty_label = "اليوم"
        self.fields["weekday"].required = False
        self.fields["time"].input_formats = ["%H:%M", "%H:%M:%S"]
        self.fields["time"].required = False


ScheduleFormSet = inlineformset_factory(
    Group,
    Schedule,
    form=ScheduleForm,
    fk_name="group",
    extra=7,
    max_num=7,
    can_delete=True,
    validate_max=True,
)


def clean_schedule_formset(formset):
    """Refusals that belong to the timetable as a whole, not to one row.

    Read from the posted values, not from cleaned_data: Django drops the weekday
    of a row it considers a duplicate, and this has to say why in words he
    understands. A group needs at least one lesson, a lesson needs both a day
    and a time, and the same day cannot be used twice.
    """
    errors = []
    seen = set()
    count = 0
    for form in formset.forms:
        raw = form.data
        day = (raw.get(form.add_prefix("weekday")) or "").strip()
        at = (raw.get(form.add_prefix("time")) or "").strip()
        if raw.get(form.add_prefix("DELETE")):
            continue
        if not day and not at:
            continue
        if not day or not at:
            errors.append("كل حصة محتاجة يوم وميعاد: كمّل الصف أو امسحه.")
            continue
        count += 1
        if day in seen:
            errors.append("اليوم متكرر: لكل يوم حصة واحدة في الأسبوع.")
        seen.add(day)
    if not count:
        errors.append("لازم حصة واحدة على الأقل في الأسبوع للمجموعة.")
    return errors
