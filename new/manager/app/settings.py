"""Settings from the manager app: center details, stages, demo data, wipe."""
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from center import services
from center.models.center import Center
from center.models.stage import Stage
from manager.app.base import _body
from manager.app.base import api_manager


def _center_payload(center):
    return {
        "name": center.name,
        "owner": center.owner,
        "currency": center.currency,
        "api_base": center.api_base,
        "phone_code": center.phone_code,
        "code_start": center.code_start,
    }


@require_safe
@api_manager
def settings(request):
    center = Center.get()
    return _json(
        {
            "center": _center_payload(center),
            "stages": [{"id": row.pk, "name": row.name} for row in Stage.objects.order_by("name")],
            "counts": services.counts(),
            "month": {"key": services.month_key(), "label": services.month_label()},
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def settings_save(request):
    center = Center.get()
    body = _body(request) or {}
    for field in ("name", "owner", "currency", "api_base", "phone_code"):
        if field in body:
            setattr(center, field, str(body.get(field) or "")[:120])
    center.save()
    return _json({"center": _center_payload(center)})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def stage_add(request):
    body = _body(request) or {}
    name = str(body.get("name") or "").strip()
    if not name:
        return _error("اكتب اسم المرحلة.", 400, "missing")
    row = Stage.objects.create(name=name[:120])
    return _json({"stage": {"id": row.pk, "name": row.name}})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def stage_delete(request):
    body = _body(request) or {}
    deleted, _detail = Stage.objects.filter(pk=body.get("id")).delete()
    if not deleted:
        return _error("المرحلة مش موجودة.", 404, "not_found")
    return _json({"deleted": deleted})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def load_demo(request):
    from center.demo import load_demo_data

    result = load_demo_data()
    return _json({"ok": True, "result": str(result)[:400]})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def wipe(request):
    """Empty the business tables. Needs the confirmation word from the app."""
    body = _body(request) or {}
    if str(body.get("confirm") or "") != "امسح":
        return _error("اكتب «امسح» للتأكيد.", 400, "not_confirmed")
    from django.core.management import call_command

    call_command("wipe_data")
    return _json({"ok": True})
