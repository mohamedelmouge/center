"""Money screens from the manager app: the month's numbers, expenses and revenue."""
from decimal import Decimal
from decimal import InvalidOperation

from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from center import services
from manager.app.base import _body
from manager.app.base import api_manager
from money.models.expense import Expense
from money.models.revenue import Revenue


def _amount(body):
    try:
        value = Decimal(str(body.get("amount") or "0"))
    except (InvalidOperation, TypeError):
        return None
    return value if value >= 0 else None


@require_safe
@api_manager
def money(request):
    key = services.month_key()
    revenue = services.revenue_of(key)
    expenses = services.expenses_of(key)
    return _json(
        {
            "month": key,
            "month_label": services.month_label(key),
            "revenue": {
                "total": str(revenue["total"]),
                "payments": str(revenue["payments_total"]),
                "extra": str(revenue["extra_total"]),
            },
            "expenses": {
                "total": str(expenses["total"]),
            },
            "net": str(revenue["total"] - expenses["total"]),
            "today": {k: str(v) if not isinstance(v, (int, float, str)) else v for k, v in services.day_revenue().items()},
            "expense_rows": [
                {"id": row.pk, "title": row.title, "amount": str(row.amount), "date": row.date.isoformat()}
                for row in Expense.objects.order_by("-date", "-id")[:50]
            ],
            "revenue_rows": [
                {"id": row.pk, "title": row.title, "amount": str(row.amount), "date": row.date.isoformat()}
                for row in Revenue.objects.order_by("-date", "-id")[:50]
            ],
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def expense_add(request):
    body = _body(request) or {}
    title = str(body.get("title") or "").strip()
    amount = _amount(body)
    if not title or amount is None:
        return _error("اكتب اسم المصروف والمبلغ.", 400, "missing")
    from center import services

    row = Expense.objects.create(title=title[:120], amount=amount, date=services.today())
    return _json({"expense": {"id": row.pk, "title": row.title, "amount": str(row.amount)}})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def revenue_add(request):
    body = _body(request) or {}
    title = str(body.get("title") or "").strip()
    amount = _amount(body)
    if not title or amount is None:
        return _error("اكتب اسم الإيراد والمبلغ.", 400, "missing")
    from center import services as _services

    row = Revenue.objects.create(title=title[:120], amount=amount, date=_services.today())
    return _json({"revenue": {"id": row.pk, "title": row.title, "amount": str(row.amount)}})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def expense_delete(request):
    body = _body(request) or {}
    deleted, _detail = Expense.objects.filter(pk=body.get("id")).delete()
    if not deleted:
        return _error("المصروف مش موجود.", 404, "not_found")
    return _json({"deleted": deleted})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def revenue_delete(request):
    body = _body(request) or {}
    deleted, _detail = Revenue.objects.filter(pk=body.get("id")).delete()
    if not deleted:
        return _error("الإيراد مش موجود.", 404, "not_found")
    return _json({"deleted": deleted})
