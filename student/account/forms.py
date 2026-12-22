from django import forms

class StudentAccountForm(forms.Form):
    """Create the login a student uses for the student portal."""

    username = forms.CharField(label="اسم المستخدم", max_length=150, required=False)
    password = forms.CharField(label="كلمة المرور", widget=forms.PasswordInput)

    def __init__(self, *args, student=None, **kwargs):
        self.student = student
        super().__init__(*args, **kwargs)
        if student is not None:
            self.fields["username"].initial = student.code

    def clean_username(self):
        from django.contrib.auth import get_user_model

        username = (self.cleaned_data.get("username") or "").strip()
        if not username and self.student is not None:
            username = self.student.code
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


class StudentPasswordForm(forms.Form):
    password = forms.CharField(label="كلمة مرور جديدة", widget=forms.PasswordInput)

    def clean_password(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.password_validation import validate_password

        password = self.cleaned_data.get("password") or ""
        try:
            validate_password(password, get_user_model()())
        except forms.ValidationError as error:
            raise forms.ValidationError(error.messages)
        return password
