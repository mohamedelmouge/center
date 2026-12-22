from functools import wraps
import json

from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.devices_guard import guard as _device_guard
from api.json import error as _error
from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import fail_key as _fail_key
from api.tokens import issue_token
from api.tokens import record_failure as _record_failure
from api.tokens import token_from as _token_from
from center.access.roles import student_profile
from center.auth.limits import FAIL_LIMIT
from center.models.center import Center
from student.models.student import Student
from api.models.token import ApiToken
from student.app.payload import _student_payload

def api_student(view):
    """Every API page: a live token, an active account, and a Student row."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        device, blocked = _device_guard(request)
        if blocked is not None:
            return blocked
        key = _token_from(request)
        if not key:
            return _error("سجّل الدخول الأول.", 401, "no_token")
        row = ApiToken.objects.select_related("user").filter(key=key).first()
        if row is None:
            return _error("الجلسة انتهت. سجّل الدخول تاني.", 401, "bad_token")
        if row.device_id and row.device_id != device.pk:
            return _error("المفتاح ده لجهاز تاني. سجّل الدخول من الجهاز ده.", 401, "wrong_device")
        if not row.user.is_active:
            return _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        student = student_profile(row.user)
        if row.user.is_staff or student is None:
            return _error("الحساب ده مش حساب طالب.", 403, "not_student")
        ApiToken.objects.filter(pk=row.pk).update(last_used_at=timezone.now())
        request.api_token = row
        request.api_student = student
        request.user = row.user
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
    device, blocked = _device_guard(request)
    if blocked is not None:
        return blocked
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _error("طلب غير صالح.", 400, "bad_json")
    if not isinstance(body, dict):
        return _error("طلب غير صالح.", 400, "bad_json")

    # "code" is what the app sends; "username" is accepted from an app version
    # installed before the number-only sign-in, and carries the same number.
    number = str(body.get("code") or body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not number or not password:
        return _error("اكتب رقم الطالب وكلمة السر.", 400, "missing")

    key = _fail_key(request, number)
    if cache.get(key, 0) >= FAIL_LIMIT:
        return _error("محاولات دخول كتير. استنى ربع ساعة وجرب تاني.", 429, "too_many")

    user, student, error = _account_for_number(request, number, password)
    if error is not None:
        if error.status_code == 401:
            _record_failure(key)
        return error

    cache.delete(key)
    token = issue_token(user)

    return _json(
        {
            "token": token,
            "student": _student_payload(student),
            "center": _center_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def logout(request):
    ApiToken.objects.filter(pk=request.api_token.pk).delete()
    return _json({"ok": True})
