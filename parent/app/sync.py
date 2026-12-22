"""One snapshot the parent's phone keeps: every child, this month, plus the threads."""
from django.views.decorators.http import require_safe

from api.json import json_response as _json
from comments import services as comment_services
from parent import services as parent_services
from parent.app.auth import api_parent


@require_safe
@api_parent
def sync_snapshot(request):
    payload = {
        "children": parent_services.child_rows(request.user),
        "child_data": [],
        "comments": [],
    }
    for child in parent_services.children_of(request.user):
        payload["child_data"].append(parent_services.child_home(child))
        payload["comments"] += [comment_services.payload(r) for r in comment_services.threads_for_student(child)]
        comment_services.mark_read_by_parent(child)
    return _json(payload)
