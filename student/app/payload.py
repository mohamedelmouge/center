from api.tokens import date_payload as _date_payload
from api.tokens import money_payload as _money
from center import services
from attendance.models.attendance import Attendance
from payment.models.payment import Payment

def _student_payload(student):
    group = student.group
    # The number is the identity here: no name is sent to the app at all.
    return {
        "code": student.code,
        "group": group.name if group else "",
        "stage": group.stage.name if group and group.stage else "",
        "teacher": group.teacher.name if group and group.teacher else "",
        "time": group.time.strftime("%H:%M") if group and group.time else "",
        "days": "، ".join(group.weekday_labels()) if group else "",
        "schedule": [
            {"day": row.weekday.key, "day_label": row.weekday.label,
             "time": row.time.strftime("%H:%M") if row.time else ""}
            for row in group.schedule_rows()
        ] if group else [],
        "monthly_fee": _money(student.main_due),
        # every subject he is in: the month is paid per subject, so the app
        # shows each of them on its own instead of one lump sum.
        "subjects": [
            {
                "code": row.group.code,
                "name": row.group.name,
                "due": _money(row.due),
                "main": row.group_id == student.group_id,
            }
            for row in student.enrollments.all()
            if row.active and row.group_id
        ],
    }


def _month_summary(student, key=None):
    key = services.month_key(key)
    first, last = services.month_bounds(key)
    month_total = sum(
        (
            payment.amount or services.ZERO
            for payment in Payment.objects.filter(
                student=student, date__gte=first, date__lte=last
            )
        ),
        services.ZERO,
    )
    subjects = []
    for enrollment in student.enrollments.all():
        if not enrollment.active or not enrollment.group_id:
            continue
        subjects.append(
            {
                "code": enrollment.group.code,
                "name": enrollment.group.name,
                "due": _money(enrollment.due),
                "paid": services.month_paid(student, key, enrollment.group),
                "attended": services.attended_this_month(student, key, enrollment.group),
                "per": enrollment.group.sessions_per_month,
            }
        )
    summary = services.paid_summary(student, key)
    return {
        "key": key,
        "label": services.month_label(key),
        "per_month": services.sessions_per_month(student),
        "attended": services.attended_this_month(student, key, student.group),
        "remaining": services.remaining_sessions(student, key),
        "subjects": subjects,
        "unpaid_count": sum(1 for row in subjects if row["paid"] is False),
        "paid": summary["paid"],
        "paid_subjects": summary["paid_count"],
        "subjects_total": summary["total"],
        "paid_through": student.paid_through or "",
        "paid_through_label": services.month_label(student.paid_through) if student.paid_through else "",
        "month_total": _money(month_total),
        "paid_total": _money(services.student_paid_total(student)),
    }


def _grade_rows(student, limit=None):
    rows = services.student_grade_rows(student)
    if limit:
        rows = rows[:limit]
    return [
        {
            "title": row["exam"].title,
            "group": row["exam"].group.name if row["exam"].group else "",
            "date": _date_payload(row["exam"].date),
            "score": str(row["grade"].score),
            "max": str(row["exam"].max_score),
            "percent": row["percent"],
        }
        for row in rows
    ]


def _attendance_rows(student, limit=None):
    rows = (
        Attendance.objects.filter(student=student)
        .select_related("group")
        .order_by("-date", "-time", "-id")
    )
    if limit:
        rows = rows[:limit]
    return [
        {
            "date": _date_payload(row.date),
            "group": row.group.name if row.group else "",
            "status": row.status_code,
            "status_label": row.get_status_display(),
            "time": row.time.strftime("%H:%M") if row.time else "",
        }
        for row in rows
    ]


def _payment_rows(student, limit=None):
    rows = Payment.objects.filter(student=student).order_by("-date", "-id")
    if limit:
        rows = rows[:limit]
    return [
        {
            "date": _date_payload(row.date),
            "kind": row.kind_code,
            "kind_label": row.get_kind_display(),
            "amount": _money(row.amount),
            "note": row.note,
        }
        for row in rows
    ]


def _video_payload(row):
    """A lesson video for the app: a play link, never the underlying address."""
    when = row["date"].date() if row["date"] else None
    return {
        "id": row["id"],
        "title": row["title"],
        "note": row["note"],
        "group": row.get("group", ""),
        "thumb": row["thumb"],
        "play": row.get("play", ""),
        "date": _date_payload(when),
    }


def _months_with_labels(buckets):
    out = []
    for bucket in buckets:
        item = dict(bucket)
        item["label"] = services.month_label(bucket["key"])
        if "total" in bucket:
            item["total"] = _money(bucket["total"])
        out.append(item)
    return out
