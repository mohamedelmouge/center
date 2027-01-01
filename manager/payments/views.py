from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from groupe.models.group import Group
from payment.models.payment import Payment
from student.models.student import Student
from center.views import _form_errors
from payment.forms import PaymentForm

def payments_page(request):
    key = services.month_key()
    unpaid = services.unpaid_rows(key)
    payments = Payment.objects.select_related("student").order_by("-date", "-id")[:60]
    context = {
        "form": PaymentForm(),
        "unpaid": unpaid,
        "payments": payments,
        "month_key": key,
        "month_label": services.month_label(key),
    }
    return render(request, "manager/payments/payments.html", context)


@require_POST
@guarded
def payment_add(request):
    form = PaymentForm(request.POST)
    if form.is_valid():
        data = form.cleaned_data
        if data["kind"] == Payment.KIND_MONTH:
            # A monthly payment is a month settled, so it has to leave the
            # subscription behind it: saving only the payment recorded money
            # while the student stayed on the unpaid list for the same month.
            # The figure is what was actually taken - this screen records money
            # already in the drawer, it does not claim the subject's price.
            key = services.month_key()
            try:
                _subscription, payment = services.collect_month(
                    data["student"],
                    key=key,
                    amount=data["amount"],
                    group=data["student"].group,
                    allow_less=True,
                )
            except ValueError as exc:
                messages.error(request, str(exc))
                return redirect("payments")
            messages.success(
                request,
                f"تم تسجيل اشتراك {services.month_label(key)}"
                f" للطالب {payment.student.name}: {services.format_money(payment.amount)}",
            )
            return redirect("payments")
        payment = form.save()
        messages.success(
            request,
            f"تم تسجيل دفعة {services.format_money(payment.amount)} للطالب {payment.student.name}",
        )
    else:
        messages.error(request, _form_errors(form))
    return redirect("payments")


@require_POST
@guarded
def payment_collect(request):
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    group = None
    group_id = request.POST.get("group_id") or ""
    if str(group_id).strip():
        group = get_object_or_404(Group, pk=group_id)
    key = services.month_key(request.POST.get("month") or None)
    amount = request.POST.get("amount") or None
    try:
        _subscription, payment = services.collect_month(student, key=key, amount=amount, group=group)
    except ValueError as exc:
        # the figure was not the subject's price, or not a figure at all
        messages.error(request, str(exc))
        return redirect(request.POST.get("next") or "payments")
    subject = f" ({group.name})" if group else ""
    messages.success(
        request,
        f"تم تحصيل اشتراك {services.month_label(key)}{subject} من {student.name}: {services.format_money(payment.amount)}",
    )
    return redirect(request.POST.get("next") or "payments")


@require_POST
@guarded
def payment_delete(request, pk):
    from django.db import transaction

    from payment import services as payment_services

    payment = get_object_or_404(Payment.objects.select_related("subscription", "student"), pk=pk)
    student = payment.student
    subscription = payment.subscription
    with transaction.atomic():
        payment.delete()
        # The money is gone, so the month it paid for cannot stay "paid".
        if subscription is not None:
            subscription.delete()
        payment_services.recompute_paid_through(student)
    messages.success(request, "تم حذف الدفعة، والشهر رجع غير مدفوع")
    return redirect("payments")
