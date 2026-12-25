"""One place that turns a request into a signed-in session, or an error.

Every app API (manager, assistant, student, parent) starts the same way: the
device gate, then a live token, then an account that is still allowed in. That
preamble lives here once; each app's decorator adds only its own role rule.
"""
from django.utils import timezone

from api.devices_guard import guard as _device_guard
from api.json import error as _error
from api.models.token import ApiToken
from accounts import services as account_services
from api.tokens import ACCOUNT_FAIL_LIMIT
from api.tokens import FAIL_LIMIT
from api.tokens import account_fail_key as _account_fail_key
from api.tokens import slide_expiry
from api.tokens import token_from as _token_from


SUSPENDED = "الحساب موقوف. كلّم إدارة السنتر."

# The few paths that still work while a temporary password is in force.
CHANGE_PATHS = ("/api/password/", "/api/manage/password/", "/api/parent/password/",
                "/api/teacher/password/", "/api/manage/logout/", "/api/logout/",
                "/api/parent/logout/", "/api/teacher/logout/", "/api/manage/me/",
                "/api/manage/ping/", "/api/teacher/ping/")


def _changing_password(path):
    return any((path or "").startswith(prefix) for prefix in CHANGE_PATHS)


def open_session(request, suspended=SUSPENDED):
    """Return ``(token_row, None)`` for a live session, or ``(None, response)``."""
    device, blocked = _device_guard(request)
    if blocked is not None:
        return None, blocked
    key = _token_from(request)
    if not key:
        return None, _error("سجّل الدخول الأول.", 401, "no_token")
    row = ApiToken.objects.select_related("user").filter(key=key).first()
    if row is None:
        return None, _error("الجلسة انتهت. سجّل الدخول تاني.", 401, "bad_token")
    if row.device_id and row.device_id != device.pk:
        return None, _error("المفتاح ده لجهاز تاني. سجّل الدخول من الجهاز ده.", 401, "wrong_device")
    if not row.user.is_active:
        return None, _error(suspended, 403, "suspended")
    if row.expired():
        row.delete()
        return None, _error("انتهت صلاحية الجلسة. سجّل الدخول تاني.", 401, "expired")
    if account_services.needs_change(row.user) and not _changing_password(request.path):
        return None, _error(
            "كلمة السر دي مؤقتة. غيّرها الأول من شاشة كلمة السر.",
            403,
            "must_change_password",
        )
    ApiToken.objects.filter(pk=row.pk).update(last_used_at=timezone.now())
    slide_expiry(row)
    request.api_token = row
    request.user = row.user
    return row, None


def login_form(request, fields, missing_message):
    """Read a sign-in body and apply the rules that come before the account lookup.

    ``fields`` are the body keys that carry the handle, in order of preference
    (the app's own name first, then the older one it used to send).
    Returns ``(handle, password, fail_key, error)``; when error is not None the
    caller returns it as the response.
    """
    import json

    from django.core.cache import cache

    from api.tokens import fail_key as _fail_key
    from center.auth.limits import FAIL_LIMIT

    _device, blocked = _device_guard(request)
    if blocked is not None:
        return "", "", "", blocked
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return "", "", "", _error("طلب غير صالح.", 400, "bad_json")
    if not isinstance(body, dict):
        return "", "", "", _error("طلب غير صالح.", 400, "bad_json")
    handle = ""
    for field in fields:
        handle = str(body.get(field) or "").strip()
        if handle:
            break
    password = str(body.get("password") or "")
    if not handle or not password:
        return "", "", "", _error(missing_message, 400, "missing")
    key = _fail_key(request, handle)
    if cache.get(key, 0) >= FAIL_LIMIT:
        return "", "", "", _error("محاولات دخول كتير. استنى ربع ساعة وجرب تاني.", 429, "too_many")
    if cache.get(_account_fail_key(handle), 0) >= ACCOUNT_FAIL_LIMIT:
        return "", "", "", _error("محاولات دخول كتير على الحساب ده. استنى ربع ساعة وجرب تاني.", 429, "too_many")
    return handle, password, key, None


def sign_in(user, fail_key, payload, account_key=None):
    """Clear the failure count, issue a token, and answer with the app's payload."""
    from django.core.cache import cache

    from api.json import json_response as _json
    from api.tokens import center_payload as _center_payload
    from api.tokens import issue_token

    cache.delete(fail_key)
    if account_key:
        cache.delete(account_key)
    token = issue_token(user)
    body = dict(payload)
    body["token"] = token
    body["center"] = _center_payload()
    return _json(body)


def sign_in_failed(fail_key, message, code="bad_credentials", account_key=None):
    """Count the miss and answer in the app's usual shape."""
    from api.tokens import record_failure as _record_failure

    _record_failure(fail_key)
    if account_key:
        _record_failure(account_key)
    return _error(message, 401, code)
