from django import forms

from groupe.models.group import Group

class AssistantForm(forms.Form):
    """Create the login a counter assistant uses in the phone app."""

    name = forms.CharField(label="اسم المساعد", max_length=150)
    username = forms.CharField(label="اسم المستخدم", max_length=150)
    password = forms.CharField(label="كلمة المرور", widget=forms.PasswordInput)
    shift_start = forms.TimeField(
        label="بداية الشغل (اختياري)",
        required=False,
        widget=forms.TimeInput(attrs={"type": "time"}),
        help_text="لو حددتها، أي حضور بعدها بـ10 دقايق بيتحسب تأخير. سيبها فاضية = من غير حساب تأخير.",
    )
    groups = forms.ModelMultipleChoiceField(
        label="الفصول اللي بيشتغل عليها",
        queryset=Group.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="من غير اختيار = كل الفصول.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["groups"].queryset = Group.objects.order_by("subject__name")

    def clean_username(self):
        from django.contrib.auth import get_user_model

        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            raise forms.ValidationError("اكتب اسم المستخدم")
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("اسم المستخدم مستخدم بالفعل، اختار اسم تاني")
        return username

    def clean_password(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.password_validation import validate_password

        password = self.cleaned_data.get("password") or ""
        probe = get_user_model()(username=(self.data.get("username") or "").strip())
        try:
            validate_password(password, probe)
        except forms.ValidationError as error:
            raise forms.ValidationError(error.messages)
        return password
