"""The parent's comment thread: readable, and writable with an offline-safe client id."""
import json

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from comments import services as comment_services
from comments.models import ENTITY_CHOICES
from comments.models import ENTITY_NUMBERS
from comments.models import ROLE_PARENT
from parent import services as parent_services
from parent.app.auth import api_parent

# the app sends the word for the kind of record; the row stores the number
ALLOWED = dict(ENTITY_NUMBERS)


@require_safe
@api_parent
def list_comments(request):
    child = parent_services.child_for(request.user, request.GET.get("child")) or parent_services.default_child(request.user)
    if child is None:
        return _error("مفيش طالب مربوط بالحساب ده.", 404, "no_children")
    rows = comment_services.threads_for_student(child)
    entity = (request.GET.get("entity") or "").strip()
    entity_id = request.GET.get("entity_id")
    if entity and entity_id:
        rows = rows.filter(
            entity=comment_services.ENTITY_NUMBERS.get(entity, entity), entity_id=entity_id
        )
    return _json({"rows": [comment_services.payload(r) for r in rows]})


@csrf_exempt
@require_http_methods(["POST"])
@api_parent
def add_comment(request):
    try:
        body = json.loads(request.body.decode("utf-8") or "{}")
    except (ValueError, UnicodeDecodeError):
        return _error("طلب غير صالح.", 400, "bad_json")
    if not isinstance(body, dict):
        return _error("طلب غير صالح.", 400, "bad_json")
    child = parent_services.child_for(request.user, body.get("child")) or parent_services.default_child(request.user)
    if child is None:
        return _error("مفيش طالب مربوط بالحساب ده.", 404, "no_children")
    entity = str(body.get("entity") or "").strip()
    if entity not in ALLOWED:
        return _error("نوع السجل غير معروف.", 400, "bad_entity")
    try:
        entity_id = int(body.get("entity_id"))
    except (TypeError, ValueError):
        return _error("رقم السجل مطلوب.", 400, "bad_entity_id")
    text = str(body.get("body") or "").strip()
    if not text:
        return _error("اكتب التعليق.", 400, "empty")
    client_id = str(body.get("client_id") or "").strip() or None
    row, state = comment_services.add(
        request.user, child, entity, entity_id, text, client_id=client_id, role=ROLE_PARENT
    )
    if row is None:
        return _error("اكتب التعليق.", 400, "empty")
    return _json({"comment": comment_services.payload(row), "state": state})
