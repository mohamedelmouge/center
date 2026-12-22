from datetime import date
from datetime import timedelta

from django.utils import timezone

from center.models.reference import Reference

def js_weekday(value):
    """Weekday index with Sunday = 0, matching how the days are stored."""
    return (value.weekday() + 1) % 7


def today():
    return timezone.localdate()


def now_time():
    return timezone.localtime().time().replace(microsecond=0)


def month_key(value=None):
    """Normalise a date, datetime or 'YYYY-MM' string to a month key."""
    if value is None or value == "":
        value = today()
    if isinstance(value, str):
        return value[:7]
    return value.strftime("%Y-%m")


def month_bounds(key):
    key = month_key(key)
    try:
        year, month = (int(part) for part in key.split("-"))
        first = date(year, month, 1)
    except (ValueError, TypeError):
        return month_bounds(None)
    last = date(year + (month == 12), (month % 12) + 1, 1) - timedelta(days=1)
    return first, last


def month_label(key=None):
    key = month_key(key)
    year, _, month = key.partition("-")
    name = (
        Reference.objects.filter(kind=Reference.KIND_MONTH, key=month)
        .values_list("label", flat=True)
        .first()
    )
    return f"{name or month} {year}".strip()


def date_label(value):
    if not value:
        return "—"
    key = value.strftime("%m")
    name = (
        Reference.objects.filter(kind=Reference.KIND_MONTH, key=key)
        .values_list("label", flat=True)
        .first()
    )
    return f"{value.day} {name or key} {value.year}"


def weekday_label(index):
    row = (
        Reference.objects.filter(kind=Reference.KIND_WEEKDAY, key=str(index))
        .values_list("label", flat=True)
        .first()
    )
    return row or ""


def month_after(key):
    """``2026-12`` -> ``2027-01``."""
    year, month = int(key[:4]), int(key[5:7])
    if month == 12:
        return f"{year + 1}-01"
    return f"{year}-{month + 1:02d}"


def next_session_date(group, day=None):
    """The next calendar day this group meets, or None if no weekday is set."""
    if group is None:
        return None
    keys = set(group.weekday_keys())
    if not keys:
        return None
    day = today() if day is None else day
    for offset in range(0, 15):
        candidate = day + timedelta(days=offset)
        if str(js_weekday(candidate)) in keys:
            return candidate
    return None
