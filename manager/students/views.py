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
from student.queries import list_queryset
from center.views import _form_errors
from student.forms import StudentForm

PER_PAGE = 50


def _page_number(raw):
    """The page a screen asked for, one when it asked for nothing sensible."""
    try:
        return max(1, int(raw))
    except (TypeError, ValueError):
        return 1


def students_page(request):
    query = request.GET.get("q", "").strip()
    group_id = request.GET.get("group", "")
    key = services.month_key()
    students = list_queryset().order_by("name")
    if query:
        students = students.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(phone__icontains=query)
            | Q(guardian_phone__icontains=query)
        )
    if group_id:
        students = students.filter(enrollments__group_id=group_id, enrollments__active=True).distinct()
    matched = students.count()
    pages = max(1, -(-matched // PER_PAGE))
    page = min(_page_number(request.GET.get("page")), pages)
    start = (page - 1) * PER_PAGE
    page_students = list(students[start:start + PER_PAGE])
    # One query for what is paid this month, one for the attendance of the page.
    paid = services.paid_pairs(page_students, key)
    # Per subject, because the allowance it is taken off belongs to one subject:
    # a two-subject student's lessons in the other subject used to eat into this
    # one's month and make him look short.
    attended = services.attended_counts_by_group(page_students, key)
    rows = []
    for student in page_students:
        groups = student.groups_list()
        values = [services.paid_in(paid, student, group) for group in groups]
        per = services.sessions_per_month(student)
        rows.append(
            {
                "student": student,
                "groups": groups,
                "paid": all(values) if values else None,
                "paid_count": sum(1 for value in values if value),
                "paid_total": len(values),
                "remaining": max(0, per - attended.get((student.pk, student.group_id), 0)),
                "per": per,
            }
        )
    context = {
        "rows": rows,
        "query": query,
        "group_id": group_id,
        "groups": Group.objects.select_related("subject").only("id", "subject__name"),
        "total": Student.objects.count(),
        "matched": matched,
        "page": page,
        "pages": pages,
        "per_page": PER_PAGE,
        "page_numbers": _page_window(page, pages),
    }
    return render(request, "manager/students/students.html", context)


def _page_window(page, pages, span=2):
    """The page links to show: the page he is on and a couple either side."""
    first = max(1, page - span)
    last = min(pages, page + span)
    return range(first, last + 1)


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
