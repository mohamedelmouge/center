from django.shortcuts import render
from django.views.decorators.http import require_safe

from center import services
from center.access.guards import student_required
from attendance.models.attendance import Attendance
from student.home.views import _me

@require_safe
@student_required
def attendance_page(request):
    student = _me(request)
    records = Attendance.objects.filter(student=student).select_related("group").order_by(
        "-date", "-time", "-id"
    )[:200]
    context = {
        "student": student,
        "records": records,
        "months": services.student_attendance_by_month(student),
        "attended_month": services.attended_this_month(student),
        "per_month": services.sessions_per_month(student),
        "remaining": services.remaining_sessions(student),
        "month_label": services.month_label(),
    }
    return render(request, "student/attendance/portal/attendance.html", context)
