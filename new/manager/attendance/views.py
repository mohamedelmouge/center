from datetime import datetime
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from attendance.models.attendance import Attendance
from center.models.center import Center
from groupe.models.group import Group
from student.models.student import Student

def attendance_page(request):
    day = services.today()
    bulk = request.session.pop("last_bulk", None)
    payload = request.session.pop("last_scan", None)
    scan = None
    if payload:
        scan = {"status": payload.get("status"), "code": payload.get("code", "")}
        student = Student.objects.select_related("group").filter(pk=payload.get("student_id")).first()
        if student:
            record = Attendance.objects.filter(pk=payload.get("record_id")).first()
            # the subject he was scanned for, not only his main one
            group = record.group if record and record.group_id else student.group
            scan.update(
                {
                    "student": student,
                    "group": group,
                    "record": record,
                    "remaining": services.remaining_sessions(student, group=group),
                    "per": services.sessions_per_month(student, group),
                    "paid": services.month_paid(student, group=group),
                    "due": services.fee_for(student, group),
                    "collected": Decimal(payload.get("collected") or "0"),
                }
            )
    groups = list(services.groups_today(day))
    rows = [{"group": group, "stats": services.group_stats(group, day)} for group in groups]
    context = {
        "group_rows": rows,
        "scan": scan,
        "bulk": bulk,
        "day": day,
        "month_label": services.month_label(),
    }
    return render(request, "manager/attendance/attendance.html", context)


@require_POST
@guarded
def attendance_scan(request):
    code = request.POST.get("code", "")
    result = services.scan_student(code)
    status = result["status"]
    if status == "ok":
        student = result["student"]
        collected = result["collected"]
        messages.success(request, f"تم تسجيل حضور {student.name}")
        if collected:
            messages.success(request, f"وتم تحصيل الحصة {services.format_money(collected)}")
        request.session["last_scan"] = {
            "status": "ok",
            "student_id": student.pk,
            "record_id": result["record"].pk,
            "collected": str(collected),
        }
    elif status == "already":
        messages.info(request, f"{result['student'].name} مسجل حضور بالفعل النهاردة")
        request.session["last_scan"] = {
            "status": "already",
            "student_id": result["student"].pk,
            "record_id": result["record"].pk,
        }
    elif status == "unknown":
        messages.error(request, f"كود غير موجود: {result['code']}")
        request.session["last_scan"] = {"status": "unknown", "code": result["code"]}
    elif status == "no_group":
        messages.error(request, f"{result['student'].name} مش متسجل في مجموعة. عدّل بياناته من شاشة الطلاب الأول.")
    elif status == "empty":
        messages.error(request, "اكتب كود الطالب أو امسح الكارت")
    else:
        messages.error(request, "تعذّر تسجيل الحضور. حاول تاني.")
    return redirect("attendance")


@require_POST
@guarded
def attendance_bulk(request):
    """Several cards in one pass: every code is recorded, then the list is shown."""
    raw = request.POST.get("codes", "")
    codes = [part for part in raw.replace(",", " ").replace(";", " ").split() if part]
    if not codes:
        messages.error(request, "اكتب أو امسح كود واحد على الأقل")
        return redirect("attendance")
    answer = services.scan_many(codes)
    # the session is JSON: a Decimal has to travel as text
    for row in answer["results"]:
        if "collected" in row:
            row["collected"] = str(row["collected"])
    request.session["last_bulk"] = answer
    if answer["ok"]:
        messages.success(request, f"تم تسجيل حضور {answer['ok']} طالب من {answer['count']}")
    if answer["skipped"]:
        messages.info(request, f"{answer['skipped']} كود ماسجلش — التفاصيل تحت")
    return redirect("attendance")


def group_sheet(request, pk):
    group = get_object_or_404(Group.objects.select_related("teacher", "stage"), pk=pk)
    day = services.today()
    date_param = request.GET.get("date", "")
    if date_param:
        try:
            day = datetime.strptime(date_param, "%Y-%m-%d").date()
        except ValueError:
            messages.error(request, "تاريخ غير صحيح، تم استخدام تاريخ النهاردة")
    amap = services.attendance_map(group, day)
    rows = []
    for student in services.students_in_group(group):
        record = amap.get(student.pk)
        rows.append(
            {
                "student": student,
                "record": record,
                "paid": services.month_paid(student, group=group),
                "remaining": services.remaining_sessions(student, group=group),
                "is_makeup": bool(record and record.status == Attendance.STATUS_MAKEUP),
            }
        )
    context = {
        "group": group,
        "rows": rows,
        "stats": services.group_stats(group, day),
        "day": day,
        "day_label": services.date_label(day),
        "day_weekday": services.weekday_label(day.weekday()),
        "is_today": day == services.today(),
        "prev_day": (day - timedelta(days=1)).strftime("%Y-%m-%d"),
        "next_day": (day + timedelta(days=1)).strftime("%Y-%m-%d"),
        "date_param": day.strftime("%Y-%m-%d"),
        "per": group.sessions_per_month,
        "others": Student.objects.filter(active=True)
        .exclude(pk__in=services.students_in_group(group).values("pk"))
        .select_related("group")
        .order_by("name"),
    }
    return render(request, "manager/attendance/group_sheet.html", context)


@require_POST
@guarded
def group_mark(request, pk):
    group = get_object_or_404(Group, pk=pk)
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    status = request.POST.get("status") or Attendance.STATUS_PRESENT
    _record, created = services.mark_present(student, group, status=status)
    if created:
        messages.success(request, f"تم تسجيل حضور {student.name}")
    else:
        messages.info(request, f"{student.name} مسجل بالفعل النهاردة")
    return redirect(f"{reverse('group_sheet', args=[group.pk])}?date={services.today():%Y-%m-%d}")


@require_POST
@guarded
def group_makeup(request, pk):
    group = get_object_or_404(Group, pk=pk)
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    record, created = services.mark_makeup(student, group)
    if created:
        messages.success(request, f"تم تسجيل تعويض {student.name} في {group.name}")
    else:
        messages.info(request, f"{student.name} عنده سجل بالفعل في {group.name} النهاردة")
    return redirect(f"{reverse('group_sheet', args=[group.pk])}?date={services.today():%Y-%m-%d}")


@require_POST
@guarded
def attendance_delete(request, pk):
    record = get_object_or_404(Attendance.objects.select_related("student", "group"), pk=pk)
    name = record.student.name
    group_id = record.group_id
    record.delete()
    messages.success(request, f"تم حذف تسجيل حضور {name}")
    if group_id:
        return redirect(f"{reverse('group_sheet', args=[group_id])}?date={services.today():%Y-%m-%d}")
    return redirect("attendance")


def group_whatsapp(request, pk):
    group = get_object_or_404(Group, pk=pk)
    kind = request.GET.get("kind", "present")
    day = services.today()
    present_ids = set(Attendance.objects.filter(group=group, date=day).values_list("student_id", flat=True))
    students = services.students_in_group(group)
    if kind == "absent":
        students = students.exclude(pk__in=present_ids)
    else:
        students = students.filter(pk__in=present_ids)
    center = Center.get()
    rows = []
    for student in students:
        phone = student.guardian_phone or student.phone
        text = (
            f"أهلاً، {student.name} {'حضر' if kind == 'present' else 'غاب عن'} حصة "
            f"{group.name} اليوم {services.date_label(day)}."
        )
        if center.name:
            text += f" — {center.name}"
        rows.append({"student": student, "phone": phone, "text": text})
    context = {
        "group": group,
        "kind": kind,
        "kind_label": "الحضور" if kind == "present" else "الغياب",
        "rows": rows,
        "day": day,
    }
    return render(request, "manager/attendance/whatsapp.html", context)
