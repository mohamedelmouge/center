from django.db import IntegrityError
from django.db import transaction
from django.db.models import Count
from django.db.models import Exists
from django.db.models import OuterRef
from django.db.models import Q
from django.db.models import Sum

from attendance.models.attendance import Attendance
from payment.models.payment import Payment
from payment.models.subscription import Subscription
from student.models.enrollment import Enrollment
from center.services.dates import month_after
from center.services.dates import month_bounds
from center.services.dates import month_key
from center.services.dates import month_label
from center.services.dates import today
from center.services.format import ZERO
from center.services.format import format_money
from center.services.money import amount_from

def attended_this_month(student, key=None, group=None):
    first, last = month_bounds(key)
    rows = Attendance.objects.filter(student=student, date__gte=first, date__lte=last)
    if group is not None:
        rows = rows.filter(group=group)
    return rows.count()


def sessions_per_month(student, group=None):
    """The lessons of one month in one subject (his main subject by default)."""
    group = group if group is not None else student.group
    return group.sessions_per_month if group else 0


def remaining_sessions(student, key=None, group=None):
    # The allowance is the subject's, so the count has to be the subject's too:
    # a student in two subjects used to lose the other subject's lessons here.
    group = group if group is not None else student.group
    per = sessions_per_month(student, group)
    return max(0, per - attended_this_month(student, key, group))


def fee_for(student, group=None):
    """What one month of one subject costs.

    One price per subject, from the subject's own settings - the student row
    used to carry a copy of it, which meant the same month could cost two
    different things depending on which screen asked.
    """
    group = group if group is not None else student.group
    if group is not None and group.monthly_fee:
        return group.monthly_fee
    return ZERO


def paid_pairs(students, key=None):
    """What is already paid this month for a list of students, in one query.

    {student id: {subject id or None}} - a None subject is a row recorded
    before subscriptions were split per subject.
    """
    key = month_key(key)
    paid = {}
    rows = Subscription.objects.filter(student__in=students, month=key).values_list(
        "student_id", "group_id"
    )
    for student_id, group_id in rows:
        paid.setdefault(student_id, set()).add(group_id)
    return paid


def paid_in(paid, student, group=None):
    """Whether ``paid_pairs`` says this month of this subject is paid.

    One month, one subject: a student in two subjects can have paid one of them
    and not the other. Without a subject any paid row answers for the month,
    and a row recorded before subscriptions were split counts for his main one.
    """
    rows = paid.get(student.pk)
    if not rows:
        return False
    if group is None:
        return True
    return group.pk in rows or (student.group_id == group.pk and None in rows)


def month_paid(student, key=None, group=None):
    """Whether this month of this subject is paid (see ``paid_in``)."""
    return paid_in(paid_pairs([student], key), student, group)


def paid_summary(student, key=None):
    """The month for the student as a whole: every subject paid, or not.

    A student in two subjects can have paid one of them. The overall answer is
    "paid" only when every subject is paid, so his own screen cannot show
    «مدفوع» while a subject of his is still owed; the counts come with it so the
    screen can say how far he is.
    """
    key = month_key(key)
    paid = paid_pairs([student], key)
    groups = student.groups_list()
    values = [paid_in(paid, student, group) for group in groups]
    return {
        "paid": all(values) if values else True,
        "paid_count": sum(1 for value in values if value),
        "total": len(values),
    }


def attended_counts(students, key=None, group=None):
    """Attendance this month for a list of students, in one query."""
    first, last = month_bounds(key)
    rows = Attendance.objects.filter(
        student__in=students, date__gte=first, date__lte=last
    )
    if group is not None:
        rows = rows.filter(group=group)
    rows = rows.values("student_id").annotate(total=Count("id"))
    return {row["student_id"]: row["total"] for row in rows}


def attended_counts_by_group(students, key=None):
    """Attendance this month per student per subject, in one query.

    The allowance belongs to a subject, so the count that is taken off it has to
    be the same subject's lessons. Counting a student's whole month and taking
    it off one subject's allowance is what made a two-subject student look short
    of lessons in both.
    """
    first, last = month_bounds(key)
    rows = (
        Attendance.objects.filter(student__in=students, date__gte=first, date__lte=last)
        .values("student_id", "group_id")
        .annotate(total=Count("id"))
    )
    return {(row["student_id"], row["group_id"]): row["total"] for row in rows}


def monthly_fee(student, group=None):
    """What one subject's month costs this student (see ``fee_for``)."""
    return fee_for(student, group)


def unpaid_rows(key=None):
    """One row per subject a monthly student has not paid for this month."""
    key = month_key(key)
    paid = set(
        Subscription.objects.filter(month=key, group__isnull=False).values_list(
            "student_id", "group_id"
        )
    )
    rows = []
    enrollments = (
        Enrollment.objects.filter(active=True, student__active=True)
        .select_related("student", "student__group__subject", "group__subject")
        .order_by("student__name", "group__subject__name")
    )
    for enrollment in enrollments:
        if (enrollment.student_id, enrollment.group_id) in paid:
            continue
        rows.append(
            {
                "student": enrollment.student,
                "group": enrollment.group,
                "due": enrollment.due,
                "paid_through": enrollment.student.paid_through,
            }
        )
    return rows


def unpaid_count(key=None):
    """How many subject-months are still unpaid, counted in the database.

    The same question ``unpaid_rows`` answers, without building every row: a
    dashboard number should not read the whole center.
    """
    key = month_key(key)
    paid = Subscription.objects.filter(
        month=key,
        student=OuterRef("student_id"),
        group=OuterRef("group_id"),
        group__isnull=False,
    )
    return (
        Enrollment.objects.filter(active=True, student__active=True)
        .annotate(is_paid=Exists(paid))
        .filter(is_paid=False)
        .count()
    )


def owed_month(student, key=None):
    """The month a student still owes on: the one after what he has paid up to.

    ``paid_through`` is written by ``collect_month`` every time a month is
    collected, so the next month he owes is the one right after it. With no
    history the answer is the current month.
    """
    key = month_key(key)
    paid_through = (student.paid_through or "").strip()
    if len(paid_through) == 7 and paid_through < key:
        candidate = month_after(paid_through)
        return candidate if candidate <= key else key
    return key


def collect_month(student, key=None, amount=None, when=None, group=None, allow_less=False):
    """Record one month of one subject: a Subscription row plus the payment.

    Each subject is paid on its own, so the row is (student, subject, month); a
    month collected twice is the same row, not two months of credit. The amount
    actually collected is what the row carries, which is what the reports read.

    Collecting is the screen saying "this month is settled", so the figure has to
    be the subject's price: a smaller one used to leave a row that reads as fully
    paid while part of the money is missing, and there is no part-paid state to
    show it. A smaller sum that was really taken is recorded as an «أخرى» payment
    instead. ``allow_less`` is for the screen that records money already in the
    drawer, where the figure is what the manager actually took.
    """
    key = month_key(key)
    when = when or today()
    group = group if group is not None else student.group
    price = fee_for(student, group)
    amount = amount_from(amount, default=price)
    if not allow_less and amount < price:
        where = f" {group.name}" if group is not None else ""
        raise ValueError(
            f"اشتراك{where} {format_money(price)} — المبلغ أقل من الاشتراك."
            " لو خدت أقل، سجّله كدفعة «أخرى» والشهر يفضل غير مدفوع."
        )
    # Two counters collecting the same month at the same moment must not leave
    # two payments behind: the row is read and written inside one transaction,
    # and the unique constraints on both tables are what decides the race.
    with transaction.atomic():
        subscription = _subscription_row(student, group, key, amount, when)
        payment = _payment_row(subscription, student, key, amount, when)
        if not student.paid_through or student.paid_through < key:
            student.paid_through = key
            student.save(update_fields=["paid_through"])
    return subscription, payment


def _subscription_row(student, group, key, amount, when):
    """The (student, subject, month) row, written once even under a race."""
    try:
        with transaction.atomic():
            subscription, _created = Subscription.objects.get_or_create(
                student=student,
                group=group,
                month=key,
                defaults={
                    "amount": amount or ZERO,
                    "paid_on": when,
                    "sessions_allowed": sessions_per_month(student, group) or 8,
                },
            )
    except IntegrityError:
        # the other collection wrote it between our read and our write
        subscription = Subscription.objects.filter(student=student, group=group, month=key).first()
        if subscription is None:
            raise
    subscription.amount = amount or ZERO
    subscription.paid_on = when
    subscription.save(update_fields=["amount", "paid_on"])
    return subscription


def _payment_row(subscription, student, key, amount, when):
    """The payment for that month: one row, corrected instead of doubled."""
    subject = f" — {subscription.group.name}" if subscription.group_id else ""
    note = f"اشتراك شهر {month_label(key)}{subject}"
    payment = Payment.objects.filter(subscription=subscription).first()
    if payment is None:
        # a month collected before payments were linked to their subscription
        payment = Payment.objects.filter(
            subscription__isnull=True,
            student=student,
            kind=Payment.KIND_MONTH,
            note=note,
        ).first()
    if payment is None:
        try:
            with transaction.atomic():
                return Payment.objects.create(
                    student=student,
                    date=when,
                    amount=amount or ZERO,
                    kind=Payment.KIND_MONTH,
                    note=note,
                    subscription=subscription,
                )
        except IntegrityError:
            # the other collection wrote the payment first; its row is the row
            payment = Payment.objects.filter(subscription=subscription).first()
            if payment is None:
                raise
    payment.student = student
    payment.date = when
    payment.amount = amount or ZERO
    payment.note = note
    payment.subscription = subscription
    payment.save(update_fields=["student", "date", "amount", "note", "subscription"])
    return payment


def recompute_paid_through(student):
    """Set ``paid_through`` from the subscriptions that are still there."""
    last = (
        Subscription.objects.filter(student=student).order_by("-month").values_list("month", flat=True).first()
    )
    student.paid_through = last or ""
    student.save(update_fields=["paid_through"])
    return student.paid_through


def student_paid_total(student):
    return Payment.objects.filter(student=student).aggregate(s=Sum("amount"))["s"] or ZERO


def student_payments_by_month(student, limit=12):
    buckets = {}
    for payment in Payment.objects.filter(student=student).order_by("-date", "-id"):
        key = payment.date.strftime("%Y-%m")
        bucket = buckets.setdefault(key, {"key": key, "total": ZERO, "count": 0})
        bucket["total"] += payment.amount or ZERO
        bucket["count"] += 1
    return list(buckets.values())[:limit]
