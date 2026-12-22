# imports
"""Views. Every page reads its numbers from the database through center.services."""
import json
import logging
from datetime import datetime, time, timedelta
from pathlib import Path
from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe

from . import services
from .access import ROLE_MANAGER, ROLE_STUDENT, role_of
from .barcode import barcode_svg
from .qr import qr_svg
from .forms import (
    CenterForm,
    ScheduleFormSet,
    clean_schedule_formset,
    ExamForm,
    ExpenseForm,
    GroupForm,
    PaymentForm,
    RevenueForm,
    StageForm,
    StudentForm,
    TeacherForm,
)
from .models import (
    Assistant,
    Attendance,
    Center,
    Enrollment,
    Exam,
    Expense,
    Grade,
    Group,
    Payment,
    Reference,
    Revenue,
    Stage,
    Student,
    Subscription,
    Teacher,
    Video,
)

logger = logging.getLogger(__name__)
# needes


# views

@require_POST
def device_target(request, device_id):
    """Mark one phone: tell it an update is waiting the next time it calls."""
    from django.utils import timezone as _tz

    from .models import Device

    row = get_object_or_404(Device, pk=device_id)
    row.update_asked_at = _tz.now()
    row.save(update_fields=["update_asked_at", "last_seen"])
    messages.success(request, "هيتقاله إن فيه تحديث أول ما يتصل.")
    return redirect("settings")

def dashboard(request):
    key = services.month_key()
    day = services.today()
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    groups = list(services.groups_today(day))
    rows = [{"group": group, "stats": services.group_stats(group, day)} for group in groups]
    context = {
        "revenue": revenue,
        "expenses": expenses,
        "net": revenue["total"] - expenses["total"],
        "group_rows": rows,
        "recent": services.recent_activity(limit=6),
        "students_count": Student.objects.filter(active=True).count(),
        "groups_count": Group.objects.count(),
        "present_today": Attendance.objects.filter(date=day).count(),
        "unpaid_count": services.unpaid_count(key),
        "month_key": key,
        "assistants_today": services.assistants_overview(day=day, key=key),
    }
    try:
        services.ensure_assistant_month_notices()
    except Exception:  # a notice must never take the dashboard down
        logger.exception("assistant month notice failed")
    return render(request, "center/dashboard.html", context)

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
    return render(request, "center/attendance.html", context)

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

def students_page(request):
    query = request.GET.get("q", "").strip()
    group_id = request.GET.get("group", "")
    students = Student.objects.select_related("group", "group__stage").order_by("name")
    if query:
        students = students.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(phone__icontains=query)
            | Q(guardian_phone__icontains=query)
        )
    if group_id:
        students = students.filter(enrollments__group_id=group_id, enrollments__active=True).distinct()
    rows = []
    for student in students:
        groups = student.groups_list()
        paid_rows = [services.month_paid(student, group=group) for group in groups]
        values = [value for value in paid_rows if value is not None]
        rows.append(
            {
                "student": student,
                "groups": groups,
                "paid": all(values) if values else None,
                "paid_count": sum(1 for value in values if value),
                "paid_total": len(values),
                "remaining": services.remaining_sessions(student),
                "per": services.sessions_per_month(student),
            }
        )
    context = {
        "rows": rows,
        "query": query,
        "group_id": group_id,
        "groups": Group.objects.all(),
        "total": Student.objects.count(),
    }
    return render(request, "center/students.html", context)

def student_form(request, pk=None):
    student = get_object_or_404(Student, pk=pk) if pk else None
    if request.method == "POST":
        form = StudentForm(request.POST, instance=student)
        if form.is_valid():
            saved = form.save()
            messages.success(
                request,
                f"تم {'تعديل' if student else 'إضافة'} الطالب {saved.name} — الكود {saved.code}",
            )
            return redirect("students")
        messages.error(request, _form_errors(form))
    else:
        form = StudentForm(instance=student)
    return render(request, "center/student_form.html", {"form": form, "student": student})

@require_POST
@guarded
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    name = student.name
    student.delete()
    messages.success(request, f"تم حذف الطالب {name}")
    return redirect("students")

def assistants_page(request):
    """Who is in today, each assistant's month, and one assistant's day-by-day log."""
    day = services.today()
    key = services.month_key(request.GET.get("month") or None)
    rows = services.assistants_overview(day=day, key=key)
    selected = None
    wanted = request.GET.get("assistant") or ""
    if wanted:
        selected = next((row for row in rows if str(row["assistant"].pk) == str(wanted)), None)
    context = {
        "rows": rows,
        "month_key": key,
        "month_label": services.month_label(key),
        "today_label": "%s %s" % (
            services.weekday_label(services.js_weekday(day)),
            services.date_label(day),
        ),
        "month_options": _month_options(),
        "selected": selected,
        "log": services.assistant_log(selected["assistant"], key) if selected else [],
    }
    return render(request, "center/assistants.html", context)


@require_POST
def assistant_shift_start(request):
    """The start time the lateness figure is measured against, set from the page."""
    assistant = Assistant.objects.filter(pk=request.POST.get("assistant_id")).first()
    if assistant is None:
        messages.error(request, "المساعد ده مش موجود.")
        return redirect("assistants")
    raw = (request.POST.get("shift_start") or "").strip()
    value = None
    if raw:
        try:
            hour, minute = raw.split(":")[:2]
            value = time(int(hour), int(minute))
        except (ValueError, TypeError):
            messages.error(request, "وقت غير صالح — اكتبه زي 15:00.")
            return redirect("assistants")
    assistant.shift_start = value
    assistant.save(update_fields=["shift_start"])
    if value:
        messages.success(request, "بداية الشغل اتحفظت: %s (فيه ١٠ دقايق سماح)." % value.strftime("%H:%M"))
    else:
        messages.success(request, "بداية الشغل اتشالت — مفيش حساب تأخير للمساعد ده.")
    key = services.month_key(request.POST.get("month") or None)
    return redirect("%s?month=%s&assistant=%s" % (reverse("assistants"), key, assistant.pk))


@require_POST
def assistant_notice(request):
    """Send one assistant's month notice now, without waiting for the month's end."""
    assistant = Assistant.objects.select_related("user").filter(pk=request.POST.get("assistant_id")).first()
    key = services.month_key(request.POST.get("month") or None)
    if assistant is None:
        messages.error(request, "المساعد ده مش موجود.")
        return redirect("assistants")
    notice = services.send_assistant_month_notice(assistant, key, allow_open_month=True)
    if notice is None:
        messages.info(request, "مفيش حضور مسجل في الشهر ده، أو الإشعار اتبعت قبل كده.")
    else:
        messages.success(request, "تم إرسال إشعار الشهر: %s" % notice.title)
    return redirect("%s?month=%s&assistant=%s" % (reverse("assistants"), key, assistant.pk))

def groups_page(request):
    day = services.today()
    rows = []
    for group in Group.objects.select_related("teacher", "stage").prefetch_related("schedule__weekday"):
        rows.append(
            {
                "group": group,
                "stats": services.group_stats(group, day),
                "days": "، ".join(group.weekday_labels()),
                "students": services.enrolled_count(group),
            }
        )
    return render(request, "center/groups.html", {"rows": rows})


def group_form(request, pk=None):
    """The group's own settings, including its weekly lessons.

    The lessons are the formset: he fills one row per lesson, and that is the
    number of lessons a week the group has.
    """
    group = get_object_or_404(Group, pk=pk) if pk else None
    if request.method == "POST":
        form = GroupForm(request.POST, instance=group)
        formset = ScheduleFormSet(request.POST, instance=form.instance)
        form_ok = form.is_valid()
        formset_ok = formset.is_valid()
        # always checked: the duplicate-day refusal is ours, not the formset's
        schedule_errors = clean_schedule_formset(formset)
        if form_ok and formset_ok and not schedule_errors:
            saved = form.save()
            formset.instance = saved
            formset.save()
            messages.success(request, f"تم {'تعديل' if group else 'إنشاء'} المجموعة {saved.name}")
            return redirect("groups")
        for message in schedule_errors:
            messages.error(request, message)
        if not form_ok:
            messages.error(request, _form_errors(form))
        if not formset_ok:
            messages.error(request, "راجع أيام ومواعيد الحصص تحت.")
    else:
        form = GroupForm(instance=group)
        formset = ScheduleFormSet(instance=group) if group else ScheduleFormSet()
    return render(
        request,
        "center/group_form.html",
        {"form": form, "formset": formset, "group": group, "stages": Stage.objects.all()},
    )


@require_POST
@guarded
def group_delete(request, pk):
    group = get_object_or_404(Group, pk=pk)
    name = group.name
    group.delete()
    messages.success(request, f"تم حذف المجموعة {name}")
    return redirect("groups")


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
    return render(request, "center/group_sheet.html", context)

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
    return render(request, "center/whatsapp.html", context)

def exams_page(request):
    exams = (
        Exam.objects.select_related("group")
        .annotate(graded=Count("grades"), average=Avg("grades__score"))
        .order_by("-date", "-id")
    )
    grades = Grade.objects.select_related("student", "exam").order_by("-id")[:40]
    return render(request, "center/exams.html", {"exams": exams, "grades": grades})


def exam_form(request):
    if request.method == "POST":
        form = ExamForm(request.POST)
        if form.is_valid():
            exam = form.save()
            messages.success(request, f"تم إنشاء امتحان {exam.title}")
            return redirect("exam_grades", pk=exam.pk)
        messages.error(request, _form_errors(form))
    else:
        form = ExamForm()
    return render(request, "center/exam_form.html", {"form": form})


def exam_grades(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("group"), pk=pk)
    students = services.students_in_group(exam.group)
    if request.method == "POST":
        saved = 0
        problems = []
        with transaction.atomic():
            for student in students:
                raw = (request.POST.get(f"score_{student.pk}") or "").strip()
                if raw == "":
                    Grade.objects.filter(exam=exam, student=student).delete()
                    continue
                try:
                    score = Decimal(raw)
                except (InvalidOperation, ValueError):
                    problems.append(f"{student.name}: درجة غير صحيحة")
                    continue
                if score < 0 or score > exam.max_score:
                    problems.append(f"{student.name}: الدرجة لازم تكون بين 0 و {exam.max_score}")
                    continue
                Grade.objects.update_or_create(exam=exam, student=student, defaults={"score": score})
                saved += 1
        if saved:
            messages.success(request, f"تم حفظ {saved} درجة")
        for problem in problems:
            messages.error(request, problem)
        if not saved and not problems:
            messages.info(request, "مفيش درجات اتسجلت")
        return redirect("exam_grades", pk=exam.pk)
    existing = {grade.student_id: grade for grade in Grade.objects.filter(exam=exam)}
    rows = [{"student": student, "grade": existing.get(student.pk)} for student in students]
    return render(request, "center/grades.html", {"exam": exam, "rows": rows})


@require_POST
@guarded
def exam_delete(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    title = exam.title
    exam.delete()
    messages.success(request, f"تم حذف امتحان {title}")
    return redirect("exams")
