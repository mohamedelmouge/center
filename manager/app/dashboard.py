import logging

from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import date_payload as _date_payload
from api.tokens import money_payload as _money
from center import services
from attendance.models.attendance import Attendance
from groupe.models.group import Group
from student.models.student import Student
from manager.app.base import _assistant
from manager.app.base import _group_in_scope
from manager.app.base import api_manager
from manager.app.payload import _group_payload
from manager.app.payload import _manager_payload
from manager.app.payload import _month_payload

logger = logging.getLogger(__name__)

@require_safe
@api_manager
def home(request):
    key = services.month_key()
    day = services.today()
    assistant = _assistant(request)
    if assistant is None:
        try:
            services.ensure_assistant_month_notices()
        except Exception:  # a notice must never take the dashboard down
            logger.exception("assistant month notice failed")
        try:
            services.purge_notices()
        except Exception:  # cleaning up must never take the dashboard down
            logger.exception("notice purge failed")
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    payload = {
            "center": _center_payload(),
            "manager": _manager_payload(request.api_user),
            "today": _date_payload(day),
            "month": _month_payload(key),
            "revenue": _money(revenue["total"]),
            "expenses": _money(expenses["total"]),
            "net": _money(revenue["total"] - expenses["total"]),
            "counts": {
                "students": Student.objects.filter(active=True).count(),
                "groups": Group.objects.count(),
                "present_today": Attendance.objects.filter(date=day).count(),
                "unpaid": services.unpaid_count(key),
            },
            "groups": [
                _group_payload(group, day)
                for group in services.groups_today(day)
                if _group_in_scope(request, group)
            ],
            "recent": [
                {
                    "date": _date_payload(row["date"]),
                    "text": row["text"],
                    "kind": row["kind"],
                }
                for row in services.recent_activity(6)
            ],
        }
    if assistant is not None:
        payload["shift"] = services.assistant_day_state(assistant, day)
        payload["shift_month"] = services.assistant_month_stats(assistant, key)
    else:
        payload["assistants_today"] = [
            {
                "id": row["assistant"].pk,
                "name": row["name"],
                "today": row["today"],
                "month": row["month"],
            }
            for row in services.assistants_overview(day=day, key=key)
        ]
    return _json(payload)
