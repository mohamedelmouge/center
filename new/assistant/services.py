from datetime import timedelta

from django.db import IntegrityError
from django.db import transaction
from django.utils import timezone

from center.models.notice import Notice
from assistant.models.assistant import Assistant
from assistant.models.notice import AssistantMonthNotice
from assistant.models.shift import AssistantShift
from center.services.dates import date_label
from center.services.dates import js_weekday
from center.services.dates import month_bounds
from center.services.dates import month_key
from center.services.dates import month_label
from center.services.dates import today
from center.services.dates import weekday_label
from center.services.format import _num
from center.services.format import _round1

LATE_GRACE_MINUTES = 10


def late_minutes(shift):
    """How late that check-in was, against the assistant's own start time.

    No start time on the account means no lateness figure at all — better than
    inventing a shift start the center never agreed to. Ten minutes of grace.
    """
    start = shift.assistant.shift_start
    if not start:
        return 0
    at = timezone.localtime(shift.checked_in_at)
    delta = (at.hour * 60 + at.minute) - (start.hour * 60 + start.minute) - LATE_GRACE_MINUTES
    return max(0, delta)


def shift_row(shift):
    """One row of the log, as the app and the web page both show it."""
    return {
        "id": shift.pk,
        "date": shift.work_date.isoformat(),
        "date_label": date_label(shift.work_date),
        "weekday": weekday_label(js_weekday(shift.work_date)),
        "in": shift.in_clock(),
        "out": shift.out_clock(),
        "minutes": shift.minutes(),
        "hours": _round1(shift.minutes() / 60),
        "hours_text": _num(shift.minutes() / 60),
        "open": shift.is_open,
        "late_minutes": late_minutes(shift),
    }


def open_shift(assistant, day=None):
    """The shift he is still inside, if it was opened today."""
    day = today() if day is None else day
    return (
        AssistantShift.objects.filter(
            assistant=assistant, work_date=day, checked_out_at__isnull=True
        )
        .select_related("assistant")
        .order_by("-checked_in_at")
        .first()
    )


def last_open_shift(assistant):
    return (
        AssistantShift.objects.filter(assistant=assistant, checked_out_at__isnull=True)
        .select_related("assistant")
        .order_by("-work_date", "-checked_in_at")
        .first()
    )


def assistant_check_in(assistant, when=None, device=""):
    """Press حضور. A second press the same day is refused while he is inside."""
    when = timezone.now() if when is None else when
    day = timezone.localtime(when).date()
    current = open_shift(assistant, day)
    if current is not None:
        return {"status": "already", "shift": current}
    shift = AssistantShift.objects.create(
        assistant=assistant,
        work_date=day,
        checked_in_at=when,
        device=(device or "")[:60],
    )
    return {"status": "ok", "shift": shift}


def assistant_check_out(assistant, when=None, device=""):
    """Press انصراف: closes today's open shift.

    ``stale`` means the last open row is from an earlier day — he never pressed
    انصراف that day. The row is left open on purpose: the month figure reports
    it as a day with no check-out instead of writing an end time nobody saw.
    """
    when = timezone.now() if when is None else when
    day = timezone.localtime(when).date()
    current = open_shift(assistant, day)
    if current is None:
        stale = last_open_shift(assistant)
        return {"status": "stale" if stale is not None else "none", "shift": stale}
    current.checked_out_at = when
    if device:
        current.device = (device or "")[:60]
    current.save(update_fields=["checked_out_at", "device"])
    return {"status": "ok", "shift": current}


def assistant_day_state(assistant, day=None):
    """Where he stands today: inside, gone home, or not in yet."""
    day = today() if day is None else day
    rows = list(
        AssistantShift.objects.filter(assistant=assistant, work_date=day)
        .select_related("assistant")
        .order_by("checked_in_at")
    )
    current = None
    for row in rows:
        if row.is_open:
            current = row
    minutes = sum(row.minutes() for row in rows)
    return {
        "date": day.isoformat(),
        "date_label": date_label(day),
        "weekday": weekday_label(js_weekday(day)),
        "in": rows[0].in_clock() if rows else "",
        "out": rows[-1].out_clock() if rows and not rows[-1].is_open else "",
        "open": current is not None,
        "open_since": current.in_clock() if current is not None else "",
        "shifts": len(rows),
        "minutes": minutes,
        "hours": _round1(minutes / 60),
        "hours_text": _num(minutes / 60),
        "late_minutes": max([late_minutes(row) for row in rows], default=0),
        "state": "in" if current is not None else ("out" if rows else "none"),
    }


def assistant_month_stats(assistant, key=None):
    """The month's إحصاء: days, hours, average arrival, lateness, missing outs."""
    key = month_key(key)
    first, last = month_bounds(key)
    rows = list(
        AssistantShift.objects.filter(
            assistant=assistant, work_date__gte=first, work_date__lte=last
        )
        .select_related("assistant")
        .order_by("work_date", "checked_in_at")
    )
    closed = [row for row in rows if not row.is_open]
    minutes = sum(row.minutes() for row in closed)
    days = len({row.work_date for row in rows})
    arrivals = []
    for row in rows:
        at = timezone.localtime(row.checked_in_at)
        arrivals.append(at.hour * 60 + at.minute)
    avg_in = ""
    if arrivals:
        mean = int(round(sum(arrivals) / len(arrivals)))
        avg_in = "%02d:%02d" % (mean // 60, mean % 60)
    late = [row for row in rows if late_minutes(row) > 0]
    return {
        "month": key,
        "label": month_label(key),
        "days": days,
        "shifts": len(rows),
        "minutes": minutes,
        "hours": _round1(minutes / 60),
        "hours_text": _num(minutes / 60),
        "avg_hours": _round1((minutes / 60) / len(closed)) if closed else 0,
        "avg_hours_text": _num((minutes / 60) / len(closed)) if closed else "0",
        "avg_in": avg_in,
        "first_in": rows[0].in_clock() if rows else "",
        "late_days": len(late),
        "late_avg": int(round(sum(late_minutes(row) for row in late) / len(late))) if late else 0,
        "missing": sum(1 for row in rows if row.is_open),
        "shift_start": assistant.shift_start.strftime("%H:%M") if assistant.shift_start else "",
    }


def assistant_log(assistant, key=None, limit=62):
    """The month's shifts, newest first, ready for a table or the app."""
    key = month_key(key)
    first, last = month_bounds(key)
    rows = (
        AssistantShift.objects.filter(
            assistant=assistant, work_date__gte=first, work_date__lte=last
        )
        .select_related("assistant")
        .order_by("-work_date", "-checked_in_at")[:limit]
    )
    return [shift_row(row) for row in rows]


def assistant_month_body(assistant, key=None):
    """The one-line summary the manager gets at the end of the month."""
    stats = assistant_month_stats(assistant, key)
    parts = ["%d يوم حضور" % stats["days"], "%s ساعة" % _num(stats["hours"])]
    if stats["avg_in"]:
        parts.append("متوسط الحضور %s" % stats["avg_in"])
    if stats["late_days"]:
        parts.append(
            "متأخر في %d يوم بمتوسط %d دقيقة" % (stats["late_days"], stats["late_avg"])
        )
    if stats["missing"]:
        parts.append("%d يوم من غير انصراف" % stats["missing"])
    return "، ".join(parts) + "."


def send_assistant_month_notice(assistant, key=None, allow_open_month=False):
    """One notice per assistant per finished month. Returns the Notice, or None."""
    key = month_key(key)
    first, last = month_bounds(key)
    if not allow_open_month and last >= today():
        return None
    stats = assistant_month_stats(assistant, key)
    if stats["shifts"] == 0:
        return None
    existing = AssistantMonthNotice.objects.filter(assistant=assistant, month=key).first()
    if existing is not None:
        return existing.notice
    name = assistant.user.get_full_name() or assistant.user.username
    try:
        with transaction.atomic():
            notice = Notice.objects.create(
                kind=Notice.KIND_ASSISTANT_MONTH,
                title="حضور المساعدين — %s — %s" % (name, stats["label"]),
                body=assistant_month_body(assistant, key),
            )
            AssistantMonthNotice.objects.create(assistant=assistant, month=key, notice=notice)
    except IntegrityError:
        return None
    return notice


def ensure_assistant_month_notices(months_back=12):
    """Send every finished month that has shifts and no notice yet.

    Called when a manager opens the app or the portal, so the month-end notice
    arrives even on a laptop that never runs a scheduler. It never announces
    the same month twice.
    """
    first_current = today().replace(day=1)
    since = first_current - timedelta(days=31 * months_back)
    rows = AssistantShift.objects.filter(
        work_date__lt=first_current, work_date__gte=since
    ).values_list("assistant_id", "work_date")
    pairs = {(assistant_id, day.strftime("%Y-%m")) for assistant_id, day in rows}
    created = []
    for assistant_id, key in sorted(pairs):
        assistant = Assistant.objects.filter(pk=assistant_id).first()
        if assistant is None:
            continue
        if AssistantMonthNotice.objects.filter(assistant=assistant, month=key).exists():
            continue
        notice = send_assistant_month_notice(assistant, key)
        if notice is not None:
            created.append(notice)
    return created


def assistants_overview(day=None, key=None):
    """Every assistant with today's state and the month's figure."""
    day = today() if day is None else day
    key = month_key(key)
    rows = []
    for assistant in (
        Assistant.objects.select_related("user").prefetch_related("groups").order_by("id")
    ):
        rows.append(
            {
                "assistant": assistant,
                "name": assistant.user.get_full_name() or assistant.user.username,
                "username": assistant.user.username,
                "active": assistant.user.is_active,
                "groups": list(assistant.groups.all()),
                "today": assistant_day_state(assistant, day),
                "month": assistant_month_stats(assistant, key),
            }
        )
    return rows
