"""Announcements for the parent app, for the children linked to this account."""
import json

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from announcement import services as announcement_services
from announcement.models import Announcement
from api.json import error as _error
from api.json import json_response as _json
from parent.app.auth import api_parent


@require_safe
@api_parent
def announcements(request):
    rows = announcement_services.live_for_parent(request.user)
    return _json({"rows": [announcement_services.payload(row, request.user) for row in rows]})


@csrf_exempt
@require_http_methods(["POST"])
@api_parent
def announcement_read(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _error("طلب غير صالح.", 400, "bad_json")
    row = Announcement.objects.filter(pk=body.get("id")).first()
    if row is None:
        return _error("الإعلان مش موجود.", 404, "not_found")
    announcement_services.mark_read(row, request.user)
    return _json({"ok": True})
