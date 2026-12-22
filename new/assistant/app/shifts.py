from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from assistant.app.payload import _assistant_public
from assistant.app.payload import _shift_payload
from center import services
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import api_manager

@require_safe
@api_manager
def assistant_me(request):
    """His own log and month figure: what the two buttons have recorded."""
    assistant = _assistant(request)
    if assistant is None:
        return _error("الحساب ده مش حساب مساعد.", 403, "not_assistant")
    key = request.GET.get("month") or None
    return _json(
        {
            "assistant": _assistant_public(assistant),
            "today": services.assistant_day_state(assistant),
            "month": services.assistant_month_stats(assistant, key),
            "log": services.assistant_log(assistant, key),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def assistant_checkin(request):
    """The حضور button on the assistant's phone."""
    assistant = _assistant(request)
    if assistant is None:
        return _error("الحساب ده مش حساب مساعد.", 403, "not_assistant")
    body = _body(request) or {}
    result = services.assistant_check_in(assistant, device=str(body.get("device") or ""))
    return _json(_shift_payload(request, result["status"], result["shift"]))


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def assistant_checkout(request):
    """The انصراف button on the assistant's phone."""
    assistant = _assistant(request)
    if assistant is None:
        return _error("الحساب ده مش حساب مساعد.", 403, "not_assistant")
    body = _body(request) or {}
    result = services.assistant_check_out(assistant, device=str(body.get("device") or ""))
    return _json(_shift_payload(request, result["status"], result["shift"]))
