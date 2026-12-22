"""Forms. Field lists mirror the model; every value is entered and stored, none is preset."""
from django import forms




class LoginForm(forms.Form):
    username = forms.CharField(label="اسم المستخدم", max_length=150)
    password = forms.CharField(label="كلمة المرور", widget=forms.PasswordInput)


class ManagerSetupForm(forms.Form):
    """First run: create the management account. Only offered while none exists."""

    username = forms.CharField(label="اسم المستخدم", max_length=150)
    name = forms.CharField(label="اسم المدير", max_length=120, required=False)
    password1 = forms.CharField(label="كلمة المرور", widget=forms.PasswordInput)
    password2 = forms.CharField(label="تأكيد كلمة المرور", widget=forms.PasswordInput)

    def clean_username(self):
        from django.contrib.auth import get_user_model

        username = (self.cleaned_data.get("username") or "").strip()
        if not username:
            raise forms.ValidationError("اكتب اسم المستخدم")
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("اسم المستخدم مستخدم بالفعل")
        return username

    def clean(self):
        cleaned = super().clean()
        first = cleaned.get("password1")
        second = cleaned.get("password2")
        if first and second and first != second:
            self.add_error("password2", "كلمتا المرور مش متطابقتين")
        if first:
            from django.contrib.auth import get_user_model
            from django.contrib.auth.password_validation import validate_password

            probe = get_user_model()(username=cleaned.get("username") or "")
            try:
                validate_password(first, probe)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned

