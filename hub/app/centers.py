"""The student's side of the platform: sign in, find a center, ask to join.

These endpoints work on the control file only. Nothing here reads a center's own
file, and nothing here can see a student's attendance, money or grades.
"""
import json

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_safe

from accounts import services as account_services
from api.json import error as _error
from api.json import json_response as _json
from control import accounts as central
from control import search
from control.models import CenterListing, EnrollmentRequest


def _body(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _token(request):
    raw = (request.META.get("HTTP_AUTHORIZATION") or "").strip()
    if raw.lower().startswith("bearer "):
        return raw[7:].strip()
    return (request.META.get("HTTP_X_CENTRAL_TOKEN") or "").strip()


def _account(request):
    return central.account_for(_token(request))


def _need(request):
    account = _account(request)
    if account is None:
        return None, _error("سجّل الدخول الأول.", 401, "no_token")
    return account, None


def _distance_args(request):
    try:
        lat = float(request.GET.get("lat"))
        lng = float(request.GET.get("lng"))
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def _listing_row(listing, metres=None):
    return {
        "slug": listing.center.slug,
        "name": listing.center.name,
        "area": listing.area,
        "subjects": listing.subjects,
        "distance_m": None if metres is None else round(metres),
        "distance_label": search.distance_label(metres),
        "address": f"/c/{listing.center.slug}/",
    }


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    body = _body(request)
    phone = body.get("phone") or body.get("username") or ""
    password = body.get("password") or ""
    if not phone or not password:
        return _error("اكتب رقم الموبايل وكلمة السر.", 400, "missing")
    account, message = central.sign_in(phone, password)
    if account is None:
        account_services.record_failed(phone, request)
        return _error(message, 401, "bad_credentials")
    account_services.record_ok(phone, None, request)
    return _json(
        {
            "token": central.issue_token(account),
            "student": {"name": account.name, "phone": account.phone},
            "must_change_password": account.must_change,
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
def logout(request):
    account, blocked = _need(request)
    if blocked is not None:
        return blocked
    from control.models import CentralToken

    CentralToken.objects.filter(account=account).delete()
    return _json({"ok": True})


@require_safe
def centers(request):
    """The published listing: what a center chose to show, and nothing else."""
    account, blocked = _need(request)
    if blocked is not None:
        return blocked
    rows = list(CenterListing.objects.filter(published=True).select_related("center"))
    text = (request.GET.get("q") or "").strip()
    area = (request.GET.get("area") or "").strip()
    subject = (request.GET.get("subject") or "").strip()
    if text:
        rows = [row for row in rows if text in row.center.name]
    if area:
        rows = [row for row in rows if area in (row.area or "")]
    if subject:
        rows = [
            row for row in rows
            if any(subject in str(item.get("name", "")) for item in (row.subjects or []))
        ]
    where = _distance_args(request)
    if where is None:
        # no location, or none allowed: the list still works, just not by distance
        rows.sort(key=lambda row: row.center.name)
        return _json({"centers": [_listing_row(row) for row in rows], "sorted_by": "name"})
    ordered = search.nearest(rows, where[0], where[1])
    return _json(
        {
            "centers": [_listing_row(row, metres) for metres, row in ordered],
            "sorted_by": "distance",
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
def ask(request, slug):
    """Ask to join a center. This writes one row in the control file and nothing else."""
    account, blocked = _need(request)
    if blocked is not None:
        return blocked
    listing = CenterListing.objects.filter(center__slug=slug, published=True).select_related("center").first()
    if listing is None:
        return _error("السنتر مش موجود.", 404, "not_found")
    row, created = EnrollmentRequest.objects.get_or_create(
        account=account,
        center=listing.center,
        defaults={"note": str(_body(request).get("note") or "")[:300]},
    )
    if not created and row.state != EnrollmentRequest.STATE_PENDING:
        return _error("الطلب اتحسم قبل كده.", 400, "already_decided")
    return _json({"request": _request_row(row), "created": created})


@require_safe
def my_requests(request):
    """What happened to what he asked for, told plainly and without reasons."""
    account, blocked = _need(request)
    if blocked is not None:
        return blocked
    rows = EnrollmentRequest.objects.filter(account=account).select_related("center")
    return _json({"requests": [_request_row(row) for row in rows]})


MESSAGES = {
    EnrollmentRequest.STATE_PENDING: "طلبك مستني موافقة السنتر.",
    EnrollmentRequest.STATE_APPROVED: "السنتر وافق عليك. تقدر تفتحه دلوقتي من قائمة السناتر.",
    EnrollmentRequest.STATE_REJECTED: "السنتر رفض الطلب.",
}


def _request_row(row):
    return {
        "center": row.center.name,
        "slug": row.center.slug,
        "address": f"/c/{row.center.slug}/",
        "state": row.state,
        "state_label": row.get_state_display(),
        "message": MESSAGES.get(row.state, ""),
        "asked_at": row.created_at.isoformat(),
    }
