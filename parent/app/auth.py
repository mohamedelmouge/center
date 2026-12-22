"""Sign-in for the parent app: the phone the center registered, one token per device."""
import json
from functools import wraps

from django.contrib.auth import authenticate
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
from api.tokens import token_from as _token_from
from center.auth.limits import FAIL_LIMIT
from center.models.center import Center
from parent import services as parent_services


def api_parent(view):
    """Every parent API page: a live token and a ParentProfile behind it."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        device, blocked = _device_guard(request)
        if blocked is not None:
            return blocked
        key = _token_from(request)
        if not key:
            return _error("سجّل الدخول الأول.", 401, "no_token")
        from api.models.token import ApiToken

        row = ApiToken.objects.select_related("user").filter(key=key).first()
        if row is None:
            return _error("الجلسة انتهت. سجّل الدخول تاني.", 401, "bad_token")
        if row.device_id and row.device_id != device.pk:
            return _error("المفتاح ده لجهاز تاني. سجّل الدخول من الجهاز ده.", 401, "wrong_device")
        if not row.user.is_active:
            return _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        profile = getattr(row.user, "parent_profile", None)
        if profile is None:
            return _error("الحساب ده مش حساب ولي أمر.", 403, "not_parent")
        request.api_token = row
        request.parent_profile = profile
        request.user = row.user
        return view(request, *args, **kwargs)

    return wrapper


@require_safe
def ping(request):
    center = Center.get()
    return _json(
        {"app": "parent", "ok": True, "center": {"name": center.name, "currency": center.currency}, "api": 1}
    )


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
    phone = str(body.get("phone") or body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not phone or not password:
        return _error("اكتب رقم الموبايل وكلمة السر.", 400, "missing")
    key = _fail_key(request, phone)
    if cache.get(key, 0) >= FAIL_LIMIT:
        return _error("محاولات دخول كتير. استنى ربع ساعة وجرب تاني.", 429, "too_many")
    user = authenticate(request, username=phone, password=password)
    if user is None or getattr(user, "parent_profile", None) is None:
        _record_failure(key)
        return _error("الرقم أو كلمة السر غلط.", 401, "bad_credentials")
    cache.delete(key)
    token = issue_token(user)
    return _json(
        {
            "token": token,
            "children": parent_services.child_rows(user),
            "center": _center_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_parent
def logout(request):
    request.api_token.delete()
    return _json({"ok": True})
