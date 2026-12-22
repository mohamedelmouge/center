from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.core.cache import cache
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
from center import access
from center import services
from center.auth.limits import FAIL_LIMIT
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
    device, blocked = _device_guard(request)
    if blocked is not None:
        return blocked
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")

    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not username or not password:
        return _error("اكتب اسم المستخدم وكلمة السر.", 400, "missing")

    key = _fail_key(request, username)
    if cache.get(key, 0) >= FAIL_LIMIT:
        return _error("محاولات دخول كتير. استنى ربع ساعة وجرب تاني.", 429, "too_many")

    user = authenticate(request, username=username, password=password)
    if user is None:
        if get_user_model().objects.filter(username=username, is_active=False).exists():
            return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
        _record_failure(key)
        return _error("اسم المستخدم أو كلمة السر غلط.", 401, "bad_credentials")
    if not user.is_active:
        return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
    if access.role_of(user) not in (access.ROLE_MANAGER, access.ROLE_ASSISTANT):
        # Right password, wrong app: this is the student's account.
        return _error("الحساب ده حساب طالب. التطبيق ده لإدارة السنتر.", 403, "not_manager")

    cache.delete(key)
    return _json(
        {
            "token": issue_token(user),
            "manager": _manager_payload(user),
            "center": _center_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def logout(request):
    request.api_token.delete()
    return _json({"ok": True})


@require_safe
@api_manager
def me(request):
    return _json(
        {
            "manager": _manager_payload(request.api_user),
            "center": _center_payload(),
            "counts": services.counts(),
            # The choices the forms offer come from the model, so the app never
            # keeps its own copy of a label the database owns.
            "options": {
                "pay_types": [
                    {"value": value, "label": label} for value, label in Student.PAY_CHOICES
                ],
                "payment_kinds": [
                    {"value": value, "label": label} for value, label in Payment.KIND_CHOICES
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
