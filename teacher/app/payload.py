"""What a teacher's phone is allowed to know: his classes and his money for the month."""
from api.tokens import money_payload as _money
from center import services
from report import services as report


def _teacher_payload(teacher):
    return {
        "name": teacher.name,
        "subject": teacher.subject.name if teacher.subject_id else "",
        "phone": teacher.phone,
    }


def _classes(teacher):
    rows = []
    for group in teacher.groups.select_related("subject").order_by("subject__name"):
        day = services.next_session_date(group)
        rows.append(
            {
                "code": group.code,
                "name": group.name,
                "days": "، ".join(group.weekday_labels()),
                "time": group.time.strftime("%H:%M") if group.time else "",
                "next_day": services.date_label(day) if day else "",
            }
        )
    return rows


def teacher_home(teacher, key=None):
    """His page: the classes, the next meeting of each, and the month's money."""
    key = services.month_key(key)
    return {
        "teacher": _teacher_payload(teacher),
        "classes": _classes(teacher),
        "month": {
            "key": key,
            "label": services.month_label(key),
            "sessions": report.teacher_sessions(teacher, key),
            "due": _money(report.teacher_due(teacher, key)),
        },
    }
