from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import money_payload as _money
from center import services
from attendance.models.attendance import Attendance
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import _group_in_scope
from manager.app.base import api_manager
from manager.app.payload import _group_payload
from manager.app.payload import _student_row

@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_scan_bulk(request):
    """Record several scanned cards in one request.

    The phone sends the queue of codes it collected; each is answered the same
    way a single scan is, and the whole list comes back so the screen can show
    exactly what happened to every card.
    """
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    codes = body.get("codes")
    if not isinstance(codes, list) or not codes:
        return _error("ابعت قائمة أكواد.", 400, "empty")
    answer = services.scan_many([str(code) for code in codes])
    rows = [
        {
            "code": row["code"],
            "status": row["status"],
            "label": row.get("label", ""),
            "student": row.get("student", ""),
            "student_code": row.get("student_code", ""),
            "group": row.get("group", ""),
            "collected": _money(row.get("collected") or services.ZERO),
        }
        for row in answer["results"]
    ]
    return _json({"count": answer["count"], "ok": answer["ok"], "skipped": answer["skipped"], "results": rows})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_scan(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    code = str(body.get("code") or "")
    if _assistant(request) is not None:
        peek = services.card_lookup(code)
        if peek.get("group") is not None and not _group_in_scope(request, peek["group"]):
            return _error("الكارت ده على فصل مش من فصول الحساب ده.", 403, "assistant_scope")
    result = services.scan_student(code)
    status = result["status"]

    if status in ("ok", "already"):
        student = result["student"]
        group = result["group"]
        return _json(
            {
                "status": status,
                "message": (
                    f"تم تسجيل حضور {student.name}"
                    if status == "ok"
                    else f"{student.name} مسجل حضور بالفعل النهاردة"
                ),
                "student": _student_row(student),
                "group": _group_payload(group),
                "collected": _money(result.get("collected") or services.ZERO),
                "record_id": result["record"].pk,
            }
        )
    if status == "unknown":
        return _json(
            {"status": status, "message": f"كود غير موجود: {result['code']}"}, status=404
        )
    if status == "no_group":
        return _json(
            {
                "status": status,
                "message": f"{result['student'].name} مش متسجل في مجموعة. عدّل بياناته من شاشة الطلاب الأول.",
            },
            status=400,
        )
    if status == "empty":
        return _json({"status": status, "message": "اكتب كود الطالب أو امسح الكارت"}, status=400)
    if status == "not_enrolled":
        return _json(
            {
                "status": status,
                "message": f"{result['student'].name} مش مسجل في {result['group'].name}.",
                "student": _student_row(result["student"]),
                "group": _group_payload(result["group"]),
                "enrolled": [group.name for group in result.get("enrolled") or []],
            },
            status=409,
        )
    if status == "unknown_group":
        return _json(
            {"status": status, "message": f"كود المجموعة غير موجود: {result['code']}"}, status=404
        )
    return _json({"status": "error", "message": "تعذّر تسجيل الحضور. حاول تاني."}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_makeup(request):
    """A student sitting in a lesson he is not enrolled in, recorded as a makeup."""
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    code = str(body.get("code") or "")
    if _assistant(request) is not None:
        peek = services.card_lookup(code)
        if peek.get("group") is not None and not _group_in_scope(request, peek["group"]):
            return _error("الكارت ده على فصل مش من فصول الحساب ده.", 403, "assistant_scope")
    result = services.record_makeup(code)
    status = result["status"]
    if status in ("ok", "already"):
        student = result["student"]
        return _json(
            {
                "status": status,
                "message": (
                    f"تم تسجيل {student.name} تعويض في {result['group'].name}"
                    if status == "ok"
                    else f"{student.name} مسجل بالفعل في الحصة دي"
                ),
                "student": _student_row(student),
                "group": _group_payload(result["group"]),
                "record_id": result["record"].pk,
            }
        )
    if status == "unknown":
        return _json({"status": status, "message": f"كود غير موجود: {result['code']}"}, status=404)
    if status == "unknown_group":
        return _json(
            {"status": status, "message": "الكارت لازم يكون فيه كود المجموعة عشان التعويض."},
            status=400,
        )
    return _json({"status": "empty", "message": "امسح الكارت الأول"}, status=400)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def attendance_delete(request, pk):
    record = Attendance.objects.select_related("student").filter(pk=pk).first()
    if record is None:
        return _error("سجل الحضور مش موجود.", 404, "not_found")
    name = record.student.name
    record.delete()
    return _json({"ok": True, "message": f"تم حذف تسجيل حضور {name}"})
