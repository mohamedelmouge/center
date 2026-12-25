"""Changing your own password, for every app that has a login.

The same rules everywhere: the current password has to be right, the new one has
to pass Django's validators, and the temporary flag clears only when the account
chose the password itself.
"""
import json

from django.contrib.auth import update_session_auth_hash
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from accounts import services as account_services
from api.json import error as _error
from api.json import json_response as _json


def _body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def change_password(request, user):
    """The shared body of every change-password endpoint."""
    body = _body(request)
    current = str(body.get("current") or body.get("old_password") or "")
    new = str(body.get("new") or body.get("new_password") or "")
    if not new:
        return _error("اكتب كلمة السر الجديدة.", 400, "missing")
    if not user.check_password(current):
        return _error("كلمة السر الحالية غلط.", 400, "bad_current")
    problems = account_services.password_problems(new, user)
    if problems:
        return _error(" ".join(problems), 400, "weak_password")
    if new == current:
        return _error("كلمة السر الجديدة لازم تكون مختلفة عن القديمة.", 400, "same_password")
    account_services.set_password(user, new, must_change=False)
    if request.user.is_authenticated and request.user.pk == user.pk:
        update_session_auth_hash(request, user)
    return _json({"ok": True, "message": "تم تغيير كلمة السر."})
