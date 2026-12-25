from django.shortcuts import render

from center import services
from attendance.models.attendance import Attendance
from student.models.student import Student
from manager.teachers.views import _by_school
from center.choices import stage_values
from manager.teachers.views import _filter_school

def reports_page(request):
    key = services.month_key(request.GET.get("month") or None)
    # the page sends the word for a stage; the rows store the number
    school_stage = services.stage_number(request.GET.get("school_stage"))
    school_grade = services.grade_number(school_stage, request.GET.get("school_grade"))
    if school_stage is None:
        school_stage, school_grade = "", ""
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    context = {
        "month_key": key,
        "month_label": services.month_label(key),
        "revenue": revenue,
        "expenses": expenses,
        "net": revenue["total"] - expenses["total"],
        "group_rows": services.group_report(key),
        "absent_rows": services.absent_ranking(key),
        "unpaid": _filter_school(services.unpaid_rows(key), school_stage, school_grade),
        "school_stage": school_stage,
        "school_grade": school_grade,
        "school_stage_choices": stage_values(),
        "school_grade_choices": services.school_grade_options(school_stage),
        "by_school": _by_school(key),
        "rate": services.attendance_rate(key),
        "present_count": Attendance.objects.filter(
            date__gte=services.month_bounds(key)[0], date__lte=services.month_bounds(key)[1]
        ).count(),
    }
    return render(request, "manager/reports/reports.html", context)
