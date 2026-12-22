"""A child's money: what is paid, what is still due."""
from django.shortcuts import render
from django.views.decorators.http import require_safe

from parent import services as parent_services
from parent.access import parent_required


@require_safe
@parent_required
def page(request):
    children = list(parent_services.children_of(request.user))
    child = parent_services.child_for(request.user, request.GET.get("child")) or (children[0] if children else None)
    context = {"children": children, "child": child, "rows": parent_services.child_rows(request.user)}
    if child is not None:
        context["payments"] = parent_services.payments_of(child)
        context["month"] = parent_services.child_home(child)["month"]
    return render(request, "parent/payments/payments.html", context)
