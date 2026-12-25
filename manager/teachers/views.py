from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from teacher.models import Teacher
from student.models.student import Student
from center.views import _form_errors
from teacher.forms import TeacherForm

def teachers_page(request):
    key = services.month_key()
    rows = []
    for teacher in Teacher.objects.prefetch_related("groups"):
        rows.append(
            {
                "teacher": teacher,
                "groups": "، ".join(teacher.groups.values_list("subject__name", flat=True)),
                "sessions": services.teacher_sessions(teacher, key),
                "due": services.teacher_due(teacher, key),
            }
        )
    return render(request, "manager/teachers/teachers.html", {"rows": rows, "month_label": services.month_label(key)})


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
