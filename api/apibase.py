"""Plumbing shared by the two JSON APIs.

Two surfaces, one database:

* ``center.api``         — the student app (one student per token, read-only);
* ``center.api_manager`` — the management app (managers only, reads and writes).

Only the mechanics both of them need live here: the JSON envelope, the token
header, the per-device token rows, the password-guessing brake, and the payload
shapes that are the same on both sides (the center's own details, money, dates).
Anything that depends on *who* is calling stays in the surface's own module.
"""
import secrets

from django.core.cache import cache
from django.http import JsonResponse

from . import services
from .models import ApiToken, Center

# One phone per sign-in; older phones drop off instead of piling up forever.
TOKENS_PER_USER = 5
# Same brake as the web sign-in page: per-IP, per-username password guessing.
FAIL_LIMIT = 8
FAIL_WINDOW = 15 * 60


# ---------------------------------------------------------------------------
# envelope
# ---------------------------------------------------------------------------
def json_response(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"ensure_ascii": False})


def error(message, status, code):
    return json_response({"error": message, "code": code}, status=status)


# ---------------------------------------------------------------------------
# tokens
# ---------------------------------------------------------------------------
def token_from(request):
    raw = (request.META.get("HTTP_AUTHORIZATION") or "").strip()
    if raw:
        parts = raw.split()
        if len(parts) == 2 and parts[0].lower() in ("bearer", "token"):
            return parts[1].strip()
        if len(parts) == 1:
            return parts[0]
    return (request.META.get("HTTP_X_API_TOKEN") or "").strip()


def issue_token(user):
    """A new device token for this account, pruning that account's older phones."""
    token = secrets.token_hex(32)
    ApiToken.objects.create(key=token, user=user)
    stale = (
        ApiToken.objects.filter(user=user)
        .order_by("-created_at")
        .values_list("pk", flat=True)[TOKENS_PER_USER:]
    )
    if stale:
        ApiToken.objects.filter(pk__in=list(stale)).delete()
    return token


# ---------------------------------------------------------------------------
# sign-in brake
# ---------------------------------------------------------------------------
def fail_key(request, username):
    ip = request.META.get("REMOTE_ADDR", "")
    return f"api-login-fail:{ip}:{(username or '').strip().lower()}"


def record_failure(key):
    try:
        cache.add(key, 0, FAIL_WINDOW)
        cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, FAIL_WINDOW)


# ---------------------------------------------------------------------------
# payload pieces
# ---------------------------------------------------------------------------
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
