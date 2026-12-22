from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import date_payload as _date_payload
from assistant.app.payload import _assistant_public
from center import services
from assistant.models.assistant import Assistant
from manager.app.base import _manager_only
from manager.app.base import api_manager
from manager.app.payload import _month_payload

@require_safe
@api_manager
def assistants(request):
    """The manager's view: who is in today, and each one's month figure."""
    guard = _manager_only(request)
    if guard is not None:
        return guard
    key = request.GET.get("month") or None
    day = services.today()
    return _json(
        {
            "month": _month_payload(key),
            "today": _date_payload(day),
            "assistants": [
                {
                    "id": row["assistant"].pk,
                    "name": row["name"],
                    "username": row["username"],
                    "active": row["active"],
                    "groups": [group.name for group in row["groups"]],
                    "today": row["today"],
                    "month": row["month"],
                }
                for row in services.assistants_overview(day=day, key=key)
            ],
        }
    )


@require_safe
@api_manager
def assistant_detail(request, pk):
    """One assistant's month: the figure and the day-by-day log."""
    guard = _manager_only(request)
    if guard is not None:
        return guard
    assistant = Assistant.objects.select_related("user").filter(pk=pk).first()
    if assistant is None:
        return _error("المساعد ده مش موجود.", 404, "not_found")
    key = request.GET.get("month") or None
    return _json(
        {
            "assistant": _assistant_public(assistant),
            "today": services.assistant_day_state(assistant),
            "month": services.assistant_month_stats(assistant, key),
            "log": services.assistant_log(assistant, key),
        }
    )
