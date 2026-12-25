"""The teacher's door into the phone app, and the rule every other teacher page shares."""
from functools import wraps

from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from accounts import services as account_services
from api.json import error as _error
from api.json import json_response as _json
from api.session import login_form
from api.session import open_session
from api.session import sign_in
from api.session import sign_in_failed
from api.tokens import account_fail_key as _account_fail_key
from center.access.roles import ROLE_TEACHER
from center.access.roles import role_of
from center.access.roles import teacher_profile
from center.models.center import Center


def api_teacher(view):
    """Every teacher page: a live token, an active account, and a Teacher row."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        row, blocked = open_session(request)
        if blocked is not None:
            return blocked
        teacher = teacher_profile(row.user)
        if role_of(row.user) != ROLE_TEACHER or teacher is None:
            return _error("الحساب ده مش حساب مدرس.", 403, "not_teacher")
        request.api_teacher = teacher
        return view(request, *args, **kwargs)

    return wrapper


@require_safe
def ping(request):
    center = Center.get()
    return _json(
        {
            "app": "teacher",
            "ok": True,
            "center": {"name": center.name, "currency": center.currency},
            "api": 1,
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    username, password, key, error = login_form(
        request, ("username", "code"), "اكتب اسم المستخدم وكلمة السر."
    )
    if error is not None:
        return error
    user = authenticate(request, username=username, password=password)
    if user is None:
        if get_user_model().objects.filter(username=username, is_active=False).exists():
            return _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        account_services.record_failed(username, request)
        return sign_in_failed(
            key, "اسم المستخدم أو كلمة السر غلط.", account_key=_account_fail_key(username)
        )
    if not user.is_active:
        return _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
    teacher = teacher_profile(user)
    if teacher is None:
        return _error("الحساب ده مش حساب مدرس.", 403, "not_teacher")
    account_services.record_ok(username, user, request)
    from teacher.app.payload import _teacher_payload

    return sign_in(
        user,
        key,
        {
            "teacher": _teacher_payload(teacher),
            "must_change_password": account_services.needs_change(user),
        },
        account_key=_account_fail_key(username),
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_teacher
def logout(request):
    request.api_token.delete()
    return _json({"ok": True})


@csrf_exempt
@require_http_methods(["POST"])
@api_teacher
def password(request):
    """Change my own password: the first thing a temporary one has to do."""
    from api.password import change_password

    return change_password(request, request.user)


@require_safe
@api_teacher
def home(request):
    from teacher.app.payload import teacher_home

    return _json(teacher_home(request.api_teacher))
