"""JSON API for the student mobile app.

The app is a second client over the same database, not a second data store:
every number it shows is computed by ``center.services`` from rows, and every
query is filtered by the Student row behind the caller's token. No endpoint
takes a student id, a code or a name, so there is no request a student can
craft to read somebody else's records.

Sign-in takes the student's number and their password: the number is matched
against ``Student.code`` in the database, so the account behind it is found by
its row and never by a username the student has to remember. The password is
always required; a number on its own opens nothing.

The student's name is not part of any payload here. The app shows the number,
and the number is what the center uses to identify the student.

Sign-in issues a device token (a row in ``ApiToken``). Management accounts are
refused here: this surface is the student's only.
"""
import json
import logging
from datetime import timedelta
from functools import wraps

from django.contrib.auth import authenticate, get_user_model
from django.core.cache import cache
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_safe

from . import services
from .access import student_profile
from .apibase import (
    FAIL_LIMIT,
    center_payload as _center_payload,
    date_payload as _date_payload,
    error as _error,
    fail_key as _fail_key,
    issue_token,
    json_response as _json,
    money_payload as _money,
    record_failure as _record_failure,
    token_from as _token_from,
)
from .qr import qr_svg
from .models import ApiToken, Attendance, Center, Payment, Student

logger = logging.getLogger(__name__)

# The envelope, the token header and the sign-in brake are shared with the
# management API; see center/apibase.py.
# ---------------------------------------------------------------------------
# guard
# ---------------------------------------------------------------------------
def api_student(view):
    """Every API page: a live token, an active account, and a Student row."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        key = _token_from(request)
        if not key:
            return _error("سجّل الدخول الأول.", 401, "no_token")
        row = ApiToken.objects.select_related("user").filter(key=key).first()
        if row is None:
            return _error("الجلسة انتهت. سجّل الدخول تاني.", 401, "bad_token")
        if not row.user.is_active:
            return _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        student = student_profile(row.user)
        if row.user.is_staff or student is None:
            return _error("الحساب ده مش حساب طالب.", 403, "not_student")
        ApiToken.objects.filter(pk=row.pk).update(last_used_at=timezone.now())
        request.api_token = row
        request.api_student = student
        return view(request, *args, **kwargs)

    return wrapper


# ---------------------------------------------------------------------------
# payloads (all labels resolved from the database through center.services)
# ---------------------------------------------------------------------------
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
        "pay_type": student.pay_type,
        "session_price": _money(student.session_price),
        "monthly_fee": _money(student.monthly_fee),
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
    return {
        "key": key,
        "label": services.month_label(key),
        "per_month": services.sessions_per_month(student),
        "attended": services.attended_this_month(student, key),
        "remaining": services.remaining_sessions(student, key),
        "subjects": subjects,
        "unpaid_count": sum(1 for row in subjects if row["paid"] is False),
        "paid": services.month_paid(student, key),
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
            "status": row.status,
            "status_label": row.get_status_display(),
            "time": row.time.strftime("%H:%M") if row.time else "",
            "collected": _money(row.collected),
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
            "kind": row.kind,
            "kind_label": row.get_kind_display(),
            "amount": _money(row.amount),
            "note": row.note,
        }
        for row in rows
    ]


def _video_payload(row):
    when = row["date"].date() if row["date"] else None
    return {
        "id": row["id"],
        "title": row["title"],
        "url": row["url"],
        "note": row["note"],
        "thumb": row["thumb"],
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


# ---------------------------------------------------------------------------
# public
# ---------------------------------------------------------------------------
@require_safe
def ping(request):
    """Lets the app check it reached the right server before signing in."""
    center = Center.get()
    return _json(
        {
            "app": "student",
            "ok": True,
            "center": {"name": center.name, "currency": center.currency},
            "api": 1,
        }
    )


def _account_for_number(request, number, password):
    """The account behind a typed student number.

    Returns ``(user, student, error)``. The number is looked up in the database
    as ``Student.code``, so an account whose username is something else still
    signs in with its number. Only if no student carries that number do we try
    it as a username, which keeps an account made before the number-only
    sign-in working.
    """
    student = Student.objects.select_related("user").filter(code__iexact=number).first()
    if student is not None:
        user = student.user
        if user is None:
            return None, None, _error("مفيش حساب دخول للطالب ده. كلّم إدارة السنتر.", 403, "no_account")
        if not user.is_active:
            return None, None, _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        if not user.check_password(password):
            return None, None, _error("رقم الطالب أو كلمة السر غلط.", 401, "bad_credentials")
        if user.is_staff:
            return None, None, _error("الحساب ده حساب إدارة. التطبيق ده لنسخة الطالب.", 403, "manager_account")
        return user, student, None

    user = authenticate(request, username=number, password=password)
    if user is None:
        # A suspended account fails authentication too; say so plainly instead
        # of sending the student after a password they typed correctly.
        if get_user_model().objects.filter(username=number, is_active=False).exists():
            return None, None, _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
        return None, None, _error("رقم الطالب أو كلمة السر غلط.", 401, "bad_credentials")
    if not user.is_active:
        return None, None, _error("الحساب موقوف. كلّم إدارة السنتر.", 403, "suspended")
    if user.is_staff:
        return None, None, _error("الحساب ده حساب إدارة. التطبيق ده لنسخة الطالب.", 403, "manager_account")
    profile = student_profile(user)
    if profile is None:
        return None, None, _error("الحساب ده مش مربوط بطالب. كلّم إدارة السنتر.", 403, "no_student")
    return user, profile, None


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _error("طلب غير صالح.", 400, "bad_json")
    if not isinstance(body, dict):
        return _error("طلب غير صالح.", 400, "bad_json")

    # "code" is what the app sends; "username" is accepted from an app version
    # installed before the number-only sign-in, and carries the same number.
    number = str(body.get("code") or body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not number or not password:
        return _error("اكتب رقم الطالب وكلمة السر.", 400, "missing")

    key = _fail_key(request, number)
    if cache.get(key, 0) >= FAIL_LIMIT:
        return _error("محاولات دخول كتير. استنى ربع ساعة وجرب تاني.", 429, "too_many")

    user, student, error = _account_for_number(request, number, password)
    if error is not None:
        if error.status_code == 401:
            _record_failure(key)
        return error

    cache.delete(key)
    token = issue_token(user)

    return _json(
        {
            "token": token,
            "student": _student_payload(student),
            "center": _center_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def logout(request):
    ApiToken.objects.filter(pk=request.api_token.pk).delete()
    return _json({"ok": True})


# ---------------------------------------------------------------------------
# the student's own rows
# ---------------------------------------------------------------------------
@require_safe
@api_student
def home(request):
    student = request.api_student
    group = student.group
    next_session = None
    if group is not None:
        start = services.today()
        if Attendance.objects.filter(student=student, group=group, date=start).exists():
            start = start + timedelta(days=1)
        next_session = services.next_session_date(group, start)
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "next_session": _date_payload(next_session),
            "average": services.student_average(student),
            "grades": _grade_rows(student, 4),
            "attendance": _attendance_rows(student, 5),
            "payments": _payment_rows(student, 5),
            # the newest videos, so a new one is the first thing he sees
            "videos": [
                _video_payload(services.video_row(video)) for video in services.student_videos(3)
            ],
            "videos_count": len(services.student_videos()),
        }
    )


@require_safe
@api_student
def sync_snapshot(request):
    """What the student app keeps on the phone: his own record, nothing else.

    There is no student id in the URL and no way to ask for another student: every
    row here is filtered by the Student behind the caller's token.
    """
    student = request.api_student
    return _json(
        {
            "server_time": timezone.now().isoformat(),
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "groups": [
                {"code": row.group.code, "name": row.group.name}
                for row in student.enrollments.filter(active=True).select_related("group")
            ],
            "attendance": _attendance_rows(student, 120),
            "grades": _grade_rows(student, 60),
            "payments": _payment_rows(student, 60),
        }
    )


@require_safe
@api_student
def attendance(request):
    student = request.api_student
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "months": _months_with_labels(services.student_attendance_by_month(student)),
            "records": _attendance_rows(student, 200),
        }
    )


@require_safe
@api_student
def grades(request):
    student = request.api_student
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "average": services.student_average(student),
            "rows": _grade_rows(student),
        }
    )


@require_safe
@api_student
def payments(request):
    student = request.api_student
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "months": _months_with_labels(services.student_payments_by_month(student)),
            "rows": _payment_rows(student, 200),
        }
    )


@require_safe
@api_student
def videos(request):
    """The videos the center shares, newest first. Read-only for the student."""
    rows = [services.video_row(video) for video in services.student_videos()]
    return _json(
        {
            "center": _center_payload(),
            "count": len(rows),
            "videos": [_video_payload(row) for row in rows],
        }
    )


@require_safe
@api_student
def card(request):
    student = request.api_student
    rows = [
        row
        for row in student.enrollments.all()
        if row.active and row.group_id
    ]
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "svg": qr_svg(student.code),
            # the same card, one barcode per subject: the scanner marks the
            # subject the barcode names instead of guessing from the student.
            "barcodes": [
                {
                    "label": row.group.name,
                    "code": f"{student.code}#{row.group.code}",
                    "svg": qr_svg(f"{student.code}#{row.group.code}"),
                }
                for row in rows
            ],
        }
    )
