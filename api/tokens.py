import secrets

from django.core.cache import cache

from center import services
from center.models.center import Center
from api.models.token import ApiToken

TOKENS_PER_USER = 5


FAIL_LIMIT = 8


FAIL_WINDOW = 15 * 60


def token_from(request):
    raw = (request.META.get("HTTP_AUTHORIZATION") or "").strip()
    if raw:
        parts = raw.split()
        if len(parts) == 2 and parts[0].lower() in ("bearer", "token"):
            return parts[1].strip()
        if len(parts) == 1:
            return parts[0]
    return (request.META.get("HTTP_X_API_TOKEN") or "").strip()


def issue_token(user, device=None):
    """A new token for this account on this device, pruning that account's older phones."""
    token = secrets.token_hex(32)
    ApiToken.objects.create(key=token, user=user, device=device)
    stale = (
        ApiToken.objects.filter(user=user)
        .order_by("-created_at")
        .values_list("pk", flat=True)[TOKENS_PER_USER:]
    )
    if stale:
        ApiToken.objects.filter(pk__in=list(stale)).delete()
    return token


def fail_key(request, username):
    ip = request.META.get("REMOTE_ADDR", "")
    return f"api-login-fail:{ip}:{(username or '').strip().lower()}"


def record_failure(key):
    try:
        cache.add(key, 0, FAIL_WINDOW)
        cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, FAIL_WINDOW)


def money_payload(value):
    amount = value if value is not None else services.ZERO
    return {"value": str(amount), "label": services.format_money(amount)}


def center_payload():
    center = Center.get()
    return {"name": center.name, "currency": center.currency, "demo": center.demo_data}


def date_payload(value):
    return {
        "iso": value.isoformat() if value else "",
        "label": services.date_label(value) if value else "",
    }
