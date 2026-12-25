from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from accounts import services as account_services
from center import services
from center.access.guards import guarded
from teacher.models import Teacher
from student.models.student import Student
from center.views import _form_errors
from teacher.forms import TeacherForm

def teachers_page(request):
    key = services.month_key()
    rows = []
    for teacher in Teacher.objects.select_related("user", "subject").prefetch_related("groups"):
        rows.append(
            {
                "teacher": teacher,
                "groups": "، ".join(teacher.groups.values_list("subject__name", flat=True)),
                "sessions": services.teacher_sessions(teacher, key),
                "due": services.teacher_due(teacher, key),
                "account": teacher.user,
                "active": bool(teacher.user and teacher.user.is_active),
                "last_login": teacher.user.last_login if teacher.user_id else None,
                "must_change": bool(teacher.user_id and account_services.needs_change(teacher.user)),
            }
        )
    return render(request, "manager/teachers/teachers.html", {"rows": rows, "month_label": services.month_label(key)})


def _teacher(pk):
    return get_object_or_404(Teacher, pk=pk)


def _one_time(request, teacher, raw, what):
    """The temporary password is shown once, in this message, and never again."""
    messages.success(
        request,
        f"{what} {teacher.name}: {raw} — اكتبها له مرة واحدة، وهيتطلب يغيّرها أول دخول.",
    )


@require_POST
@guarded
def teacher_account_create(request, pk):
    """A login for this teacher, made from this screen: no command, no admin."""
    teacher = _teacher(pk)
    if teacher.user_id:
        messages.error(request, f"{teacher.name} عنده حساب دخول بالفعل. تقدر تجدّد كلمة سره.")
        return redirect("teachers")
    username = (request.POST.get("username") or f"t{teacher.pk}").strip()
    if get_user_model().objects.filter(username__iexact=username).exists():
        messages.error(request, f"فيه حساب بالاسم ده بالفعل: {username}")
        return redirect("teachers")
    raw = account_services.temporary_password()
    with transaction.atomic():
        user = get_user_model().objects.create_user(
            username=username, password=raw, first_name=teacher.name[:150]
        )
        account_services.set_password(user, raw, must_change=True, given_by=request.user)
        teacher.user = user
        teacher.save(update_fields=["user"])
    _one_time(request, teacher, raw, "حساب دخول جديد")
    return redirect("teachers")


@require_POST
@guarded
def teacher_account_reset(request, pk):
    teacher = _teacher(pk)
    if not teacher.user_id:
        messages.error(request, f"{teacher.name} مفيش له حساب دخول. اعمل حساب الأول.")
        return redirect("teachers")
    raw = account_services.reset_password(teacher.user, given_by=request.user)
    _one_time(request, teacher, raw, "كلمة سر مؤقتة")
    return redirect("teachers")


@require_POST
@guarded
def teacher_account_toggle(request, pk):
    teacher = _teacher(pk)
    if not teacher.user_id:
        messages.error(request, f"{teacher.name} مفيش له حساب دخول.")
        return redirect("teachers")
    user = teacher.user
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    if not user.is_active:
        # A stopped account must not keep a live phone.
        account_services.logout_everywhere(user)
    state = "مفتوح" if user.is_active else "موقوف"
    messages.success(request, f"حساب {teacher.name} بقى {state}")
    return redirect("teachers")


@require_POST
@guarded
def teacher_logout_everywhere(request, pk):
    teacher = _teacher(pk)
    if not teacher.user_id:
        messages.error(request, f"{teacher.name} مفيش له حساب دخول.")
        return redirect("teachers")
    counts = account_services.logout_everywhere(teacher.user)
    messages.success(
        request,
        f"تم إنهاء جلسات {teacher.name}: {counts['tokens']} مفتاح تطبيق و{counts['sessions']} جلسة متصفح.",
    )
    return redirect("teachers")


@require_POST
@guarded
def teacher_account_delete(request, pk):
    teacher = _teacher(pk)
    if not teacher.user_id:
        messages.error(request, f"{teacher.name} مفيش له حساب دخول.")
        return redirect("teachers")
    user = teacher.user
    name = teacher.name
    with transaction.atomic():
        teacher.user = None
        teacher.save(update_fields=["user"])
        user.delete()
    messages.success(request, f"تم حذف حساب دخول {name}. المدرس نفسه لسه موجود.")
    return redirect("teachers")


def teacher_form(request, pk=None):
    teacher = get_object_or_404(Teacher, pk=pk) if pk else None
    if request.method == "POST":
        form = TeacherForm(request.POST, instance=teacher)
        if form.is_valid():
            saved = form.save()
            messages.success(request, f"تم {'تعديل' if teacher else 'إضافة'} المدرس {saved.name}")
            return redirect("teachers")
        messages.error(request, _form_errors(form))
    else:
        form = TeacherForm(instance=teacher)
    return render(request, "manager/teachers/teacher_form.html", {"form": form, "teacher": teacher})


@require_POST
@guarded
def teacher_delete(request, pk):
    teacher = get_object_or_404(Teacher, pk=pk)
    name = teacher.name
    teacher.delete()
    messages.success(request, f"تم حذف المدرس {name}")
    return redirect("teachers")


def _filter_school(rows, stage, grade):
    """Rows whose student is in this stage/grade; no filter when both are empty."""
    wanted_stage = services.stage_number(stage)
    if wanted_stage is None:
        return rows
    wanted_grade = services.grade_number(wanted_stage, grade)
    kept = []
    for row in rows:
        student = row.get("student")
        if student is None:
            continue
        if student.school_stage != wanted_stage:
            continue
        if wanted_grade is not None and student.school_grade != wanted_grade:
            continue
        kept.append(row)
    return kept


def _by_school(key):
    """How many active students in each stage and year."""
    rows = []
    for value, label in Student.SCHOOL_STAGE_CHOICES:
        students = Student.objects.filter(active=True, school_stage=value)
        grades = []
        for grade_value, grade_label in services.school_grade_options(value):
            grades.append(
                {"value": grade_value, "label": grade_label,
                 "count": students.filter(school_grade=grade_value).count()}
            )
        rows.append({"value": value, "label": label, "count": students.count(), "grades": grades})
    return rows
