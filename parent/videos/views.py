"""The lesson videos for the children linked to this parent."""
from django.shortcuts import render
from django.views.decorators.http import require_safe

from parent import services as parent_services
from parent.access import parent_required
from video import services as video_services


@require_safe
@parent_required
def page(request):
    children = list(parent_services.children_of(request.user))
    rows = []
    for video, archived in video_services.library_for_children(children):
        row = video_services.video_row(video)
        row["archived"] = archived
        rows.append(row)
    return render(
        request,
        "parent/videos/videos.html",
        {"videos": rows, "children": children, "rows": parent_services.child_rows(request.user)},
    )
