from datetime import timedelta
from decimal import Decimal
import json

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_POST

from barcode.code128 import barcode_svg
from center import services
from center.access.guards import guarded
from attendance.models.attendance import Attendance
from center.models.center import Center
from center.models.stage import Stage
from exam.models.exam import Exam
from exam.models.grade import Grade
from groupe.models.group import Group
from money.models.expense import Expense
from payment.models.payment import Payment
from money.models.revenue import Revenue
from payment.models.subscription import Subscription
from teacher.models import Teacher
from student.models.enrollment import Enrollment
from student.models.student import Student
from center.views import _form_errors
from manager.apps.views import _release
from manager.apps.views import _student_release
from center.theme import drive as theme_drive
from center.theme import logo as theme_logo
from center.theme import palette as theme_palette
from manager.settings.forms import AppearanceForm
from manager.settings.forms import CenterForm
from manager.settings.forms import StageForm

def settings_page(request):
    center = Center.get()
    if request.method == "POST":
        form = CenterForm(request.POST, instance=center)
        if form.is_valid():
            form.save()
            messages.success(request, "تم حفظ بيانات السنتر")
            return redirect("settings")
        messages.error(request, _form_errors(form))
    else:
        form = CenterForm(instance=center)
    base = (center.api_base or "").strip().rstrip("/")
    code = "SRV:" + base.replace("http://", "").replace("https://", "") if base else ""
    from api.models.device import Device

    release = _release()
    install_url = request.build_absolute_uri(reverse("app_download")) if release else ""
    student_release = _student_release()
    context = {
        "form": form,
        "install_url": install_url,
        "install_version": (release or {}).get("version_name", ""),
        "install_size": round((release or {}).get("size", 0) / (1024 * 1024), 1) if release else 0,
        "student_release": student_release,
        "student_install_version": (student_release or {}).get("version_name", ""),
        "student_install_size": (
            round((student_release or {}).get("size", 0) / (1024 * 1024), 1) if student_release else 0
        ),
        "devices": list(Device.objects.all()[:100]),
        "server_code": code,
        "server_svg": barcode_svg(code) if code else "",
        "stages": Stage.objects.all(),
        "stage_form": StageForm(),
        "counts": services.counts(),
        "month_keys": _month_options(),
    }
    return render(request, "manager/settings/settings.html", context)


@require_POST
@guarded
def stage_add(request):
    form = StageForm(request.POST)
    if form.is_valid():
        stage = form.save()
        messages.success(request, f"تمت إضافة المرحلة {stage.name}")
    else:
        messages.error(request, _form_errors(form))
    return redirect("settings")


@require_POST
@guarded
def stage_delete(request, pk):
    stage = get_object_or_404(Stage, pk=pk)
    name = stage.name
    stage.delete()
    messages.success(request, f"تم حذف المرحلة {name}")
    return redirect("settings")


def backup(request):
    """Download every row as JSON, so the database can be moved between machines."""
    payload = {"exported_at": services.today().isoformat(), "center": {}, "tables": {}}
    center = Center.get()
    payload["center"] = {
        "name": center.name,
        "owner": center.owner,
        "currency": center.currency,
        "phone_code": center.phone_code,
        "code_start": center.code_start,
        "demo_data": center.demo_data,
    }

    def rows(queryset, fields):
        return [{field: getattr(obj, field) for field in fields} for obj in queryset]

    payload["tables"] = {
        "stages": rows(Stage.objects.all(), ["id", "name", "sort"]),
        "teachers": [
            {
                "id": teacher.pk,
                "name": teacher.name,
                "subject": teacher.subject.name if teacher.subject_id else "",
                "phone": teacher.phone,
                "session_pay": str(teacher.session_pay),
            }
            for teacher in Teacher.objects.select_related("subject")
        ],
        "groups": [
            {
                "id": group.pk,
                "name": group.name,
                "stage": group.stage.name if group.stage else "",
                "teacher": group.teacher.name if group.teacher else "",
                "weekdays": group.weekday_keys(),
                "time": group.time.strftime("%H:%M") if group.time else "",
                "sessions_per_month": group.sessions_per_month,
                "monthly_fee": str(group.monthly_fee),
            }
            for group in Group.objects.prefetch_related("schedule__weekday")
        ],
        "students": [
            {
                "id": student.pk,
                "code": student.code,
                "name": student.name,
                "group": student.group.name if student.group else "",
                "phone": student.phone,
                "guardian_phone": student.guardian_phone,
                "monthly_fee": str(student.monthly_due),
                "paid_through": student.paid_through,
                "active": student.active,
                "subjects": [group.name for group in student.groups_list()],
            }
            for student in Student.objects.select_related("group").prefetch_related("enrollments__group")
        ],
        "enrollments": [
            {
                "student": row.student.code,
                "group": row.group.name,

                "active": row.active,
            }
            for row in Enrollment.objects.select_related("student", "group")
        ],
        "subscriptions": [
            {
                "student": row.student.code,
                "group": row.group.name if row.group_id else "",
                "month": row.month,
                "amount": str(row.amount),
                "paid_on": row.paid_on.isoformat() if row.paid_on else "",
                "sessions_allowed": row.sessions_allowed,
                "note": row.note,
            }
            for row in Subscription.objects.select_related("student", "group")
        ],
        "attendance": [
            {
                "student": row.student.name,
                "group": row.group.name if row.group else "",
                "date": row.date.isoformat(),
                "time": row.time.strftime("%H:%M") if row.time else "",
                "status": row.status,
            }
            for row in Attendance.objects.select_related("student", "group")
        ],
        "payments": [
            {
                "student": row.student.name,
                "date": row.date.isoformat(),
                "amount": str(row.amount),
                "kind": row.kind_code,
                "note": row.note,
            }
            for row in Payment.objects.select_related("student")
        ],
        "exams": [
            {
                "title": exam.title,
                "group": exam.group.name,
                "date": exam.date.isoformat(),
                "max_score": str(exam.max_score),
                "grades": [
                    {"student": grade.student.name, "score": str(grade.score)}
                    for grade in exam.grades.select_related("student")
                ],
            }
            for exam in Exam.objects.select_related("group")
        ],
        "expenses": rows(Expense.objects.all(), ["date", "title", "amount", "category"]),
        "revenues": rows(Revenue.objects.all(), ["date", "title", "amount", "category"]),
    }
    for key, value in payload["tables"].items():
        for item in value:
            for field, cell in list(item.items()):
                if hasattr(cell, "isoformat"):
                    item[field] = cell.isoformat()
                elif isinstance(cell, Decimal):
                    item[field] = str(cell)
                elif cell is not None and hasattr(cell, "pk"):
                    # a row that became a table (a category) exports as its word
                    item[field] = str(cell)
    response = HttpResponse(
        json.dumps(payload, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8"
    )
    response["Content-Disposition"] = f'attachment; filename="center-backup-{services.today():%Y-%m-%d}.json"'
    return response


@require_POST
@guarded
def load_demo(request):
    from center.demo import load_demo_data

    summary = load_demo_data()
    messages.success(request, f"تم تحميل البيانات التجريبية: {summary}")
    return redirect("dashboard")


@require_POST
@guarded
def wipe(request):
    with transaction.atomic():
        # The logins that were created for students go with them; managers stay.
        student_user_ids = list(Student.objects.exclude(user=None).values_list("user_id", flat=True))
        Grade.objects.all().delete()
        Exam.objects.all().delete()
        Payment.objects.all().delete()
        Attendance.objects.all().delete()
        Student.objects.all().delete()
        Group.objects.all().delete()
        Teacher.objects.all().delete()
        Expense.objects.all().delete()
        Revenue.objects.all().delete()
        Stage.objects.all().delete()
        if student_user_ids:
            get_user_model().objects.filter(pk__in=student_user_ids).delete()
        center = Center.get()
        center.demo_data = False
        center.save(update_fields=["demo_data"])
    messages.success(request, "تم مسح كل البيانات. قاعدة البيانات فاضية دلوقتي.")
    return redirect("settings")


def _month_options(count=6):
    """This month and the ones before it, for the month picker."""
    key = services.month_key()
    out = []
    for _ in range(count):
        out.append({"key": key, "label": services.month_label(key)})
        first, _last = services.month_bounds(key)
        key = (first - timedelta(days=1)).strftime("%Y-%m")
    return out


def appearance_page(request):
    """The center's colours and logo. Every screen and both apps follow this."""
    center = Center.get()
    if request.method == "POST":
        form = AppearanceForm(request.POST, request.FILES, instance=center)
        if form.is_valid():
            center = form.save(commit=False)
            center.palette = form.cleaned_data["palette"]
            center.color_primary = form.cleaned_data["color_primary"]
            center.color_accent = form.cleaned_data["color_accent"]
            center.color_surface = form.cleaned_data["color_surface"]
            center.color_background = form.cleaned_data["color_background"]
            center.save()
            upload = form.cleaned_data.get("logo")
            if upload:
                theme_logo.save(center, upload)
                if center.logo_drive_error:
                    messages.warning(
                        request,
                        "اللوجو اتحفظ على السيرفر. الدرايف مش متظبط، والسبب مكتوب تحت في بطاقة اللوجو.",
                    )
                else:
                    messages.success(request, "تم حفظ اللوجو على الدرايف")
            elif form.cleaned_data.get("remove_logo"):
                theme_logo.remove(center)
                messages.success(request, "تم مسح اللوجو")
            else:
                messages.success(request, "تم حفظ الألوان")
            return redirect("appearance")
        messages.error(request, _form_errors(form))
    else:
        form = AppearanceForm(instance=center)
    chosen = theme_palette.for_center(center)
    context = {
        "form": form,
        "palette": chosen,
        "palettes": theme_palette.PALETTES,
        "theme_css": theme_palette.css_text(chosen),
        "logo": theme_logo.urls(center),
        "logo_store": theme_logo.stored(center),
        "drive_ready": theme_drive.status(),
        "drive_account": theme_drive.account_email(),
        "heading": "الشكل واللوجو",
    }
    return render(request, "manager/settings/appearance.html", context)
