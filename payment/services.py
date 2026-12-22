from django.db.models import Q
from django.db.models import Sum

from attendance.models.attendance import Attendance
from payment.models.payment import Payment
from payment.models.subscription import Subscription
from student.models.enrollment import Enrollment
from student.models.student import Student
from center.services.dates import month_after
from center.services.dates import month_bounds
from center.services.dates import month_key
from center.services.dates import month_label
from center.services.dates import today
from center.services.format import ZERO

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
    per = sessions_per_month(student, group)
    return max(0, per - attended_this_month(student, key, group))


def fee_for(student, group=None):
    """What one month of one subject costs this student.

    His own amount for that subject comes first (it is what the family agreed),
    then the subject's price from its settings, then his own amount on the
    student row, which is where the price used to live.
    """
    group = group if group is not None else student.group
    if group is not None:
        enrollment = Enrollment.objects.filter(student=student, group=group).first()
        if enrollment is not None and enrollment.fee is not None:
            return enrollment.fee
        if group.monthly_fee:
            return group.monthly_fee
    return student.monthly_fee or ZERO


def month_paid(student, key=None, group=None):
    """True/False for monthly payers, None for per-session students.

    One month, one subject: a student in two subjects can have paid one of them
    and not the other. Without a subject the answer is about his main one, and
    a row recorded before subscriptions were split counts for it.
    """
    if student.pay_type != Student.PAY_MONTH:
        return None
    key = month_key(key)
    rows = Subscription.objects.filter(student=student, month=key)
    if group is not None:
        match = Q(group=group)
        if student.group_id and group.pk == student.group_id:
            match |= Q(group__isnull=True)
        rows = rows.filter(match)
    return rows.exists()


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
        Enrollment.objects.filter(active=True, student__active=True, student__pay_type=Student.PAY_MONTH)
        .select_related("student", "group")
        .order_by("student__name", "group__name")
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
    return len(unpaid_rows(key))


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


def collect_month(student, key=None, amount=None, when=None, group=None):
    """Record one month of one subject: a Subscription row plus the payment.

    Each subject is paid on its own, so the row is (student, subject, month); a
    month collected twice is the same row, not two months of credit. The amount
    actually collected is what the row carries, which is what the reports read.
    """
    key = month_key(key)
    when = when or today()
    group = group if group is not None else student.group
    if amount in (None, ""):
        # the subject's price in its settings is the default; a student can
        # carry his own amount, and what was collected is the row's amount
        amount = fee_for(student, group)
    subscription, created = Subscription.objects.get_or_create(
        student=student,
        group=group,
        month=key,
        defaults={
            "amount": amount or ZERO,
            "paid_on": when,
            "sessions_allowed": sessions_per_month(student, group) or 8,
        },
    )
    if not created:
        subscription.amount = amount or ZERO
        subscription.paid_on = when
        subscription.save(update_fields=["amount", "paid_on"])
    subject = f" — {group.name}" if group is not None else ""
    payment = Payment.objects.create(
        student=student,
        date=when,
        amount=amount or ZERO,
        kind=Payment.KIND_MONTH,
        note=f"اشتراك شهر {month_label(key)}{subject}",
    )
    if not student.paid_through or student.paid_through < key:
        student.paid_through = key
        student.save(update_fields=["paid_through"])
    return subscription, payment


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
