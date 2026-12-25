"""Announcements from the manager app: write, schedule, stop, readers."""
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from announcement import services as announcement_services
from announcement.models import AUDIENCE_CENTER
from announcement.models import AUDIENCE_GROUP
from announcement.models import AUDIENCE_NUMBERS
from announcement.models import AUDIENCE_PARENTS
from announcement.models import AUDIENCE_STUDENT
from announcement.models import Announcement
from api.json import error as _error
from api.json import json_response as _json
from manager.app.base import _body
from manager.app.base import api_manager


def _row(row, with_readers=False):
    data = {
        "id": row.pk,
        "title": row.title,
        "body": row.body,
        "audience": row.audience_code,
        "group_id": row.group_id,
        "student_id": row.student_id,
        "status": row.status_code,
        "publish_at": row.publish_at.isoformat() if row.publish_at else "",
        "created_at": row.created_at.isoformat() if row.created_at else "",
        "readers": announcement_services.reader_count(row),
    }
    if with_readers:
        data["reader_rows"] = [
            {"name": r.user.get_full_name() or r.user.username, "at": r.read_at.isoformat()}
            for r in announcement_services.readers(row)
        ]
    return data


@require_safe
@api_manager
def announcements(request):
    rows = Announcement.objects.select_related("group", "student").order_by("-created_at")[:200]
    return _json({"rows": [_row(row) for row in rows]})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def announcement_save(request):
    body = _body(request) or {}
    pk = body.get("id")
    row = Announcement.objects.filter(pk=pk).first() if pk else Announcement()
    if row is None:
        return _error("الإعلان مش موجود.", 404, "not_found")
    title = str(body.get("title") or "").strip()
    if not title:
        return _error("اكتب عنوان الإعلان.", 400, "missing_title")
    row.title = title[:160]
    row.body = str(body.get("body") or "")[:2000]
    raw_audience = str(body.get("audience") or "center").strip()
    row.audience = AUDIENCE_NUMBERS.get(raw_audience, AUDIENCE_CENTER)
    group_id = body.get("group_id")
    student_id = body.get("student_id")
    row.group_id = group_id if row.audience in (AUDIENCE_GROUP, AUDIENCE_PARENTS) else None
    row.student_id = student_id if row.audience == AUDIENCE_STUDENT else None
    when = str(body.get("publish_at") or "").strip()
    row.publish_at = parse_datetime(when) if when else None
    row.created_by = row.created_by or request.api_user
    row.save()
    if body.get("publish"):
        announcement_services.publish(row)
    return _json({"announcement": _row(row)})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def announcement_stop(request):
    body = _body(request) or {}
    row = Announcement.objects.filter(pk=body.get("id")).first()
    if row is None:
        return _error("الإعلان مش موجود.", 404, "not_found")
    announcement_services.stop(row)
    return _json({"announcement": _row(row)})


@require_safe
@api_manager
def announcement_readers(request):
    row = Announcement.objects.filter(pk=request.GET.get("id")).first()
    if row is None:
        return _error("الإعلان مش موجود.", 404, "not_found")
    return _json({"announcement": _row(row, with_readers=True)})
