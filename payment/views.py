from django.shortcuts import render

# Create your views here.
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
    return render(request, "center/payments.html", context)


@require_POST
@guarded
def payment_add(request):
    form = PaymentForm(request.POST)
    if form.is_valid():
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
    _subscription, payment = services.collect_month(student, key=key, amount=amount, group=group)
    subject = f" ({group.name})" if group else ""
    messages.success(
        request,
        f"تم تحصيل اشتراك {services.month_label(key)}{subject} من {student.name}: {services.format_money(payment.amount)}",
    )
    return redirect(request.POST.get("next") or "payments")


@require_POST
@guarded
def payment_delete(request, pk):
    payment = get_object_or_404(Payment, pk=pk)
    payment.delete()
    messages.success(request, "تم حذف الدفعة")
    return redirect("payments")
