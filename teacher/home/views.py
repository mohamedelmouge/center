"""What a teacher sees when he signs in: his classes and his money, nothing else."""
from django.shortcuts import render
from django.views.decorators.http import require_safe

from center import services
from groupe.models.group import Group
from report import services as report


def _classes(teacher):
    """His classes, each with the day it next meets."""
    rows = []
    for group in Group.objects.filter(teacher=teacher).select_related("subject"):
        rows.append({"group": group, "next_day": services.next_session_date(group)})
    return rows


@require_safe
def home(request):
    teacher = request.user.teacher_profile
    key = services.month_key()
    return render(
        request,
        "teacher/home/portal/home.html",
        {
            "teacher": teacher,
            "classes": _classes(teacher),
            "sessions": report.teacher_sessions(teacher, key),
            "due": report.teacher_due(teacher, key),
            "current_month_label": services.month_label(key),
        },
    )
