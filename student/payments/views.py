from django.shortcuts import render
from django.views.decorators.http import require_safe

from center import services
from center.access.guards import student_required
from payment.models.payment import Payment
from student.home.views import _me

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
    return render(request, "student/payments/portal/payments.html", context)
