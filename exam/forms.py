from django import forms

from center import services
from exam.models.exam import MANUAL
from exam.models.exam import Exam
from exam.models.question import AUTO_KINDS
from exam.models.question import KIND_CHOICES
from exam.models.question import MCQ
from exam.models.question import TRUE_FALSE
from exam.models.question import KIND_CODES
from exam.models.question import KIND_NUMBERS
from exam.models.question import Question
from groupe.models import Group
from teacher.models import Teacher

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
        fields = ["title", "group", "max_score", "mode", "duration_minutes", "shuffle"]
        widgets = {
            "max_score": forms.NumberInput(attrs={"min": 1, "step": "0.01"}),
            "duration_minutes": forms.NumberInput(attrs={"min": 0, "step": 5}),
        }

    def clean_mode(self):
        # an exam created without being asked is a manual one
        return self.cleaned_data.get("mode") or MANUAL

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = Group.objects.all()
        self.fields["mode"].required = False
        # A manual exam has no clock, so the duration is only asked for when the
        # manager picks the online kind; leaving it empty means zero.
        self.fields["mode"].required = False
        self.fields["duration_minutes"].required = False
        self.fields["duration_minutes"].help_text = "المدة بالدقايق للامتحان الأونلاين. صفر يعني مفتوح لحد ما يقفل."

    def clean_mode(self):
        # An exam created without being asked is the old kind: the teacher
        # writes the marks himself.
        return self.cleaned_data.get("mode") or MANUAL

    def clean_duration_minutes(self):
        return self.cleaned_data.get("duration_minutes") or 0


class QuestionForm(forms.ModelForm):
    """A question in the bank.

    The choices are typed one per line and the right answer is typed as its
    text, so the manager never has to think in ids or indexes.
    """

    choices_text = forms.CharField(
        label="الاختيارات (كل اختيار في سطر)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "3\n4\n5"}),
    )

    # The page still posts the word for the kind ("mcq", "short"); the row
    # stores the number it maps to.
    kind = forms.TypedChoiceField(
        label="النوع",
        choices=[],
        coerce=int,
        empty_value=None,
    )

    class Meta:
        model = Question
        fields = ["text", "kind", "answer", "points", "group", "teacher", "active"]
        widgets = {
            "text": forms.Textarea(attrs={"rows": 3}),
            "points": forms.NumberInput(attrs={"min": 0, "step": "0.25"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["group"].queryset = Group.objects.all()
        self.fields["teacher"].queryset = Teacher.objects.all()
        self.fields["group"].required = False
        self.fields["teacher"].required = False
        if self.instance and self.instance.pk:
            self.fields["choices_text"].initial = "\n".join(self.instance.choices or [])
        # the words stay the labels; the value posted is the word, and it is
        # turned into the number below
        self.fields["kind"].choices = [
            (KIND_CODES[number], label) for number, label in KIND_CHOICES
        ]
        self.fields["kind"].coerce = lambda value: KIND_NUMBERS.get(str(value), value)

    def clean(self):
        data = super().clean()
        kind = data.get("kind")
        choices = [line.strip() for line in str(data.get("choices_text") or "").splitlines() if line.strip()]
        answer = str(data.get("answer") or "").strip()
        if kind == MCQ:
            if len(choices) < 2:
                self.add_error("choices_text", "سؤال الاختيار محتاج اختيارين على الأقل.")
            elif answer not in choices:
                self.add_error("answer", "الإجابة لازم تكون واحدة من الاختيارات.")
        if kind == TRUE_FALSE and answer not in ("صح", "غلط"):
            self.add_error("answer", "اكتب «صح» أو «غلط».")
        if kind in AUTO_KINDS and not answer:
            self.add_error("answer", "السؤال ده بيتصحح لوحده، فلازم الإجابة.")
        data["choices"] = choices
        # The model validates its own choices when the form cleans the instance,
        # which happens after this method, so they are set here too.
        self.instance.choices = choices
        return data

    def save(self, commit=True):
        question = super().save(commit=False)
        question.choices = self.cleaned_data.get("choices") or []
        if commit:
            question.save()
        return question
