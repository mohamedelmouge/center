from decimal import Decimal

from django.db.models import Count

from api.tokens import date_payload as _date_payload
from api.tokens import money_payload as _money
from center import access
from center import services
from attendance.models.attendance import Attendance

def _strip_money(payload):
    """Drop every money figure from a payload, at any depth."""
    if isinstance(payload, dict):
        return {key: _strip_money(value) for key, value in payload.items() if key not in MONEY_KEYS}
    if isinstance(payload, list):
        return [_strip_money(item) for item in payload]
    return payload


def _manager_payload(user):
    name = (user.get_full_name() or "").strip() or user.username
    role = access.role_of(user) or access.ROLE_MANAGER
    return {
        "username": user.username,
        "name": name,
        "superuser": user.is_superuser,
        "role": role,
        "assistant": role == access.ROLE_ASSISTANT,
    }


def _attended_counts(students, key=None):
    """Attendance this month for a list of students, in one query."""
    first, last = services.month_bounds(key)
    rows = (
        Attendance.objects.filter(student__in=students, date__gte=first, date__lte=last)
        .values("student_id")
        .annotate(total=Count("id"))
    )
    return {row["student_id"]: row["total"] for row in rows}


def _subject_rows(student, key=None):
    """Every subject this student is in, with what its month costs and whether it is paid."""
    rows = []
    for enrollment in student.enrollments.all():
        if not enrollment.active or not enrollment.group_id:
            continue
        group = enrollment.group
        rows.append(
            {
                "id": group.pk,
                "code": group.code,
                "name": group.name,
                "due": _money(enrollment.due),
                "per": group.sessions_per_month,
                "paid": services.month_paid(student, key, group),
                "main": group.pk == student.group_id,
            }
        )
    rows.sort(key=lambda row: (not row["main"], row["name"]))
    return rows


def _student_row(student, key=None, attended=None, group=None):
    subjects = _subject_rows(student, key)
    group = group or student.group
    per = group.sessions_per_month if group else 0
    if attended is None:
        attended = services.attended_this_month(student, key, group)
    paid = services.month_paid(student, key, group) if group else services.month_paid(student, key)
    return {
        "id": student.pk,
        "code": student.code,
        "name": student.name,
        "group": group.name if group else "",
        "group_id": group.pk if group else None,
        "stage": group.stage.name if group and group.stage else "",
        "teacher": group.teacher.name if group and group.teacher else "",
        "phone": student.phone,
        "guardian_phone": student.guardian_phone,
        "active": student.active,
        "pay_type": student.pay_type,
        "pay_label": student.get_pay_type_display(),
        "school_stage": student.school_stage,
        "school_stage_label": student.get_school_stage_display() if student.school_stage else "",
        "school_grade": student.school_grade,
        "school_grade_label": student.school_grade_label(),
        "school_label": student.school_label(),
        "monthly_fee": _money(services.fee_for(student, group) if group else student.monthly_due),
        "due_total": _money(sum((Decimal(row["due"]["value"]) for row in subjects), services.ZERO)),
        "subjects": subjects,
        "subject_count": len(subjects),
        "session_price": _money(student.session_price),
        "paid_through": student.paid_through or "",
        "paid_through_label": services.month_label(student.paid_through) if student.paid_through else "",
        "paid": paid,
        "attended": attended,
        "per": per,
        "remaining": max(0, per - attended),
    }


def _group_payload(group, day=None):
    stats = services.group_stats(group, day)
    return {
        "id": group.pk,
        "name": group.name,
        "stage": group.stage.name if group.stage else "",
        "school_stage": group.school_stage,
        "school_stage_label": group.get_school_stage_display() if group.school_stage else "",
        "school_grade": group.school_grade,
        "school_grade_label": group.school_grade_label(),
        "school_label": group.school_label(),
        "teacher": group.teacher.name if group.teacher else "",
        "time": group.time.strftime("%H:%M") if group.time else "",
        "days": "، ".join(group.weekday_labels()),
        "schedule": [
            {"day": row.weekday.key, "day_label": row.weekday.label,
             "time": row.time.strftime("%H:%M") if row.time else ""}
            for row in group.schedule_rows()
        ],
        "sessions_per_month": group.sessions_per_month,
        "session_price": _money(group.session_price),
        "monthly_fee": _money(group.monthly_fee),
        "students": stats["total"],
        "present": stats["present"],
        "absent": stats["absent"],
    }


def _payment_row(payment):
    return {
        "id": payment.pk,
        "date": _date_payload(payment.date),
        "kind": payment.kind,
        "kind_label": payment.get_kind_display(),
        "amount": _money(payment.amount),
        "note": payment.note,
        "student_id": payment.student_id,
        "student": payment.student.name,
        "code": payment.student.code,
    }


def _attendance_row(record):
    return {
        "id": record.pk,
        "date": _date_payload(record.date),
        "group": record.group.name if record.group else "",
        "status": record.status,
        "status_label": record.get_status_display(),
        "time": record.time.strftime("%H:%M") if record.time else "",
        "collected": _money(record.collected),
    }


def _month_payload(key=None):
    key = services.month_key(key)
    return {"key": key, "label": services.month_label(key)}


def _day_payload(day=None):
    """One day's money for the phone, with the day's own date on it."""
    data = services.day_revenue(day)
    return {
        "date": _date_payload(data["date"]),
        "label": data["label"],
        "weekday": data["weekday"],
        "count": data["count"],
        "collected": _money(data["payments_total"]),
        "extra": _money(data["extra_total"]),
        "total": _money(data["total"]),
        "expenses": _money(data["expenses_total"]),
        "net": _money(data["net"]),
        "payments": [_payment_row(payment) for payment in data["payments"][:MAX_LIST]],
    }


def _roster_rows(group, day):
    """The group's active students with their attendance for one day."""
    amap = services.attendance_map(group, day)
    students = list(services.students_in_group(group).prefetch_related("enrollments__group"))
    attended = _attended_counts(students)
    rows = []
    for student in students:
        record = amap.get(student.pk)
        row = _student_row(student, attended=attended.get(student.pk, 0), group=group)
        row.update(
            {
                "status": record.status if record else "",
                "status_label": record.get_status_display() if record else "",
                "record_id": record.pk if record else None,
                "collected": _money(record.collected) if record else _money(services.ZERO),
            }
        )
        rows.append(row)
    return rows


def _unpaid_row(row, key, attended):
    """One unpaid subject: the student, the subject, and what it costs."""
    student = row["student"]
    payload = _student_row(student, key, attended, group=row["group"])
    payload.update(
        {
            "group": row["group"].name,
            "group_id": row["group"].pk,
            "monthly_fee": _money(row["due"]),
            "paid": False,
        }
    )
    return payload


# Imported last: these modules use each other.
from manager.app.base import MAX_LIST
from manager.app.base import MONEY_KEYS
