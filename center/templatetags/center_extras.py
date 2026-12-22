"""Template helpers: money, dates and month labels always come from the database."""
from django import template

from .. import services

register = template.Library()


@register.simple_tag(takes_context=True)
def money(context, value):
    center = context.get("center")
    unit = center.currency if center is not None else ""
    return services.format_money(value, unit=unit)


@register.simple_tag(takes_context=True)
def wa_url(context, phone, text):
    """Build a wa.me link using the country code stored in the center settings."""
    from urllib.parse import quote

    center = context.get("center")
    code = (getattr(center, "phone_code", "") or "").strip()
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = code + digits[1:]
    if not digits:
        return ""
    return f"https://wa.me/{digits}?text={quote(text)}"


@register.filter
def adate(value):
    return services.date_label(value)


@register.filter
def mlabel(value):
    return services.month_label(value)


@register.filter
def pct(part, whole):
    try:
        whole = float(whole)
        return round(float(part) / whole * 100) if whole else 0
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


@register.filter
def toast_class(tags):
    tags = str(tags or "")
    if "error" in tags:
        return "err"
    if "success" in tags:
        return "ok"
    if "warning" in tags:
        return "warn"
    return "info"
