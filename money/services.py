from django.db.models import Sum

from money.models.expense import Expense
from payment.models.payment import Payment
from money.models.revenue import Revenue
from center.services.dates import date_label
from center.services.dates import month_bounds
from center.services.dates import today
from center.services.dates import weekday_label
from center.services.format import ZERO

def revenue_of(key=None):
    first, last = month_bounds(key)
    payments = Payment.objects.filter(date__gte=first, date__lte=last).select_related("student")
    extra = Revenue.objects.filter(date__gte=first, date__lte=last)
    total = (payments.aggregate(s=Sum("amount"))["s"] or ZERO) + (
        extra.aggregate(s=Sum("amount"))["s"] or ZERO
    )
    return {
        "payments": payments,
        "extra": extra,
        "payments_total": payments.aggregate(s=Sum("amount"))["s"] or ZERO,
        "extra_total": extra.aggregate(s=Sum("amount"))["s"] or ZERO,
        "total": total,
    }


def expenses_of(key=None):
    first, last = month_bounds(key)
    rows = Expense.objects.filter(date__gte=first, date__lte=last)
    return {"rows": rows, "total": rows.aggregate(s=Sum("amount"))["s"] or ZERO}


def net_of(key=None):
    revenue = revenue_of(key)["total"]
    expenses = expenses_of(key)["total"]
    return revenue - expenses


def day_revenue(day=None):
    """One day's money, with its own date: what came in, what went out, what is left.

    The day is never typed: it is the center's today unless a caller passes one.
    """
    day = today() if day is None else day
    payments = Payment.objects.filter(date=day).select_related("student").order_by("-id")
    extra = Revenue.objects.filter(date=day).order_by("-id")
    expenses = Expense.objects.filter(date=day).order_by("-id")
    payments_total = payments.aggregate(s=Sum("amount"))["s"] or ZERO
    extra_total = extra.aggregate(s=Sum("amount"))["s"] or ZERO
    expenses_total = expenses.aggregate(s=Sum("amount"))["s"] or ZERO
    return {
        "date": day,
        "label": date_label(day),
        "weekday": weekday_label(day.weekday()),
        "payments": payments,
        "extra": extra,
        "expenses": expenses,
        "payments_total": payments_total,
        "extra_total": extra_total,
        "total": payments_total + extra_total,
        "expenses_total": expenses_total,
        "net": payments_total + extra_total - expenses_total,
        "count": payments.count(),
    }
