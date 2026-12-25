from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import date_payload as _date_payload
from api.tokens import money_payload as _money
from center import services
from teacher.models import Teacher
from manager.app.base import MAX_LIST
from manager.app.base import api_manager
from manager.app.payload import _month_payload

@require_safe
@api_manager
def reports(request):
    key = services.month_key(request.GET.get("month") or None)
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    teachers = []
    for teacher in Teacher.objects.order_by("name"):
        teachers.append(
            {
                "id": teacher.pk,
                "name": teacher.name,
                "subject": teacher.subject.name if teacher.subject_id else "",
                "phone": teacher.phone,
                "sessions": services.teacher_sessions(teacher, key),
                "due": _money(services.teacher_due(teacher, key)),
            }
        )
    return _json(
        {
            "center": _center_payload(),
            "month": _month_payload(key),
            "revenue": {
                "total": _money(revenue["total"]),
                "payments": _money(revenue["payments_total"]),
                "extra": _money(revenue["extra_total"]),
            },
            "expenses": {
                "total": _money(expenses["total"]),
                "rows": [
                    {
                        "id": row.pk,
                        "date": _date_payload(row.date),
                        "title": row.title,
                        "category": row.category_name,
                        "amount": _money(row.amount),
                    }
                    for row in expenses["rows"][:MAX_LIST]
                ],
            },
            "net": _money(revenue["total"] - expenses["total"]),
            "attendance_rate": services.attendance_rate(key),
            "groups": [
                {
                    "group": row["group"].name,
                    "teacher": row["group"].teacher.name if row["group"].teacher else "",
                    "days": row["days"],
                    "present": row["present"],
                    "absent": row["absent"],
                    "rate": row["rate"],
                }
                for row in services.group_report(key)
            ],
            "absent": [
                {
                    "student": row["student"].name,
                    "code": row["student"].code,
                    "absent": row["absent"],
                    "groups": row.get("groups", []),
                }
                for row in services.absent_ranking(key, limit=8)
            ],
            "teachers": teachers,
        }
    )
