"""The parent's children, and one child's data — the same shapes the student app uses."""
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from comments import services as comment_services
from parent import services as parent_services
from parent.app.auth import api_parent


def _child(request):
    child = parent_services.child_for(request.user, request.GET.get("child"))
    if child is None:
        child = parent_services.default_child(request.user)
    return child


@require_safe
@api_parent
def children(request):
    return _json({"children": parent_services.child_rows(request.user)})


@require_safe
@api_parent
def home(request):
    child = _child(request)
    if child is None:
        return _error("مفيش طالب مربوط بالحساب ده.", 404, "no_children")
    payload = parent_services.child_home(child)
    payload["children"] = parent_services.child_rows(request.user)
    payload["comments"] = [comment_services.payload(r) for r in comment_services.threads_for_student(child)]
    comment_services.mark_read_by_parent(child)
    return _json(payload)


@require_safe
@api_parent
def attendance(request):
    child = _child(request)
    if child is None:
        return _error("مفيش طالب مربوط بالحساب ده.", 404, "no_children")
    return _json({"student_id": child.pk, "rows": parent_services.attendance_of(child)})


@require_safe
@api_parent
def payments(request):
    child = _child(request)
    if child is None:
        return _error("مفيش طالب مربوط بالحساب ده.", 404, "no_children")
    return _json({"student_id": child.pk, "rows": parent_services.payments_of(child)})


@require_safe
@api_parent
def grades(request):
    child = _child(request)
    if child is None:
        return _error("مفيش طالب مربوط بالحساب ده.", 404, "no_children")
    return _json({"student_id": child.pk, "rows": parent_services.grades_of(child)})


@require_safe
@api_parent
def notices(request):
    child = _child(request)
    return _json({"rows": parent_services.notice_rows(child)})


@require_safe
@api_parent
def videos(request):
    from parent import services as parent_services
    from video import services as video_services

    from video import grants as video_grants

    children = list(parent_services.children_of(request.user))
    rows = []
    for video, archived in video_services.library_for_children(children):
        row = video_services.video_row(video)
        rows.append(
            {
                "id": row["id"],
                "title": row["title"],
                "note": row["note"],
                "group": row["group"],
                "archived": archived,
                "thumb": (
                    request.build_absolute_uri(
                        f"/thumb/{row['id']}/{video_grants.make_grant(row['id'], request.user.pk)}/"
                    )
                    if row["youtube_id"]
                    else ""
                ),
                "play": request.build_absolute_uri(
                    f"/play/{row['id']}/{video_grants.make_grant(row['id'], request.user.pk)}/"
                ),
            }
        )
    return _json({"rows": rows})
