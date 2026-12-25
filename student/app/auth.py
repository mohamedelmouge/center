from functools import wraps

from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import account_fail_key as _account_fail_key
from accounts import services as account_services
from api.session import login_form
from api.session import open_session
from api.session import sign_in
from api.tokens import record_failure as _record_failure
from center.access.roles import student_profile
from center.models.center import Center
from student.models.student import Student
from api.models.token import ApiToken
from student.app.payload import _student_payload

def api_student(view):
    """Every API page: a live token, an active account, and a Student row."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        row, blocked = open_session(request)
        if blocked is not None:
            return blocked
        student = student_profile(row.user)
        if row.user.is_staff or student is None:
            return _error("الحساب ده مش حساب طالب.", 403, "not_student")
        request.api_student = student
        return view(request, *args, **kwargs)

    return wrapper


@require_safe
def ping(request):
    """Lets the app check it reached the right server before signing in."""
    center = Center.get()
    return _json(
        {
            "app": "student",
            "ok": True,
            "center": {"name": center.name, "currency": center.currency},
            "api": 1,
        }
    )


def _account_for_number(request, number, password):
    """The account behind a typed student number.

    Returns ``(user, student, error)``. The number is looked up in the database
    as ``Student.code``, so an account whose username is something else still
    signs in with its number. Only if no student carries that number do we try
    it as a username, which keeps an account made before the number-only
    sign-in working.
    """
    student = Student.objects.select_related("user").filter(code__iexact=number).first()
    if student is not None:
        user = student.user
        if user is None:
            return None, None, _error("مفيش حساب دخول للطالب ده. كلّم إدارة السنتر.", 403, "no_account")
        if not user.is_active:
            return None, None, _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        if not user.check_password(password):
            return None, None, _error("رقم الطالب أو كلمة السر غلط.", 401, "bad_credentials")
        if user.is_staff:
            return None, None, _error("الحساب ده حساب إدارة. التطبيق ده لنسخة الطالب.", 403, "manager_account")
        return user, student, None

    user = authenticate(request, username=number, password=password)
    if user is None:
        # A suspended account fails authentication too; say so plainly instead
        # of sending the student after a password they typed correctly.
        if get_user_model().objects.filter(username=number, is_active=False).exists():
            return None, None, _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        return None, None, _error("رقم الطالب أو كلمة السر غلط.", 401, "bad_credentials")
    if not user.is_active:
        return None, None, _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
    if user.is_staff:
        return None, None, _error("الحساب ده حساب إدارة. التطبيق ده لنسخة الطالب.", 403, "manager_account")
    profile = student_profile(user)
    if profile is None:
        return None, None, _error("الحساب ده مش مربوط بطالب. كلّم إدارة السنتر.", 403, "no_student")
    return user, profile, None


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    number, password, key, error = login_form(
        request, ("code", "username"), "اكتب رقم الطالب وكلمة السر."
    )
    if error is not None:
        return error
    user, student, error = _account_for_number(request, number, password)
    if error is not None:
        if error.status_code == 401:
            _record_failure(key)
            _record_failure(_account_fail_key(number))
            account_services.record_failed(number, request)
        return error
    account_services.record_ok(number, user, request)
    return sign_in(user, key, {"student": _student_payload(student)},
                   account_key=_account_fail_key(number))


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def logout(request):
    ApiToken.objects.filter(pk=request.api_token.pk).delete()
    return _json({"ok": True})
