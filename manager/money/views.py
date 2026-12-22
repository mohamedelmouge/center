from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from money.models.expense import Expense
from money.models.revenue import Revenue
from center.views import _form_errors
from money.forms import ExpenseForm
from money.forms import RevenueForm

def money_page(request):
    key = services.month_key()
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    today_money = services.day_revenue()
    context = {
        "revenue": revenue,
        "expenses": expenses,
        "net": revenue["total"] - expenses["total"],
        "expense_form": ExpenseForm(),
        "revenue_form": RevenueForm(),
        "month_key": key,
        "month_label": services.month_label(key),
        "today_money": today_money,
    }
    return render(request, "manager/money/money.html", context)


@require_POST
@guarded
def expense_add(request):
    form = ExpenseForm(request.POST)
    if form.is_valid():
        expense = form.save()
        messages.success(request, f"تم تسجيل مصروف {expense.title}: {services.format_money(expense.amount)}")
    else:
        messages.error(request, _form_errors(form))
    return redirect("money")


@require_POST
@guarded
def revenue_add(request):
    form = RevenueForm(request.POST)
    if form.is_valid():
        revenue = form.save()
        messages.success(request, f"تم تسجيل إيراد {revenue.title}: {services.format_money(revenue.amount)}")
    else:
        messages.error(request, _form_errors(form))
    return redirect("money")


@require_POST
@guarded
def expense_delete(request, pk):
    get_object_or_404(Expense, pk=pk).delete()
    messages.success(request, "تم حذف المصروف")
    return redirect("money")


@require_POST
@guarded
def revenue_delete(request, pk):
    get_object_or_404(Revenue, pk=pk).delete()
    messages.success(request, "تم حذف الإيراد")
    return redirect("money")
