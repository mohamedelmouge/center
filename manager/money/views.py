from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from money.models.category import Category
from money.models.expense import Expense
from money.models.revenue import Revenue
from center.views import _form_errors
from money.forms import ExpenseForm
from money.forms import RevenueForm

def _categories():
    """The two lists the money screen offers: what goes out, what comes in."""
    rows = list(Category.objects.all())
    return {
        "expense": [row for row in rows if row.kind == Category.KIND_EXPENSE],
        "revenue": [row for row in rows if row.kind == Category.KIND_REVENUE],
    }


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
        "categories": _categories(),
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


@require_POST
@guarded
def category_save(request):
    """Add a category, or rename one, from the money screen itself."""
    kind = (
        Category.KIND_REVENUE
        if request.POST.get("kind") == "revenue"
        else Category.KIND_EXPENSE
    )
    name = str(request.POST.get("name") or "").strip()
    if not name:
        messages.error(request, "اكتب اسم التصنيف.")
        return redirect("money")
    if len(name) > 60:
        messages.error(request, "اسم التصنيف أطول من 60 حرف.")
        return redirect("money")
    raw_id = str(request.POST.get("category_id") or "").strip()
    row = Category.objects.filter(pk=int(raw_id)).first() if raw_id.isdigit() else None
    if row is None:
        if Category.objects.filter(kind=kind, name=name).exists():
            messages.info(request, f"التصنيف {name} موجود بالفعل.")
        else:
            Category.objects.create(kind=kind, name=name)
            messages.success(request, f"تم إضافة التصنيف {name}")
        return redirect("money")
    if Category.objects.filter(kind=row.kind, name=name).exclude(pk=row.pk).exists():
        messages.error(request, f"فيه تصنيف تاني اسمه {name}.")
        return redirect("money")
    old = row.name
    row.name = name
    row.save(update_fields=["name"])
    messages.success(request, f"تم تعديل التصنيف {old} إلى {name}")
    return redirect("money")


@require_POST
@guarded
def category_delete(request, pk):
    """Drop a category; the rows that used it keep their money and lose the label."""
    row = get_object_or_404(Category, pk=pk)
    name = row.name
    row.delete()
    messages.success(request, f"تم حذف التصنيف {name}")
    return redirect("money")
