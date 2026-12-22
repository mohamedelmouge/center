"""JSON API for the center-management mobile app.

A third client over the same database: the phone reads and writes the rows the
browser portal uses, and every number it shows is computed by
``center.services``, so a figure on the phone is the same figure on the web
page. Nothing is copied into the app.

Who may call it is decided from the database on every request: the token
belongs to a Django account, and that account must be an active **staff**
account — the same ``is_staff`` rule ``center.access.management_required``
applies to ``/manage/``. A student's token is refused here, and a manager's
token is refused by the student API.

Writes cover the counter work a manager does away from the desk: adding and
editing a student, marking attendance (by roster or by card), and recording a
payment. Settings, account management, deleting students, exams and the
demo/backup tools stay on the web portal.
"""
import json
import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib.auth import authenticate, get_user_model
from django.http import JsonResponse
from django.core.cache import cache
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_safe

from . import access, services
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
from .models import (
    ApiToken,
    Assistant,
    AssistantShift,
    Attendance,
    Center,
    Device,
    Group,
    Notice,
    NoticeRead,
    Payment,
    Student,
    Teacher,
)

logger = logging.getLogger(__name__)

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
MAX_LIST = 300

# What a counter assistant may reach in the phone app. Everything else answers
# 403 with "assistant_forbidden", so a screen he should not see fails loudly
# instead of quietly returning numbers.
ASSISTANT_VIEWS = {
    "ping",
    "login",
    "logout",
    "me",
    "home",
    "groups",
    "group_detail",
    "group_mark",
    "attendance_scan",
    "attendance_scan_bulk",
    "attendance_makeup",
    "students",
    "student_detail",
    "payment_scan",
    "payment_collect",
    "notices",
    "notices_read",
    "sync_snapshot",
    "sync_marks",
    # his own attendance: the two buttons on his home screen
    "assistant_me",
    "assistant_checkin",
    "assistant_checkout",
}

# Figures an assistant must never receive. "fee" is deliberately absent: the
# amount on the card he just scanned is the money he is collecting, not a total.
MONEY_KEYS = {
    "monthly_fee",
    "due_total",
    "session_price",
    "due",
    "collected",
    "amount",
    "revenue",
    "expenses",
    "net",
    "paid_total",
    "unpaid",
    "total_money",
}


def _strip_money(payload):
    """Drop every money figure from a payload, at any depth."""
    if isinstance(payload, dict):
        return {key: _strip_money(value) for key, value in payload.items() if key not in MONEY_KEYS}
    if isinstance(payload, list):
        return [_strip_money(item) for item in payload]
    return payload


def _assistant(request):
    return getattr(request, "api_assistant", None)


def _group_in_scope(request, group):
    """True when this account may work on that class (no assistant = all)."""
    assistant = _assistant(request)
    if assistant is None:
        return True
    return assistant.sees_group(group)


def _student_in_scope(request, student):
    assistant = _assistant(request)
    if assistant is None:
        return True
    ids = assistant.group_ids()
    if not ids:
        return True
    if student.group_id in ids:
        return True
    return student.enrollments.filter(group_id__in=ids).exists()


def _scoped_group_ids(request):
    assistant = _assistant(request)
    if assistant is None:
        return None
    return assistant.group_ids()


def _manager_only(request):
    """A response when an assistant's account asks for the manager's own pages."""
    if _assistant(request) is not None:
        return _error(
            "الحساب ده حساب مساعد: حضورك وانتصرافك والتحصيل بس.",
            403,
            "assistant_forbidden",
        )
    return None


def _assistant_public(assistant):
    name = (assistant.user.get_full_name() or "").strip() or assistant.user.username
    return {
        "id": assistant.pk,
        "name": name,
        "username": assistant.user.username,
        "active": assistant.user.is_active,
        "shift_start": assistant.shift_start.strftime("%H:%M") if assistant.shift_start else "",
        "groups": [group.name for group in assistant.groups.all()],
    }


# ---------------------------------------------------------------------------
# guard
# ---------------------------------------------------------------------------
def api_manager(view):
    """Every management API page: a live token whose account is an active manager."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        key = _token_from(request)
        if not key:
            return _error("سجّل الدخول الأول.", 401, "no_token")
        row = ApiToken.objects.select_related("user").filter(key=key).first()
        if row is None:
            return _error("الجلسة انتهت. سجّل الدخول تاني.", 401, "bad_token")
        user = row.user
        if not user.is_active:
            return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
        role = access.role_of(user)
        if role not in (access.ROLE_MANAGER, access.ROLE_ASSISTANT):
            return _error("الحساب ده مش حساب إدارة. التطبيق ده لإدارة السنتر.", 403, "not_manager")
        if role == access.ROLE_ASSISTANT and view.__name__ not in ASSISTANT_VIEWS:
            return _error(
                "الحساب ده حساب مساعد: حضور وتحصيل بكارت الطالب بس.",
                403,
                "assistant_forbidden",
            )
        ApiToken.objects.filter(pk=row.pk).update(last_used_at=timezone.now())
        request.api_token = row
        request.api_user = user
        request.api_role = role
        request.api_assistant = access.assistant_profile(user) if role == access.ROLE_ASSISTANT else None
        response = view(request, *args, **kwargs)
        if role == access.ROLE_ASSISTANT and isinstance(response, JsonResponse):
            # The assistant never sees a money figure, whatever a view built.
            try:
                payload = json.loads(response.content.decode("utf-8"))
            except Exception:
                return response
            return _json(_strip_money(payload), status=response.status_code)
        return response

    return wrapper


# ---------------------------------------------------------------------------
# request body helpers
# ---------------------------------------------------------------------------
def _body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _invalid(message):
    return _error(message, 400, "invalid")


def _parse_money(body, field, label, default=None):
    raw = body.get(field, None)
    if raw is None or raw == "":
        return services.ZERO if default is None else default
    try:
        amount = Decimal(str(raw).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{label} لازم يكون رقم")
    if amount < 0:
        raise ValueError(f"{label} مينفعش يكون أقل من صفر")
    if amount > Decimal("9999999"):
        raise ValueError(f"{label} كبير أوي")
    return amount.quantize(Decimal("0.01"))


def _parse_date(body, field, label, default=None):
    raw = str(body.get(field) or "").strip()
    if not raw:
        return default or services.today()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise ValueError(f"{label} غير صحيح (المطلوب YYYY-MM-DD)")


def _student_from_body(body, instance=None):
    """Validate the fields the app may set on a Student. Raises ValueError(message)."""
    name = str(body.get("name") or "").strip()
    if not name:
        raise ValueError("اكتب اسم الطالب")
    if len(name) > 120:
        raise ValueError("الاسم أطول من 120 حرف")

    code = str(body.get("code") or "").strip()
    if not code:
        code = instance.code if instance is not None else services.next_student_code()
    if len(code) > 30:
        raise ValueError("الكود أطول من 30 حرف")
    clash = Student.objects.filter(code=code)
    if instance is not None:
        clash = clash.exclude(pk=instance.pk)
    other = clash.first()
    if other is not None:
        raise ValueError(f"الكود مستخدم بالفعل للطالب {other.name}")

    group = None
    raw_group = body.get("group_id", None)
    if raw_group not in (None, "", 0, "0"):
        try:
            group_pk = int(raw_group)
        except (TypeError, ValueError):
            raise ValueError("المجموعة غير صحيحة")
        group = Group.objects.filter(pk=group_pk).first()
        if group is None:
            raise ValueError("المجموعة مش موجودة")

    group_ids = None
    if "group_ids" in body and isinstance(body.get("group_ids"), list):
        group_ids = []
        for raw in body.get("group_ids"):
            try:
                group_ids.append(int(raw))
            except (TypeError, ValueError):
                raise ValueError("المواد غير صحيحة")
        found = set(Group.objects.filter(pk__in=group_ids).values_list("pk", flat=True))
        missing = [pk for pk in group_ids if pk not in found]
        if missing:
            raise ValueError("في مادة مش موجودة")

    pay_type = str(body.get("pay_type") or (instance.pay_type if instance else Student.PAY_MONTH)).strip()
    if pay_type not in dict(Student.PAY_CHOICES):
        raise ValueError("نوع الدفع غير صحيح")

    paid_through = str(
        body.get("paid_through", instance.paid_through if instance else "") or ""
    ).strip()
    if paid_through and not MONTH_RE.match(paid_through):
        raise ValueError("الشهر المدفوع لازم يكون بالشكل 2026-12")

    data = {
        "name": name,
        "code": code,
        "group": group,
        "phone": str(body.get("phone", instance.phone if instance else "") or "").strip()[:30],
        "guardian_phone": str(
            body.get("guardian_phone", instance.guardian_phone if instance else "") or ""
        ).strip()[:30],
        "pay_type": pay_type,
        "session_price": _parse_money(
            body, "session_price", "قيمة الحصة", instance.session_price if instance else services.ZERO
        ),
        "monthly_fee": _parse_money(
            body, "monthly_fee", "اشتراك الشهر", instance.monthly_fee if instance else services.ZERO
        ),
        "paid_through": paid_through,
        "active": bool(body.get("active", instance.active if instance else True)),
    }
    if group_ids is not None:
        data["group_ids"] = group_ids
    return data


def _apply_subjects(student, group_ids):
    """Write the subjects the app sent as this student's enrollments."""
    groups = list(Group.objects.filter(pk__in=group_ids))
    services.sync_enrollments(student, groups, main=student.group)


# ---------------------------------------------------------------------------
# payloads
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# public
# ---------------------------------------------------------------------------
@require_safe
def ping(request):
    """Lets the app check it reached the right server before signing in."""
    center = Center.get()
    return _json(
        {
            "app": "manager",
            "ok": True,
            "center": {"name": center.name, "currency": center.currency},
            "api": 1,
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")

    username = str(body.get("username") or "").strip()
    password = str(body.get("password") or "")
    if not username or not password:
        return _error("اكتب اسم المستخدم وكلمة السر.", 400, "missing")

    key = _fail_key(request, username)
    if cache.get(key, 0) >= FAIL_LIMIT:
        return _error("محاولات دخول كتير. استنى ربع ساعة وجرب تاني.", 429, "too_many")

    user = authenticate(request, username=username, password=password)
    if user is None:
        if get_user_model().objects.filter(username=username, is_active=False).exists():
            return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
        _record_failure(key)
        return _error("اسم المستخدم أو كلمة السر غلط.", 401, "bad_credentials")
    if not user.is_active:
        return _error("الحساب موقوف. كلّم مدير السنتر.", 403, "suspended")
    if access.role_of(user) not in (access.ROLE_MANAGER, access.ROLE_ASSISTANT):
        # Right password, wrong app: this is the student's account.
        return _error("الحساب ده حساب طالب. التطبيق ده لإدارة السنتر.", 403, "not_manager")

    cache.delete(key)
    return _json(
        {
            "token": issue_token(user),
            "manager": _manager_payload(user),
            "center": _center_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def logout(request):
    request.api_token.delete()
    return _json({"ok": True})


@require_safe
@api_manager
def me(request):
    return _json(
        {
            "manager": _manager_payload(request.api_user),
            "center": _center_payload(),
            "counts": services.counts(),
            # The choices the forms offer come from the model, so the app never
            # keeps its own copy of a label the database owns.
            "options": {
                "pay_types": [
                    {"value": value, "label": label} for value, label in Student.PAY_CHOICES
                ],
                "payment_kinds": [
                    {"value": value, "label": label} for value, label in Payment.KIND_CHOICES
                ],
            },
        }
    )


# ---------------------------------------------------------------------------
# dashboard
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# groups and attendance
# ---------------------------------------------------------------------------
@require_safe
@api_manager
def groups(request):
    day = services.today()
    scoped = _scoped_group_ids(request)
    queryset = Group.objects.select_related("teacher", "stage").order_by("name")
    if scoped is not None:
        queryset = queryset.filter(pk__in=scoped)
    rows = [_group_payload(group, day) for group in queryset]
    return _json({"today": _date_payload(day), "month": _month_payload(), "groups": rows})


def _day_from_request(request):
    raw = str(request.GET.get("date") or "").strip()
    if not raw:
        return services.today()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return services.today()


@require_safe
@api_manager
def group_detail(request, pk):
    group = Group.objects.select_related("teacher", "stage").filter(pk=pk).first()
    if group is None:
        return _error("المجموعة مش موجودة.", 404, "not_found")
    if not _group_in_scope(request, group):
        return _error("الحساب ده مش على الفصل ده.", 403, "assistant_scope")
    day = _day_from_request(request)
    return _json(
        {
            "center": _center_payload(),
            "group": _group_payload(group, day),
            "date": _date_payload(day),
            "today_iso": services.today().isoformat(),
            "month": _month_payload(),
            "stats": services.group_stats(group, day),
            "rows": _roster_rows(group, day),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def group_mark(request, pk):
    group = Group.objects.filter(pk=pk).first()
    if group is None:
        return _error("المجموعة مش موجودة.", 404, "not_found")
    if not _group_in_scope(request, group):
        return _error("الحساب ده مش على الفصل ده.", 403, "assistant_scope")
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")

    student = Student.objects.select_related("group").filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "student_not_found")
    if student.group_id != group.pk:
        return _error("الطالب مش في المجموعة دي.", 400, "not_in_group")

    status = str(body.get("status") or Attendance.STATUS_PRESENT).strip()
    if status == Attendance.STATUS_MAKEUP:
        record, created = services.mark_makeup(student, group)
    elif status == Attendance.STATUS_PRESENT:
        record, created = services.mark_present(student, group)
    else:
        return _invalid("حالة الحضور غير صحيحة")

    return _json(
        {
            "ok": True,
            "created": created,
            "record": {
                "id": record.pk,
                "status": record.status,
                "status_label": record.get_status_display(),
                "collected": _money(record.collected),
            },
            "stats": services.group_stats(group),
            "row": next(
                (row for row in _roster_rows(group, services.today()) if row["id"] == student.pk), None
            ),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_scan_bulk(request):
    """Record several scanned cards in one request.

    The phone sends the queue of codes it collected; each is answered the same
    way a single scan is, and the whole list comes back so the screen can show
    exactly what happened to every card.
    """
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    codes = body.get("codes")
    if not isinstance(codes, list) or not codes:
        return _error("ابعت قائمة أكواد.", 400, "empty")
    answer = services.scan_many([str(code) for code in codes])
    rows = [
        {
            "code": row["code"],
            "status": row["status"],
            "label": row.get("label", ""),
            "student": row.get("student", ""),
            "student_code": row.get("student_code", ""),
            "group": row.get("group", ""),
            "collected": _money(row.get("collected") or services.ZERO),
        }
        for row in answer["results"]
    ]
    return _json({"count": answer["count"], "ok": answer["ok"], "skipped": answer["skipped"], "results": rows})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_scan(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    code = str(body.get("code") or "")
    if _assistant(request) is not None:
        peek = services.card_lookup(code)
        if peek.get("group") is not None and not _group_in_scope(request, peek["group"]):
            return _error("الكارت ده على فصل مش من فصول الحساب ده.", 403, "assistant_scope")
    result = services.scan_student(code)
    status = result["status"]

    if status in ("ok", "already"):
        student = result["student"]
        group = result["group"]
        return _json(
            {
                "status": status,
                "message": (
                    f"تم تسجيل حضور {student.name}"
                    if status == "ok"
                    else f"{student.name} مسجل حضور بالفعل النهاردة"
                ),
                "student": _student_row(student),
                "group": _group_payload(group),
                "collected": _money(result.get("collected") or services.ZERO),
                "record_id": result["record"].pk,
            }
        )
    if status == "unknown":
        return _json(
            {"status": status, "message": f"كود غير موجود: {result['code']}"}, status=404
        )
    if status == "no_group":
        return _json(
            {
                "status": status,
                "message": f"{result['student'].name} مش متسجل في مجموعة. عدّل بياناته من شاشة الطلاب الأول.",
            },
            status=400,
        )
    if status == "empty":
        return _json({"status": status, "message": "اكتب كود الطالب أو امسح الكارت"}, status=400)
    if status == "not_enrolled":
        return _json(
            {
                "status": status,
                "message": f"{result['student'].name} مش مسجل في {result['group'].name}.",
                "student": _student_row(result["student"]),
                "group": _group_payload(result["group"]),
                "enrolled": [group.name for group in result.get("enrolled") or []],
            },
            status=409,
        )
    if status == "unknown_group":
        return _json(
            {"status": status, "message": f"كود المجموعة غير موجود: {result['code']}"}, status=404
        )
    return _json({"status": "error", "message": "تعذّر تسجيل الحضور. حاول تاني."}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_makeup(request):
    """A student sitting in a lesson he is not enrolled in, recorded as a makeup."""
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    code = str(body.get("code") or "")
    if _assistant(request) is not None:
        peek = services.card_lookup(code)
        if peek.get("group") is not None and not _group_in_scope(request, peek["group"]):
            return _error("الكارت ده على فصل مش من فصول الحساب ده.", 403, "assistant_scope")
    result = services.record_makeup(code)
    status = result["status"]
    if status in ("ok", "already"):
        student = result["student"]
        return _json(
            {
                "status": status,
                "message": (
                    f"تم تسجيل {student.name} تعويض في {result['group'].name}"
                    if status == "ok"
                    else f"{student.name} مسجل بالفعل في الحصة دي"
                ),
                "student": _student_row(student),
                "group": _group_payload(result["group"]),
                "record_id": result["record"].pk,
            }
        )
    if status == "unknown":
        return _json({"status": status, "message": f"كود غير موجود: {result['code']}"}, status=404)
    if status == "unknown_group":
        return _json(
            {"status": status, "message": "الكارت لازم يكون فيه كود المجموعة عشان التعويض."},
            status=400,
        )
    return _json({"status": "empty", "message": "امسح الكارت الأول"}, status=400)


# ---------------------------------------------------------------------------
# offline phones
# ---------------------------------------------------------------------------
@require_safe
@api_manager
def sync_snapshot(request):
    """The roster and this month's attendance, for a phone that then works offline."""
    device = _touch_device(request)
    payload = services.manager_snapshot()
    scoped = _scoped_group_ids(request)
    if scoped is not None:
        allowed = set(Group.objects.filter(pk__in=scoped).values_list("code", flat=True))
        payload["groups"] = [row for row in payload.get("groups", []) if row.get("code") in allowed]
        payload["students"] = [
            row
            for row in payload.get("students", [])
            if allowed & set(row.get("groups") or [])
        ]
    if device:
        payload["update_asked"] = bool(device.update_asked_at)
    return _json(payload)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def sync_marks(request):
    """Attendance a phone recorded with no server, one outcome per item."""
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    marks = body.get("marks")
    if not isinstance(marks, list):
        return _invalid("لازم تبعت قايمة تسجيلات.")
    if len(marks) > 500:
        return _invalid("عدد التسجيلات كبير. ابعتهم على دفعات.")
    results = services.sync_marks(marks, device=str(body.get("device") or ""))
    synced = sum(1 for row in results if row["outcome"] == "synced")
    duplicated = sum(1 for row in results if row["outcome"] == "duplicate")
    rejected = [row for row in results if row["outcome"] == "rejected"]
    if results:
        Notice.objects.create(
            kind=Notice.KIND_SYNC,
            title="مزامنة من الموبايل: %d حضور" % synced,
            body=(
                "%d تسجيل جديد، %d كان مسجل قبل كده، %d اترفض."
                % (synced, duplicated, len(rejected))
            ),
        )
    for row in rejected:
        Notice.objects.create(
            kind=Notice.KIND_REJECTED,
            title="تسجيل محتاج مراجعة: %s" % row.get("reason", "مرفوض"),
            body="كارت: %s — التاريخ: %s" % (row.get("client_id", ""), row.get("date", "")),
        )
    return _json(
        {
            "results": results,
            "server_time": timezone.now().isoformat(),
            "counts": {
                outcome: sum(1 for row in results if row["outcome"] == outcome)
                for outcome in ("synced", "duplicate", "rejected")
            },
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_delete(request, pk):
    record = Attendance.objects.select_related("student").filter(pk=pk).first()
    if record is None:
        return _error("سجل الحضور مش موجود.", 404, "not_found")
    name = record.student.name
    record.delete()
    return _json({"ok": True, "message": f"تم حذف تسجيل حضور {name}"})


# ---------------------------------------------------------------------------
# students
# ---------------------------------------------------------------------------
@require_http_methods(["GET", "POST"])
@csrf_exempt
@api_manager
def students(request):
    if request.method == "POST":
        if _assistant(request) is not None:
            return _error("حساب المساعد مش بيضيف أو يعدّل طلاب.", 403, "assistant_forbidden")
        body = _body(request)
        if body is None:
            return _error("طلب غير صالح.", 400, "bad_json")
        try:
            data = _student_from_body(body)
        except ValueError as exc:
            return _invalid(str(exc))
        subjects = data.pop("group_ids", None)
        student = Student.objects.create(**data)
        if subjects is not None:
            _apply_subjects(student, subjects)
        return _json(
            {
                "ok": True,
                "message": f"تم إضافة الطالب {student.name} — الكود {student.code}",
                "student": _student_row(student),
            },
            status=201,
        )

    key = services.month_key()
    query = str(request.GET.get("q") or "").strip()
    rows = (
        Student.objects.select_related("group", "group__stage", "group__teacher")
        .prefetch_related("enrollments__group")
        .order_by("name")
    )
    scoped = _scoped_group_ids(request)
    if scoped is not None:
        rows = rows.filter(
            Q(group_id__in=scoped) | Q(enrollments__group_id__in=scoped)
        ).distinct()
    if query:
        rows = rows.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(phone__icontains=query)
            | Q(guardian_phone__icontains=query)
        )
    group_id = str(request.GET.get("group") or "").strip()
    if group_id.isdigit():
        rows = rows.filter(enrollments__group_id=int(group_id), enrollments__active=True).distinct()
    students_list = list(rows[:MAX_LIST])
    attended = _attended_counts(students_list, key)
    return _json(
        {
            "month": _month_payload(key),
            "query": query,
            "total": Student.objects.count(),
            "shown": len(students_list),
            "rows": [_student_row(s, key, attended.get(s.pk, 0)) for s in students_list],
        }
    )


@require_http_methods(["GET", "POST"])
@csrf_exempt
@api_manager
def student_detail(request, pk):
    student = (
        Student.objects.select_related("group", "group__stage", "group__teacher")
        .prefetch_related("enrollments__group")
        .filter(pk=pk)
        .first()
    )
    if student is None:
        return _error("الطالب مش موجود.", 404, "not_found")
    if not _student_in_scope(request, student):
        return _error("الطالب ده مش على فصول الحساب ده.", 403, "assistant_scope")

    if request.method == "POST":
        if _assistant(request) is not None:
            return _error("حساب المساعد مش بيعدّل بيانات الطلاب.", 403, "assistant_forbidden")
        body = _body(request)
        if body is None:
            return _error("طلب غير صالح.", 400, "bad_json")
        try:
            data = _student_from_body(body, instance=student)
        except ValueError as exc:
            return _invalid(str(exc))
        subjects = data.pop("group_ids", None)
        for field, value in data.items():
            setattr(student, field, value)
        student.save()
        if subjects is not None:
            _apply_subjects(student, subjects)
        return _json(
            {
                "ok": True,
                "message": f"تم تعديل بيانات {student.name}",
                "student": _student_row(student),
            }
        )

    key = services.month_key()
    payments = Payment.objects.filter(student=student).order_by("-date", "-id")[:20]
    records = (
        Attendance.objects.filter(student=student)
        .select_related("group")
        .order_by("-date", "-time", "-id")[:20]
    )
    return _json(
        {
            "center": _center_payload(),
            "month": _month_payload(key),
            "student": _student_row(student, key),
            "payments": [_payment_row(payment) for payment in payments],
            "attendance": [_attendance_row(record) for record in records],
            "paid_total": _money(services.student_paid_total(student)),
        }
    )


# ---------------------------------------------------------------------------
# payments
# ---------------------------------------------------------------------------
@require_safe
@api_manager
def payments(request):
    key = services.month_key(request.GET.get("month") or None)
    first, last = services.month_bounds(key)
    month_rows = (
        Payment.objects.select_related("student")
        .filter(date__gte=first, date__lte=last)
        .order_by("-date", "-id")[:MAX_LIST]
    )
    unpaid_rows = services.unpaid_rows(key)
    unpaid_students = [row["student"] for row in unpaid_rows]
    attended = _attended_counts(unpaid_students, key)
    collected = (
        Payment.objects.filter(date__gte=first, date__lte=last).aggregate(s=Sum("amount"))["s"]
        or services.ZERO
    )
    expenses = services.expenses_of(key)["total"]
    return _json(
        {
            "center": _center_payload(),
            "month": _month_payload(key),
            "today": _day_payload(),
            "collected": _money(collected),
            "expenses": _money(expenses),
            "net": _money(collected - expenses),
            "unpaid_count": len(unpaid_rows),
            "unpaid": [
                _unpaid_row(row, key, attended.get(row["student"].pk, 0))
                for row in unpaid_rows[:MAX_LIST]
            ],
            "rows": [_payment_row(payment) for payment in month_rows],
        }
    )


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


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def payment_collect(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    student = Student.objects.filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "not_found")
    if not _student_in_scope(request, student):
        return _error("الطالب ده مش على فصول الحساب ده.", 403, "assistant_scope")

    key = str(body.get("month") or "").strip() or services.month_key()
    if not MONTH_RE.match(key):
        return _invalid("الشهر لازم يكون بالشكل 2026-12")

    group = student.group
    raw_group = body.get("group_id", None)
    if raw_group not in (None, "", 0, "0"):
        group = Group.objects.filter(pk=raw_group).first()
        if group is None:
            return _invalid("المادة مش موجودة")

    try:
        amount = _parse_money(body, "amount", "المبلغ", services.fee_for(student, group))
    except ValueError as exc:
        return _invalid(str(exc))

    _subscription, payment = services.collect_month(student, key=key, amount=amount, group=group)
    return _json(
        {
            "ok": True,
            "message": (
                f"تم تحصيل اشتراك {services.month_label(key)}"
                + (f" — {group.name}" if group is not None else "")
                + f" من {student.name}: {services.format_money(payment.amount)}"
            ),
            "payment": _payment_row(payment),
            "student": _student_row(student),
            "today": _day_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def payment_add(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    student = Student.objects.filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "not_found")

    kind = str(body.get("kind") or Payment.KIND_OTHER).strip()
    if kind not in dict(Payment.KIND_CHOICES):
        return _invalid("نوع الدفعة غير صحيح")
    try:
        amount = _parse_money(body, "amount", "المبلغ")
        when = _parse_date(body, "date", "التاريخ")
    except ValueError as exc:
        return _invalid(str(exc))
    if amount <= 0:
        return _invalid("اكتب مبلغ أكبر من صفر")

    payment = Payment.objects.create(
        student=student,
        date=when,
        amount=amount,
        kind=kind,
        note=str(body.get("note") or "").strip()[:200],
    )
    return _json(
        {
            "ok": True,
            "message": (
                f"تم تسجيل دفعة {services.format_money(payment.amount)} للطالب {student.name}"
            ),
            "payment": _payment_row(payment),
            "student": _student_row(student),
            "today": _day_payload(),
        },
        status=201,
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def payment_scan(request):
    """A card scanned to collect a subscription: who it is and what he owes.

    Nothing is written here; the payment itself goes through the same collect
    call the rest of the app uses, so the row, the subscription and today's
    revenue are the same as a payment recorded by hand.
    """
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    result = services.card_lookup(str(body.get("code") or ""))
    status = result["status"]
    if status == "empty":
        return _json({"status": status, "message": "امسح كارت الطالب الأول"}, status=400)
    if status == "unknown":
        return _json({"status": status, "message": f"كود غير موجود: {result['code']}"}, status=404)
    if status == "unknown_group":
        return _json(
            {"status": status, "message": f"كود المجموعة غير موجود: {result['code']}"}, status=404
        )
    if status == "no_group":
        return _json(
            {"status": status, "message": f"{result['student'].name} مش متسجل في مجموعة."},
            status=400,
        )
    if status == "not_enrolled":
        return _json(
            {
                "status": status,
                "message": f"{result['student'].name} مش مسجل في {result['group'].name}.",
                "student": _student_row(result["student"]),
                "group": _group_payload(result["group"]),
                "enrolled": [group.name for group in result.get("enrolled") or []],
            },
            status=409,
        )

    student = result["student"]
    group = result["group"]
    if not _group_in_scope(request, group):
        return _error("الكارت ده على فصل مش من فصول الحساب ده.", 403, "assistant_scope")
    return _json(
        {
            "status": "ok",
            "student": _student_row(student),
            "group": _group_payload(group),
            "group_id": group.pk if group else None,
            "month": _month_payload(result["month"]),
            "months": result["months"],
            "fee": _money(result["fee"]),
            "paid": result["paid"],
            "pay_type": result["pay_type"],
            "today": _day_payload(),
        }
    )


# ---------------------------------------------------------------------------
# reports
# ---------------------------------------------------------------------------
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
                "subject": teacher.subject,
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
                        "category": row.category,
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

# ---------------------------------------------------------------------------
# notices: numbered, and only what the phone has not seen
# ---------------------------------------------------------------------------
def _touch_device(request):
    """Remember this phone on every call, so the settings page can list it."""
    key = str(request.GET.get("device") or request.headers.get("X-Device") or "").strip()[:80]
    if not key:
        return None
    row, _created = Device.objects.get_or_create(key=key)
    row.name = str(request.GET.get("device_name") or row.name or "")[:120]
    try:
        row.version_code = int(request.GET.get("version_code") or row.version_code or 0)
    except (TypeError, ValueError):
        pass
    row.version_name = str(request.GET.get("version_name") or row.version_name or "")[:40]
    try:
        row.pending = int(request.GET.get("pending") or 0)
    except (TypeError, ValueError):
        row.pending = 0
    row.address = (request.META.get("REMOTE_ADDR") or "")[:60]
    row.save()
    return row


# ---------------------------------------------------------------------------
# the assistant's own attendance
# ---------------------------------------------------------------------------
def _shift_message(status, shift, today_row):
    if status == "ok" and shift is not None and shift.checked_out_at is None:
        return "تم تسجيل حضورك — %s." % shift.in_clock()
    if status == "already" and shift is not None:
        return "انت مسجل حضور النهاردة من الساعة %s. سجّل انصراف الأول." % shift.in_clock()
    if status == "ok" and shift is not None:
        return "تم تسجيل انصرافك — %s. النهاردة %s ساعة." % (
            shift.out_clock(),
            today_row.get("hours", 0),
        )
    if status == "stale" and shift is not None:
        return "آخر حضور مسجل من غير انصراف يوم %s. سجّل حضور النهاردة الأول." % (
            services.date_label(shift.work_date)
        )
    if status == "none":
        return "مسجلتش حضور النهاردة."
    return "تم."


def _shift_payload(request, status, shift):
    assistant = _assistant(request)
    day = services.today()
    today_row = services.assistant_day_state(assistant, day)
    return {
        "status": status,
        "message": _shift_message(status, shift, today_row),
        "today": today_row,
        "month": services.assistant_month_stats(assistant),
    }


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


@require_safe
@api_manager
def notices(request):
    """Everything after the number the phone last had."""
    _touch_device(request)
    if _assistant(request) is None:
        try:
            services.ensure_assistant_month_notices()
        except Exception:
            logger.exception("assistant month notice failed")
    try:
        after = int(request.GET.get("after") or 0)
    except (TypeError, ValueError):
        after = 0
    if after < 0:
        after = 0
    rows = list(Notice.objects.filter(seq__gt=after).order_by("seq")[:200])
    read = NoticeRead.objects.filter(user=request.api_user).first()
    up_to = read.up_to if read else 0
    return _json(
        {
            "items": [
                {
                    "seq": row.seq,
                    "kind": row.kind,
                    "title": row.title,
                    "body": row.body,
                    "at": row.created_at.isoformat(),
                    "new": row.seq > up_to,
                }
                for row in rows
            ],
            "last": rows[-1].seq if rows else after,
            "read_up_to": up_to,
            "unread": Notice.objects.filter(seq__gt=up_to).count(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def notices_read(request):
    """Move this manager's read marker forward. It never moves back."""
    body = _body(request) or {}
    try:
        up_to = int(body.get("up_to") or 0)
    except (TypeError, ValueError):
        return _invalid("رقم غير صالح.")
    row, _created = NoticeRead.objects.get_or_create(user=request.api_user)
    if up_to > row.up_to:
        row.up_to = up_to
        row.save(update_fields=["up_to", "updated_at"])
    return _json(
        {"read_up_to": row.up_to, "unread": Notice.objects.filter(seq__gt=row.up_to).count()}
    )
