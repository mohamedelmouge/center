"""Announcements for the student app: what is live for me, and marking it read."""
import json

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from announcement import services as announcement_services
from announcement.models import Announcement
from api.json import error as _error
from api.json import json_response as _json
from student.app.auth import api_student


@require_safe
@api_student
def announcements(request):
    student = request.api_student
    rows = announcement_services.live_for_student(student)
    return _json({"rows": [announcement_services.payload(row, student.user) for row in rows]})


@csrf_exempt
@require_http_methods(["POST"])
@api_student
def announcement_read(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _error("طلب غير صالح.", 400, "bad_json")
    row = Announcement.objects.filter(pk=body.get("id")).first()
    if row is None:
        return _error("الإعلان مش موجود.", 404, "not_found")
    announcement_services.mark_read(row, request.api_student.user)
    return _json({"ok": True})
