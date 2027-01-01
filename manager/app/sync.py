from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from assistant.app.payload import _touch_device
from center import services
from groupe.models.group import Group
from center.models.notice import Notice
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import _invalid
from manager.app.base import _scoped_group_ids
from manager.app.base import api_manager

@require_safe
@api_manager
def sync_snapshot(request):
    """The roster and this month's attendance, for a phone that then works offline."""
    device = _touch_device(request)
    payload = services.manager_snapshot()
    scoped = _scoped_group_ids(request)
    if scoped is not None:
        allowed = set(Group.objects.filter(pk__in=scoped).values_list("code", flat=True))
        payload["groups"] = [row for row in payload.get("groups", []) if row.get("code") in allowed]
        payload["students"] = [
            row
            for row in payload.get("students", [])
            if allowed & set(row.get("groups") or [])
        ]
    if device:
        payload["update_asked"] = bool(device.update_asked_at)
    return _json(payload)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def sync_marks(request):
    """Attendance a phone recorded with no server, one outcome per item."""
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    marks = body.get("marks")
    if not isinstance(marks, list):
        return _invalid("لازم تبعت قايمة تسجيلات.")
    if len(marks) > 500:
        return _invalid("عدد التسجيلات كبير. ابعتهم على دفعات.")
    assistant = _assistant(request)
    allowed = assistant.group_ids() if assistant is not None else None
    results = services.sync_marks(
        marks, device=str(body.get("device") or ""), allowed_group_ids=allowed
    )
    synced = sum(1 for row in results if row["outcome"] == "synced")
    duplicated = sum(1 for row in results if row["outcome"] == "duplicate")
    rejected = [row for row in results if row["outcome"] == "rejected"]
    if results:
        Notice.objects.create(
            kind=Notice.KIND_SYNC,
            title="مزامنة من الموبايل: %d حضور" % synced,
            body=(
                "%d تسجيل جديد، %d كان مسجل قبل كده، %d اترفض."
                % (synced, duplicated, len(rejected))
            ),
        )
    for row in rejected:
        Notice.objects.create(
            kind=Notice.KIND_REJECTED,
            title="تسجيل محتاج مراجعة: %s" % row.get("reason", "مرفوض"),
            body="كارت: %s — التاريخ: %s" % (row.get("client_id", ""), row.get("date", "")),
        )
    return _json(
        {
            "results": results,
            "server_time": timezone.now().isoformat(),
            "counts": {
                outcome: sum(1 for row in results if row["outcome"] == outcome)
                for outcome in ("synced", "duplicate", "rejected")
            },
        }
    )
