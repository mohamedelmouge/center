"""The student portal.

Every page here reads exactly one student: the one ``request.user.student_profile``
points at. No view accepts a student id, a code, or a name from the request, so
there is no URL a student can edit to reach somebody else's records. All pages
are read-only; a student cannot record attendance, move money or change grades.
"""
from datetime import timedelta

from django.shortcuts import render
from django.views.decorators.http import require_safe

from . import services
from .access import student_required
from .qr import qr_svg
from .models import Attendance, Center, Payment, Student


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
    paid = services.month_paid(student, key)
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
    return render(request, "center/portal/home.html", context)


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
    return render(request, "center/portal/attendance.html", context)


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
    return render(request, "center/portal/grades.html", context)


@require_safe
@student_required
def payments_page(request):
    student = _me(request)
    key = services.month_key()
    first, last = services.month_bounds(key)
    context = {
        "student": student,
        "payments": Payment.objects.filter(student=student).order_by("-date", "-id")[:200],
        "months": services.student_payments_by_month(student),
        "paid_total": services.student_paid_total(student),
        "paid": services.month_paid(student, key),
        "paid_through": student.paid_through,
        "month_key": key,
        "month_label": services.month_label(key),
        "month_total": sum(
            (
                payment.amount
                for payment in Payment.objects.filter(
                    student=student, date__gte=first, date__lte=last
                )
            ),
            services.ZERO,
        ),
        "monthly_fee": student.monthly_fee,
        "session_price": student.session_price,
        # the month is paid per subject: show each one on its own
        "subjects": [
            {
                "group": group,
                "due": services.fee_for(student, group),
                "paid": services.month_paid(student, key, group),
            }
            for group in student.groups_list()
        ],
    }
    return render(request, "center/portal/payments.html", context)


@require_safe
@student_required
def card_page(request):
    student = _me(request)
    return render(
        request,
        "center/portal/card.html",
        {
            "student": student,
            "group": student.group,
            "center": Center.get(),
            "svg": qr_svg(student.code),
        },
    )
