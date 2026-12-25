from datetime import date

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import date_payload as _date_payload
from center import services
from attendance.models.attendance import Attendance
from groupe.models.group import Group
from student.models.student import Student
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import _group_in_scope
from manager.app.base import _invalid
from manager.app.base import _scoped_group_ids
from manager.app.base import api_manager
from manager.app.payload import _group_payload
from manager.app.payload import _month_payload
from manager.app.payload import _roster_rows

@require_safe
@api_manager
def groups(request):
    day = services.today()
    scoped = _scoped_group_ids(request)
    queryset = Group.objects.select_related("teacher", "stage", "subject").order_by("subject__name")
    if scoped is not None:
        queryset = queryset.filter(pk__in=scoped)
    rows = [_group_payload(group, day) for group in queryset]
    return _json({"today": _date_payload(day), "month": _month_payload(), "groups": rows})


def _day_from_request(request):
    raw = str(request.GET.get("date") or "").strip()
    if not raw:
        return services.today()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return services.today()


@require_safe
@api_manager
def group_detail(request, pk):
    group = Group.objects.select_related("teacher", "stage").filter(pk=pk).first()
    if group is None:
        return _error("المجموعة مش موجودة.", 404, "not_found")
    if not _group_in_scope(request, group):
        return _error("الحساب ده مش على الفصل ده.", 403, "assistant_scope")
    day = _day_from_request(request)
    return _json(
        {
            "center": _center_payload(),
            "group": _group_payload(group, day),
            "date": _date_payload(day),
            "today_iso": services.today().isoformat(),
            "month": _month_payload(),
            "stats": services.group_stats(group, day),
            "rows": _roster_rows(group, day),
            "candidates": [
                {"id": student.pk, "code": student.code, "name": student.name,
                 "group": student.group.name if student.group else "",
                 "school_label": student.school_label(),
                 "can_join": services.school_match(student, group)[0]}
                for student in Student.objects.filter(active=True)
                .exclude(pk__in=services.students_in_group(group).values("pk"))
                .select_related("group")
                .order_by("name")
            ],
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def group_enroll(request, pk):
    """Add a student to this class from the class screen on the phone."""
    group = Group.objects.filter(pk=pk).first()
    if group is None:
        return _error("المجموعة مش موجودة.", 404, "not_found")
    if not _group_in_scope(request, group):
        return _error("الحساب ده مش على الفصل ده.", 403, "assistant_scope")
    if _assistant(request) is not None:
        return _error("ضم الطلاب للمجموعات للإدارة بس.", 403, "assistant_forbidden")
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    student = Student.objects.select_related("group").filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "student_not_found")
    ok, warning = services.school_match(student, group)
    if not ok:
        return _error(warning, 400, "school_mismatch")
    _row, created = services.add_to_group(student, group)
    return _json(
        {
            "ok": True,
            "created": created,
            "message": (
                f"تم ضم {student.name} لمجموعة {group.name}"
                if created
                else f"{student.name} في {group.name} بالفعل"
            ),
            "warning": warning,
            "group": _group_payload(group),
            "rows": _roster_rows(group, services.today()),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def group_mark(request, pk):
    group = Group.objects.filter(pk=pk).first()
    if group is None:
        return _error("المجموعة مش موجودة.", 404, "not_found")
    if not _group_in_scope(request, group):
        return _error("الحساب ده مش على الفصل ده.", 403, "assistant_scope")
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")

    student = Student.objects.select_related("group").filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "student_not_found")
    if student.group_id != group.pk:
        return _error("الطالب مش في المجموعة دي.", 400, "not_in_group")

    # the phone sends the word; the number is what gets stored
    raw = body.get("status", Attendance.STATUS_CODES[Attendance.STATUS_PRESENT])
    wanted = {code: number for number, code in Attendance.STATUS_CODES.items()}
    try:
        status = int(raw) if str(raw).strip().isdigit() else wanted[str(raw).strip()]
    except KeyError:
        return _invalid("حالة الحضور غير صحيحة")
    if status == Attendance.STATUS_MAKEUP:
        record, created = services.mark_makeup(student, group)
    elif status == Attendance.STATUS_PRESENT:
        record, created = services.mark_present(student, group)
    else:
        return _invalid("حالة الحضور غير صحيحة")

    return _json(
        {
            "ok": True,
            "created": created,
            "record": {
                "id": record.pk,
                "status": record.status_code,
                "status_label": record.get_status_display(),
            },
            "stats": services.group_stats(group),
            "row": next(
                (row for row in _roster_rows(group, services.today()) if row["id"] == student.pk), None
            ),
        }
    )
