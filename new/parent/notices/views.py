"""The center's notices, and the parent's own comments on them."""
from django.shortcuts import render
from django.views.decorators.http import require_safe

from comments import services as comment_services
from parent import services as parent_services
from parent.access import parent_required


@require_safe
@parent_required
def page(request):
    children = list(parent_services.children_of(request.user))
    child = parent_services.child_for(request.user, request.GET.get("child")) or (children[0] if children else None)
    context = {"children": children, "child": child, "rows": parent_services.child_rows(request.user)}
    if child is not None:
        comment_services.mark_read_by_parent(child)
        context["notices"] = parent_services.notice_rows(child)
        context["threads"] = comment_services.threads_for_student(child)
    return render(request, "parent/notices/notices.html", context)
