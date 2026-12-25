import logging

from django.shortcuts import render

from center import services

logger = logging.getLogger(__name__)

def dashboard(request):
    key = services.month_key()
    day = services.today()
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    numbers = services.dashboard_counts(key, day)
    groups = list(services.groups_today(day))
    rows = [{"group": group, "stats": services.group_stats(group, day)} for group in groups]
    context = {
        "revenue": revenue,
        "expenses": expenses,
        "net": revenue["total"] - expenses["total"],
        "group_rows": rows,
        "recent": services.recent_activity(limit=6),
        "students_count": numbers["students"],
        "groups_count": numbers["groups"],
        "present_today": numbers["present_today"],
        "unpaid_count": numbers["unpaid"],
        "month_key": key,
        "assistants_today": services.assistants_overview(day=day, key=key),
    }
    try:
        services.ensure_assistant_month_notices()
    except Exception:  # a notice must never take the dashboard down
        logger.exception("assistant month notice failed")
    try:
        services.purge_notices()
    except Exception:  # cleaning up must never take the dashboard down
        logger.exception("notice purge failed")
    return render(request, "manager/dashboard/dashboard.html", context)
