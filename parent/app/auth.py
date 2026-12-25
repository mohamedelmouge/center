"""Sign-in for the parent app: the phone the center registered, one token per device."""
from functools import wraps

from django.contrib.auth import authenticate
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
from api.session import sign_in_failed
from center.models.center import Center
from parent import services as parent_services


def api_parent(view):
    """Every parent API page: a live token and a ParentProfile behind it."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        row, blocked = open_session(request)
        if blocked is not None:
            return blocked
        profile = getattr(row.user, "parent_profile", None)
        if profile is None:
            return _error("الحساب ده مش حساب ولي أمر.", 403, "not_parent")
        request.parent_profile = profile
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
    phone, password, key, error = login_form(
        request, ("phone", "username"), "اكتب رقم الموبايل وكلمة السر."
    )
    if error is not None:
        return error
    user = authenticate(request, username=phone, password=password)
    if user is None or getattr(user, "parent_profile", None) is None:
        account_services.record_failed(phone, request)
        return sign_in_failed(key, "الرقم أو كلمة السر غلط.", account_key=_account_fail_key(phone))
    account_services.record_ok(phone, user, request)
    return sign_in(user, key, {"children": parent_services.child_rows(user)},
                    account_key=_account_fail_key(phone))


@csrf_exempt
@require_http_methods(["POST"])
@api_parent
def logout(request):
    request.api_token.delete()
    return _json({"ok": True})
