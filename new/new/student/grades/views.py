from django.shortcuts import render
from django.views.decorators.http import require_safe

from center import services
from center.access.guards import student_required
from student.home.views import _me

@require_safe
@student_required
def grades_page(request):
    student = _me(request)
    context = {
        "student": student,
        "rows": services.student_grade_rows(student),
        "average": services.student_average(student),
        "group": student.group,
    }
    return render(request, "student/grades/portal/grades.html", context)
