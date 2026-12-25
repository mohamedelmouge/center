"""The app registers its phone here before anything else works."""
import json

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api import devices as device_rules
from api.json import error as _error
from api.json import json_response as _json


@csrf_exempt
@require_http_methods(["POST"])
def register(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _error("طلب غير صالح.", 400, "bad_json")
    if not isinstance(body, dict):
        return _error("طلب غير صالح.", 400, "bad_json")
    key = str(body.get("device_id") or "").strip()
    row, state = device_rules.register(
        key,
        name=str(body.get("name") or ""),
        platform=str(body.get("platform") or ""),
        app=str(body.get("app") or "manager"),
        version_code=int(body.get("version_code") or 0),
        version_name=str(body.get("version_name") or ""),
    )
    if row is None:
        return _error("مفيش معرّف جهاز.", 400, "no_device")
    return _json(
        {
            "device_id": row.key,
            "status": row.status,
            "approved": row.approved,
            "name": row.name,
        }
    )


@require_safe
def status(request):
    row, problem = device_rules.check(request)
    if row is None:
        return _error("الجهاز مش مسجل.", 403, problem or "unknown_device")
    return _json({"device_id": row.key, "status": row.status_code, "approved": row.approved})
