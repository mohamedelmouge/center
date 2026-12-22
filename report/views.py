from django.shortcuts import render

# Create your views here.
def reports_page(request):
    key = services.month_key(request.GET.get("month") or None)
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
        "unpaid": services.unpaid_rows(key),
        "rate": services.attendance_rate(key),
        "present_count": Attendance.objects.filter(
            date__gte=services.month_bounds(key)[0], date__lte=services.month_bounds(key)[1]
        ).count(),
    }
    return render(request, "center/reports.html", context)
