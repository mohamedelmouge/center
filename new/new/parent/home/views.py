"""The parent's home: one child at a time, switched from the same page."""
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_safe

from parent import services as parent_services
from parent.access import parent_required


@require_safe
@parent_required
def page(request):
    children = list(parent_services.children_of(request.user))
    if not children:
        return render(request, "parent/home/home.html", {"children": [], "child": None})
    child = parent_services.child_for(request.user, request.GET.get("child")) or children[0]
    context = {
        "children": children,
        "child": child,
        "rows": parent_services.child_rows(request.user),
        "home": parent_services.child_home(child),
    }
    return render(request, "parent/home/home.html", context)
