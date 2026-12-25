from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import account_fail_key as _account_fail_key
from api.session import login_form
from accounts import services as account_services
from api.session import sign_in
from api.session import sign_in_failed
from api.tokens import center_payload as _center_payload
from center import access
from center import services
from center.models.center import Center
from payment.models.payment import Payment
from student.models.student import Student
from manager.app.base import _body
from manager.app.base import api_manager
from manager.app.payload import _manager_payload

@require_safe
def ping(request):
    """Lets the app check it reached the right server before signing in."""
    center = Center.get()
    return _json(
        {
            "app": "manager",
            "ok": True,
            "center": {"name": center.name, "currency": center.currency},
            "api": 1,
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    username, password, key, error = login_form(
        request, ("username",), "اكتب اسم المستخدم وكلمة السر."
    )
    if error is not None:
        return error
    user = authenticate(request, username=username, password=password)
    if user is None:
        if get_user_model().objects.filter(username=username, is_active=False).exists():
            return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
        account_services.record_failed(username, request)
        return sign_in_failed(key, "اسم المستخدم أو كلمة السر غلط.", account_key=_account_fail_key(username))
    if not user.is_active:
        return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
    if access.role_of(user) not in (access.ROLE_MANAGER, access.ROLE_ASSISTANT):
        # Right password, wrong app: this is the student's account.
        return _error("الحساب ده حساب طالب. التطبيق ده لإدارة السنتر.", 403, "not_manager")
    account_services.record_ok(username, user, request)
    return sign_in(user, key, {
        "manager": _manager_payload(user),
        "must_change_password": account_services.needs_change(user),
    }, account_key=_account_fail_key(username))


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def password(request):
    """Change my own password (the first thing a temporary one has to do)."""
    from api.password import change_password

    return change_password(request, request.api_user)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def logout(request):
    """End this session - or every session this account has, when he asks."""
    body = _body(request) or {}
    if str(body.get("all") or "").lower() in ("1", "true", "yes", "all"):
        account_services.logout_everywhere(request.api_user)
        return _json({"ok": True, "all": True})
    request.api_token.delete()
    return _json({"ok": True})


@require_safe
@api_manager
def me(request):
    return _json(
        {
            "manager": _manager_payload(request.api_user),
            "permissions": account_services.permissions_for(request.api_user),
            "center": _center_payload(),
            "counts": services.counts(),
            # The choices the forms offer come from the model, so the app never
            # keeps its own copy of a label the database owns.
            "options": {
                # the phone still speaks the word for a kind; the number is
                # what the row stores
                "payment_kinds": [
                    {"value": Payment.KIND_CODES[number], "label": label}
                    for number, label in Payment.KIND_CHOICES
                ],
                "school_stages": [
                    {"value": value, "label": label} for value, label in Student.SCHOOL_STAGE_CHOICES
                ],
                "school_grades": {
                    value: [{"value": g, "label": l} for g, l in services.school_grade_options(value)]
                    for value, _label in Student.SCHOOL_STAGE_CHOICES
                },
            },
        }
    )
