from datetime import date
from decimal import Decimal
from decimal import InvalidOperation
from functools import wraps
import json
import re

from django.http import JsonResponse
from django.utils import timezone

from api.devices_guard import guard as _device_guard
from api.json import error as _error
from api.json import json_response as _json
from api.tokens import token_from as _token_from
from center import access
from center import services
from api.models.token import ApiToken

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


MAX_LIST = 300


ASSISTANT_VIEWS = {
    "ping",
    "login",
    "logout",
    "me",
    "home",
    "groups",
    "group_detail",
    "group_mark",
    "group_enroll",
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


def api_manager(view):
    """Every management API page: a live token whose account is an active manager."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        device, blocked = _device_guard(request)
        if blocked is not None:
            return blocked
        key = _token_from(request)
        if not key:
            return _error("سجّل الدخول الأول.", 401, "no_token")
        row = ApiToken.objects.select_related("user").filter(key=key).first()
        if row is None:
            return _error("الجلسة انتهت. سجّل الدخول تاني.", 401, "bad_token")
        if row.device_id and row.device_id != device.pk:
            return _error("المفتاح ده لجهاز تاني. سجّل الدخول من الجهاز ده.", 401, "wrong_device")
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


# Imported last: these modules use each other.
from manager.app.payload import _strip_money
