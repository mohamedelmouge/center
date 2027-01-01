"""Accounts people make for themselves, and the link the center approves.

The rules here:

* anybody can make an account with a username and a password the manager never
  sees, and nobody needs the manager to exist first;
* an account on its own reads nothing - being linked to the center is a separate
  step, and the link is the center's decision;
* the password can be changed from inside the account, and reset with the
  recovery code the account holder keeps: no manager, no email.
"""
import secrets

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import login
from django.contrib.auth.hashers import check_password
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import AccountRequest
from accounts.models import AccountSecurity
from center.access.roles import ROLE_ASSISTANT
from center.access.roles import ROLE_MANAGER
from center.access.roles import ROLE_PARENT
from center.access.roles import ROLE_STUDENT
from center.access.roles import ROLE_TEACHER
from center.access.roles import role_of
from center.auth.limits import FAIL_LIMIT
from center.auth.limits import FAIL_WINDOW
from center.models.center import Center


# Where each role goes after signing in. An assistant has no web screen of his
# own (he works from the manager app), so he gets the account page that says so.
ROLE_HOME = {
    ROLE_MANAGER: "dashboard",
    ROLE_TEACHER: "teacher_home",
    ROLE_STUDENT: "student_home",
    ROLE_PARENT: "parent_home",
}
ROLE_LABEL = {
    ROLE_MANAGER: "مدير السنتر",
    ROLE_TEACHER: "مدرس",
    ROLE_STUDENT: "طالب",
    ROLE_PARENT: "ولي أمر",
    ROLE_ASSISTANT: "مساعد على الاستقبال",
}


def _landing_for(role):
    return ROLE_HOME.get(role, "self_account")


def _validate_password(value, user=None):
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError as DjangoValidationError

    try:
        validate_password(value, user)
    except DjangoValidationError as error:
        raise forms.ValidationError(list(error.messages))


class SignupForm(forms.Form):
    """A person makes his own account: no manager, no center, just a login."""

    name = forms.CharField(label="الاسم", max_length=120, required=False)
    username = forms.CharField(label="اسم المستخدم", max_length=150)
    password1 = forms.CharField(label="كلمة المرور", widget=forms.PasswordInput)
    password2 = forms.CharField(label="تأكيد كلمة المرور", widget=forms.PasswordInput)

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if len(username) < 3:
            raise forms.ValidationError("اسم المستخدم 3 حروف على الأقل")
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("اسم المستخدم ده محجوز، اختار غيره")
        return username

    def clean(self):
        cleaned = super().clean()
        first = cleaned.get("password1")
        second = cleaned.get("password2")
        if first and second and first != second:
            self.add_error("password2", "كلمتا المرور مش متطابقتين")
        if first:
            _validate_password(first, get_user_model()(username=cleaned.get("username") or ""))
        return cleaned


class RecoverForm(forms.Form):
    """A forgotten password, reset with the account's own recovery code."""

    username = forms.CharField(label="اسم المستخدم", max_length=150)
    code = forms.CharField(label="كود الاسترجاع", max_length=40)
    password1 = forms.CharField(label="كلمة المرور الجديدة", widget=forms.PasswordInput)
    password2 = forms.CharField(label="تأكيد كلمة المرور", widget=forms.PasswordInput)

    def clean(self):
        cleaned = super().clean()
        first = cleaned.get("password1")
        second = cleaned.get("password2")
        if first and second and first != second:
            self.add_error("password2", "كلمتا المرور مش متطابقتين")
        if first:
            _validate_password(first, get_user_model()(username=cleaned.get("username") or ""))
        return cleaned


class ChangePasswordForm(forms.Form):
    """Changing a password from inside the account: the old one is required."""

    current = forms.CharField(label="كلمة المرور الحالية", widget=forms.PasswordInput)
    password1 = forms.CharField(label="كلمة المرور الجديدة", widget=forms.PasswordInput)
    password2 = forms.CharField(label="تأكيد كلمة المرور الجديدة", widget=forms.PasswordInput)

    def clean(self):
        cleaned = super().clean()
        first = cleaned.get("password1")
        second = cleaned.get("password2")
        if first and second and first != second:
            self.add_error("password2", "كلمتا المرور مش متطابقتين")
        if first:
            _validate_password(first, getattr(self, "user", None))
        return cleaned


class LinkForm(forms.Form):
    """Asking this center to link the account, in one role."""

    role = forms.ChoiceField(
        label="أنا",
        choices=[
            (AccountRequest.ROLE_STUDENT, "طالب"),
            (AccountRequest.ROLE_TEACHER, "مدرس"),
            (AccountRequest.ROLE_ASSISTANT, "مساعد على الاستقبال"),
        ],
    )
    target = forms.CharField(
        label="كود الطالب أو اسمك في السنتر",
        max_length=120,
        required=False,
        help_text="الطالب: كود الطالب اللي الإدارة مدياهوله. المدرس: الاسم اللي مسجل بيه في السنتر.",
    )
    note = forms.CharField(label="ملاحظة (اختياري)", max_length=200, required=False)


# The alphabet a recovery code is drawn from: no 0/O and no 1/I, so a person
# reading it off a screen cannot mix them up.
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_LENGTH = 12  # 12 characters of this alphabet is about 60 bits


def _normalise_code(value):
    """The code as it is compared: no dash, no spaces, upper case.

    The dash is only there to make the code easy to read and to type; a person
    may type it with the dash, without it, or with a space in its place.
    """
    return "".join(ch for ch in str(value or "") if ch not in "- ").upper()


def _store_recovery(user):
    """Give the account a fresh recovery code and return it in clear, once."""
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    row, _created = AccountSecurity.objects.get_or_create(user=user)
    row.recovery_hash = make_password(_normalise_code(code))
    row.save(update_fields=["recovery_hash"])
    # three groups of four: easy to read out, easy to type
    return "-".join(code[index:index + 4] for index in range(0, CODE_LENGTH, 4))


def _recovery_matches(user, code):
    row = AccountSecurity.objects.filter(user=user).first()
    if row is None or not row.recovery_hash:
        return False
    return check_password(_normalise_code(code), row.recovery_hash)


def signup_view(request):
    """Make an account: a username and a password the person chooses himself."""
    if role_of(request.user) is not None:
        return redirect(_landing_for(role_of(request.user)))
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = get_user_model().objects.create_user(
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password1"],
                first_name=(form.cleaned_data.get("name") or "")[:150],
            )
            code = _store_recovery(user)
        login(request, user)
        return render(request, "accounts/reset_done.html", {"code": code, "regenerated": False})
    return render(request, "accounts/signup.html", {"form": form, "center": Center.get()})


def account_home(request):
    """The account's own page: what it is, and how to join this center."""
    if not request.user.is_authenticated:
        return redirect("login")
    role = role_of(request.user)
    home = ROLE_HOME.get(role)
    pending = (
        AccountRequest.objects.filter(user=request.user, status=AccountRequest.STATUS_PENDING)
        .first()
    )
    decided = (
        AccountRequest.objects.filter(user=request.user)
        .exclude(status=AccountRequest.STATUS_PENDING)
        .first()
    )
    return render(
        request,
        "accounts/account.html",
        {
            "pending": pending,
            "decided": decided,
            "form": LinkForm(),
            "role": role,
            "role_label": ROLE_LABEL.get(role, ""),
            "home_url": reverse(home) if home else "",
            "center": Center.get(),
        },
    )


@require_POST
def account_link(request):
    """Ask this center to link the account. The manager approves it."""
    if not request.user.is_authenticated:
        return redirect("login")
    if role_of(request.user) is not None:
        messages.info(request, "حسابك مربوط بالسنتر بالفعل.")
        return redirect("self_account")
    form = LinkForm(request.POST)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("self_account")
    if AccountRequest.objects.filter(
        user=request.user, status=AccountRequest.STATUS_PENDING
    ).exists():
        messages.info(request, "عندك طلب مستني موافقة الإدارة بالفعل.")
        return redirect("self_account")
    AccountRequest.objects.create(
        user=request.user,
        role=form.cleaned_data["role"],
        target=(form.cleaned_data.get("target") or "").strip()[:120],
        note=(form.cleaned_data.get("note") or "").strip()[:200],
    )
    messages.success(
        request, "تم إرسال الطلب. الإدارة هتوافق عليه، وبعدها هتشوف شاشتك على طول."
    )
    return redirect("self_account")


def account_change_password(request):
    """Change your own password. Any signed-in account, whatever its role."""
    if not request.user.is_authenticated:
        return redirect("login")
    form = ChangePasswordForm(request.POST or None)
    form.user = request.user
    if request.method == "POST" and form.is_valid():
        if not request.user.check_password(form.cleaned_data["current"]):
            messages.error(request, "كلمة المرور الحالية غلط.")
        else:
            request.user.set_password(form.cleaned_data["password1"])
            request.user.save(update_fields=["password"])
            login(request, request.user)
            messages.success(request, "تم تغيير كلمة المرور.")
            return redirect(_landing_for(role_of(request.user)))
    return render(
        request,
        "accounts/account_password.html",
        {"form": form, "center": Center.get()},
    )


def _reset_key(request, username):
    """One counter per center, per address, per username.

    Usernames are only unique inside a center, so a counter without the center
    would let eight wrong codes typed in one center lock a same-named account
    in another.
    """
    from control import current

    ip = request.META.get("REMOTE_ADDR", "")
    center = current.get_alias() or "local"
    return f"reset-fail:{center}:{ip}:{(username or '').strip().lower()}"


def _too_many_resets(key):
    return cache.get(key, 0) >= FAIL_LIMIT


def _record_reset_failure(key):
    try:
        cache.add(key, 0, FAIL_WINDOW)
        cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, FAIL_WINDOW)


def account_reset(request):
    """A forgotten password, with the account's own recovery code.

    A code is a secret like a password, so a wrong one counts: after
    ``FAIL_LIMIT`` tries from the same address the form stops answering for
    ``FAIL_WINDOW``, which is what makes guessing a code pointless.
    """
    if request.user.is_authenticated:
        return redirect("self_account")
    form = RecoverForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        key = _reset_key(request, form.cleaned_data.get("username"))
        if _too_many_resets(key):
            messages.error(request, "محاولات كتير. استنى ربع ساعة وجرب تاني.")
            return render(
                request,
                "accounts/account_reset.html",
                {"form": RecoverForm(), "center": Center.get()},
            )
        user = (
            get_user_model()
            .objects.filter(username__iexact=(form.cleaned_data.get("username") or "").strip())
            .first()
        )
        if user is None or not _recovery_matches(user, form.cleaned_data.get("code")):
            _record_reset_failure(key)
            messages.error(request, "اسم المستخدم أو كود الاسترجاع غلط.")
        else:
            cache.delete(key)
            user.set_password(form.cleaned_data["password1"])
            user.save(update_fields=["password"])
            code = _store_recovery(user)  # a new code each time
            return render(request, "accounts/reset_done.html", {"code": code})
    return render(
        request,
        "accounts/account_reset.html",
        {"form": form, "center": Center.get()},
    )


@require_POST
def account_new_code(request):
    """Show a fresh recovery code to the account holder.

    The current password is asked for first: a phone left open must not be
    enough to mint a code that takes the account over for good.
    """
    if not request.user.is_authenticated:
        return redirect("login")
    if not request.user.check_password((request.POST.get("current") or "").strip()):
        messages.error(request, "كلمة المرور الحالية غلط، فالكود مابتغيرش.")
        return redirect("self_account")
    code = _store_recovery(request.user)
    return render(request, "accounts/reset_done.html", {"code": code, "regenerated": True})
