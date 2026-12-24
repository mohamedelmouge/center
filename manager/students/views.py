from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from groupe.models.group import Group
from student.models.student import Student
from center.views import _form_errors
from student.forms import StudentForm

def students_page(request):
    query = request.GET.get("q", "").strip()
    group_id = request.GET.get("group", "")
    students = (
        Student.objects.select_related("group__subject", "group__stage")
        .prefetch_related("enrollments__group__subject")
        .order_by("name")
    )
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
    return render(request, "manager/students/students.html", context)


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
    return render(request, "manager/students/student_form.html", {"form": form, "student": student})


@require_POST
@guarded
def student_delete(request, pk):
    student = get_object_or_404(Student, pk=pk)
    name = student.name
    student.delete()
    messages.success(request, f"تم حذف الطالب {name}")
    return redirect("students")
