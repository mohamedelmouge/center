import logging

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import json_response as _json
from assistant.app.payload import _touch_device
from center import services
from center.models.notice import Notice
from center.models.notice import NoticeRead
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import _invalid
from manager.app.base import api_manager

logger = logging.getLogger(__name__)

@require_safe
@api_manager
def notices(request):
    """Everything after the number the phone last had."""
    _touch_device(request)
    if _assistant(request) is None:
        try:
            services.ensure_assistant_month_notices()
        except Exception:
            logger.exception("assistant month notice failed")
    try:
        after = int(request.GET.get("after") or 0)
    except (TypeError, ValueError):
        after = 0
    if after < 0:
        after = 0
    rows = list(Notice.objects.filter(seq__gt=after).order_by("seq")[:200])
    read = NoticeRead.objects.filter(user=request.api_user).first()
    up_to = read.up_to if read else 0
    return _json(
        {
            "items": [
                {
                    "seq": row.seq,
                    "kind": row.kind_code,
                    "title": row.title,
                    "body": row.body,
                    "at": row.created_at.isoformat(),
                    "new": row.seq > up_to,
                }
                for row in rows
            ],
            "last": rows[-1].seq if rows else after,
            "read_up_to": up_to,
            "unread": Notice.objects.filter(seq__gt=up_to).count(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def notices_read(request):
    """Move this manager's read marker forward. It never moves back."""
    body = _body(request) or {}
    try:
        up_to = int(body.get("up_to") or 0)
    except (TypeError, ValueError):
        return _invalid("رقم غير صالح.")
    row, _created = NoticeRead.objects.get_or_create(user=request.api_user)
    if up_to > row.up_to:
        row.up_to = up_to
        row.save(update_fields=["up_to", "updated_at"])
    return _json(
        {"read_up_to": row.up_to, "unread": Notice.objects.filter(seq__gt=row.up_to).count()}
    )
