from center import services
from center.models.devices import Device
from manager.app.base import _assistant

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
