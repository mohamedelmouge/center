from django.db.models import Sum
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import money_payload as _money
from center import services
from groupe.models.group import Group
from payment.models.payment import Payment
from student.models.student import Student
from manager.app.base import MAX_LIST
from manager.app.base import MONTH_RE
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import _group_in_scope
from manager.app.base import _invalid
from manager.app.base import _parse_date
from manager.app.base import _parse_money
from manager.app.base import _student_in_scope
from manager.app.base import api_manager
from manager.app.payload import _attended_counts
from manager.app.payload import _day_payload
from manager.app.payload import _group_payload
from manager.app.payload import _month_payload
from manager.app.payload import _payment_row
from manager.app.payload import _student_row
from manager.app.payload import _unpaid_row

@require_safe
@api_manager
def payments(request):
    key = services.month_key(request.GET.get("month") or None)
    first, last = services.month_bounds(key)
    month_rows = (
        Payment.objects.select_related("student")
        .filter(date__gte=first, date__lte=last)
        .order_by("-date", "-id")[:MAX_LIST]
    )
    unpaid_rows = services.unpaid_rows(key)
    unpaid_students = [row["student"] for row in unpaid_rows]
    attended = _attended_counts(unpaid_students, key)
    collected = (
        Payment.objects.filter(date__gte=first, date__lte=last).aggregate(s=Sum("amount"))["s"]
        or services.ZERO
    )
    expenses = services.expenses_of(key)["total"]
    return _json(
        {
            "center": _center_payload(),
            "month": _month_payload(key),
            "today": _day_payload(),
            "collected": _money(collected),
            "expenses": _money(expenses),
            "net": _money(collected - expenses),
            "unpaid_count": len(unpaid_rows),
            "unpaid": [
                _unpaid_row(row, key, attended.get((row["student"].pk, row["group"].pk), 0))
                for row in unpaid_rows[:MAX_LIST]
            ],
            "rows": [_payment_row(payment) for payment in month_rows],
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def payment_collect(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    student = Student.objects.filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "not_found")
    if not _student_in_scope(request, student):
        return _error("الطالب ده مش على فصول الحساب ده.", 403, "assistant_scope")

    key = str(body.get("month") or "").strip() or services.month_key()
    if not MONTH_RE.match(key):
        return _invalid("الشهر لازم يكون بالشكل 2026-12")

    group = student.group
    raw_group = body.get("group_id", None)
    named = raw_group not in (None, "", 0, "0")
    if named:
        group = Group.objects.filter(pk=raw_group).first()
        if group is None:
            return _invalid("المادة مش موجودة")

    assistant = _assistant(request)
    # The subject that is actually charged - named by the phone, or taken from
    # the student when the phone left it out - has to be one this account may
    # work on, and one the student really sits in. The default is checked too:
    # a student who sits in an assistant's class and in another one would
    # otherwise have his payment land on the other class, at that class's price,
    # just because the phone did not name a subject.
    if named or (assistant is not None and assistant.group_ids()):
        from groupe.services import is_enrolled

        if not _group_in_scope(request, group):
            return _error("المادة دي مش من فصول الحساب ده.", 403, "assistant_scope")
        if not is_enrolled(student, group):
            return _invalid("الطالب مش متسجل في المادة دي.")

    if assistant is not None:
        # The counter takes the subject's own price. The amount is not his to
        # choose: a typed figure could mark a month paid for one pound.
        amount = services.fee_for(student, group)
    else:
        try:
            amount = _parse_money(body, "amount", "المبلغ", services.fee_for(student, group))
        except ValueError as exc:
            return _invalid(str(exc))

    try:
        _subscription, payment = services.collect_month(student, key=key, amount=amount, group=group)
    except ValueError as exc:
        # the figure was not the subject's price, or not a figure at all
        return _invalid(str(exc))
    return _json(
        {
            "ok": True,
            "message": (
                f"تم تحصيل اشتراك {services.month_label(key)}"
                + (f" — {group.name}" if group is not None else "")
                + f" من {student.name}"
                + ("" if assistant is not None else f": {services.format_money(payment.amount)}")
            ),
            "payment": _payment_row(payment),
            "student": _student_row(student),
            "today": _day_payload(),
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def payment_add(request):
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    student = Student.objects.filter(pk=body.get("student_id") or 0).first()
    if student is None:
        return _error("الطالب مش موجود.", 404, "not_found")

    raw_kind = str(body.get("kind") or Payment.KIND_CODES[Payment.KIND_OTHER]).strip()
    kind = Payment.KIND_NUMBERS.get(raw_kind, int(raw_kind) if raw_kind.isdigit() else None)
    if kind not in dict(Payment.KIND_CHOICES):
        return _invalid("نوع الدفعة غير صحيح")
    try:
        amount = _parse_money(body, "amount", "المبلغ")
        when = _parse_date(body, "date", "التاريخ")
    except ValueError as exc:
        return _invalid(str(exc))
    if amount <= 0:
        return _invalid("اكتب مبلغ أكبر من صفر")

    if kind == Payment.KIND_MONTH:
        # A monthly payment is a month settled: it leaves the subscription
        # behind it, or the student stays on the unpaid list for a month the
        # center has the money for. The figure is what was actually taken.
        try:
            _subscription, payment = services.collect_month(
                student,
                key=services.month_key(when.strftime("%Y-%m")),
                amount=amount,
                group=student.group,
                allow_less=True,
            )
        except ValueError as exc:
            return _invalid(str(exc))
        return _json(
            {
                "ok": True,
                "message": (
                    f"تم تسجيل اشتراك {services.month_label(services.month_key(when.strftime('%Y-%m')))}"
                    f" للطالب {student.name}: {services.format_money(payment.amount)}"
                ),
                "payment": _payment_row(payment),
                "student": _student_row(student),
                "today": _day_payload(),
            },
            status=201,
        )
    payment = Payment.objects.create(
        student=student,
        date=when,
        amount=amount,
        kind=kind,
        note=str(body.get("note") or "").strip()[:200],
    )
    return _json(
        {
            "ok": True,
            "message": (
                f"تم تسجيل دفعة {services.format_money(payment.amount)} للطالب {student.name}"
            ),
            "payment": _payment_row(payment),
            "student": _student_row(student),
            "today": _day_payload(),
        },
        status=201,
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def payment_scan(request):
    """A card scanned to collect a subscription: who it is and what he owes.

    Nothing is written here; the payment itself goes through the same collect
    call the rest of the app uses, so the row, the subscription and today's
    revenue are the same as a payment recorded by hand.
    """
    body = _body(request)
    if body is None:
        return _error("طلب غير صالح.", 400, "bad_json")
    result = services.card_lookup(str(body.get("code") or ""))
    status = result["status"]
    if status == "empty":
        return _json({"status": status, "message": "امسح كارت الطالب الأول"}, status=400)
    if status == "unknown":
        return _json({"status": status, "message": f"كود غير موجود: {result['code']}"}, status=404)
    if status == "unknown_group":
        return _json(
            {"status": status, "message": f"كود المجموعة غير موجود: {result['code']}"}, status=404
        )
    if status == "no_group":
        return _json(
            {"status": status, "message": f"{result['student'].name} مش متسجل في مجموعة."},
            status=400,
        )
    if status == "not_enrolled":
        return _json(
            {
                "status": status,
                "message": f"{result['student'].name} مش مسجل في {result['group'].name}.",
                "student": _student_row(result["student"]),
                "group": _group_payload(result["group"]),
                "enrolled": [group.name for group in result.get("enrolled") or []],
            },
            status=409,
        )

    student = result["student"]
    group = result["group"]
    if not _group_in_scope(request, group):
        return _error("الكارت ده على فصل مش من فصول الحساب ده.", 403, "assistant_scope")
    return _json(
        {
            "status": "ok",
            "student": _student_row(student),
            "group": _group_payload(group),
            "group_id": group.pk if group else None,
            "month": _month_payload(result["month"]),
            "months": result["months"],
            "fee": _money(result["fee"]),
            "paid": result["paid"],
            "today": _day_payload(),
        }
    )
