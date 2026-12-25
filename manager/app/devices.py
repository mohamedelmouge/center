"""Devices from the manager app: list, approve, revoke, ask one to update."""
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.models.device import STATUS_PENDING
from api.models.device import Device
from manager.app.base import _body
from manager.app.base import api_manager


def _row(device):
    return {
        "id": device.pk,
        "key": device.key,
        "name": device.name,
        "platform": device.platform,
        "app": device.app,
        "status": device.status_code,
        "version_name": device.version_name,
        "first_seen": device.first_seen.isoformat() if device.first_seen else "",
        "last_seen": device.last_seen.isoformat() if device.last_seen else "",
    }


@require_safe
@api_manager
def devices(request):
    rows = Device.objects.order_by("-last_seen")[:300]
    return _json(
        {
            "rows": [_row(row) for row in rows],
            "pending": sum(1 for row in rows if row.status == STATUS_PENDING),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def device_approve(request):
    body = _body(request) or {}
    row = Device.objects.filter(pk=body.get("id")).first()
    if row is None:
        return _error("الجهاز مش موجود.", 404, "not_found")
    row.approve(request.api_user)
    return _json({"device": _row(row)})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def device_revoke(request):
    body = _body(request) or {}
    row = Device.objects.filter(pk=body.get("id")).first()
    if row is None:
        return _error("الجهاز مش موجود.", 404, "not_found")
    row.revoke()
    return _json({"device": _row(row)})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def device_update(request):
    body = _body(request) or {}
    row = Device.objects.filter(pk=body.get("id")).first()
    if row is None:
        return _error("الجهاز مش موجود.", 404, "not_found")
    row.update_asked_at = timezone.now()
    row.save(update_fields=["update_asked_at", "last_seen"])
    return _json({"device": _row(row)})
