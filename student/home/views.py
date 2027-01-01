from datetime import timedelta

from django.shortcuts import render
from django.views.decorators.http import require_safe

from center import services
from center.access.guards import student_required
from attendance.models.attendance import Attendance
from payment.models.payment import Payment

def _me(request):
    return request.user.student_profile


def _next_session_for(student, group):
    """The next meeting of the group that the student has not been marked in yet."""
    today = services.today()
    start = today
    if group is not None and Attendance.objects.filter(student=student, group=group, date=today).exists():
        start = today + timedelta(days=1)
    return services.next_session_date(group, start)


@require_safe
@student_required
def home(request):
    student = _me(request)
    group = student.group
    key = services.month_key()
    # every subject, not any of them: «مدفوع» on his own screen has to mean the
    # month is settled, and a student in two subjects can have paid one
    summary = services.paid_summary(student, key)
    paid = summary["paid"]
    grades = services.student_grade_rows(student)[:4]
    attendance = Attendance.objects.filter(student=student).select_related("group").order_by(
        "-date", "-time", "-id"
    )[:5]
    payments = Payment.objects.filter(student=student).order_by("-date", "-id")[:5]
    context = {
        "student": student,
        "group": group,
        "stage": group.stage if group else None,
        "teacher": group.teacher if group else None,
        "days_label": "، ".join(group.weekday_labels()) if group else "",
        "per_month": services.sessions_per_month(student),
        "attended": services.attended_this_month(student, key),
        "remaining": services.remaining_sessions(student, key),
        "paid": paid,
        "paid_count": summary["paid_count"],
        "paid_total": summary["total"],
        "paid_through": student.paid_through,
        "month_key": key,
        "month_label": services.month_label(key),
        "next_session": _next_session_for(student, group),
        "grades": grades,
        "average": services.student_average(student),
        "attendance": attendance,
        "payments": payments,
        "paid_total": services.student_paid_total(student),
        "month_paid_total": sum(
            (payment.amount for payment in Payment.objects.filter(
                student=student,
                date__gte=services.month_bounds(key)[0],
                date__lte=services.month_bounds(key)[1],
            )),
            services.ZERO,
        ),
    }
    return render(request, "student/home/portal/home.html", context)
