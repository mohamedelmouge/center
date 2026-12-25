import os
import secrets
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from center import services
from center.models.center import Center
from api.models.token import ApiToken

TOKENS_PER_USER = 5

# How long a phone stays signed in without opening the app, and the outside limit
# however often it is used. A key that is never used again dies on its own.
IDLE_DAYS = int(os.environ.get("SM_TOKEN_IDLE_DAYS", "30"))
MAX_DAYS = int(os.environ.get("SM_TOKEN_MAX_DAYS", "120"))


FAIL_LIMIT = 8

# The same attempt counted per account, without the address: guessing one
# manager's password from many machines never trips the per-address counter.
ACCOUNT_FAIL_LIMIT = 25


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
    ApiToken.objects.create(
        key=token,
        user=user,
        device=device,
        expires_at=timezone.now() + timedelta(days=IDLE_DAYS),
    )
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


def account_fail_key(username):
    """The same counter without the address, so guessing from many machines is
    counted too - the per-address counter alone never sees a spread-out attempt."""
    return f"api-login-fail:account:{(username or '').strip().lower()}"


def record_failure(key):
    try:
        cache.add(key, 0, FAIL_WINDOW)
        cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, FAIL_WINDOW)


def slide_expiry(row, now=None):
    """Keep a phone signed in while it is being used, up to the outside limit."""
    now = now or timezone.now()
    if row.created_at is None:
        return
    cap = row.created_at + timedelta(days=MAX_DAYS)
    wanted = min(now + timedelta(days=IDLE_DAYS), cap)
    if row.expires_at is None or wanted > row.expires_at:
        ApiToken.objects.filter(pk=row.pk).update(expires_at=wanted)
        row.expires_at = wanted


def money_payload(value):
    amount = value if value is not None else services.ZERO
    return {"value": str(amount), "label": services.format_money(amount)}


def center_payload():
    """The tenant's own settings, for both phone apps.

    The colours travel as ready-made CSS variables, so a phone paints itself
    with the same palette as the panel without knowing how it was chosen.
    """
    from center.theme import logo as theme_logo
    from center.theme import palette as theme_palette

    center = Center.get()
    chosen = theme_palette.for_center(center)
    return {
        "name": center.name,
        "currency": center.currency,
        "demo": center.demo_data,
        "palette": chosen.as_dict(),
        "theme": theme_palette.css_variables(chosen),
        "logo": theme_logo.urls(center) or {},
    }


def date_payload(value):
    return {
        "iso": value.isoformat() if value else "",
        "label": services.date_label(value) if value else "",
    }
