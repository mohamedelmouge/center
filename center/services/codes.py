from center.models.center import Center
from groupe.models.group import Group
from student.models.enrollment import Enrollment
from student.models.student import Student
from center.services.dates import month_after
from center.services.dates import month_key
from center.services.dates import month_label
from groupe.services import is_enrolled
from payment.services import fee_for
from payment.services import month_paid
from payment.services import owed_month

def next_student_code(using=None):
    """Next free numeric code, starting from the center's configured first code.

    ``using`` names a center's own file when this runs for one center rather than
    for the database this process happens to be on.
    """
    if using:
        center = Center.objects.using(using).first()
        start = (center.code_start if center is not None else 1) or 1
    else:
        start = Center.get().code_start or 1
    highest = start - 1
    for code in Student.objects.using(using).values_list("code", flat=True):
        try:
            highest = max(highest, int(str(code).strip()))
        except (TypeError, ValueError):
            continue
    return str(highest + 1)


CARD_SEPARATOR = "#"


def split_card(raw_code):
    """``1001#G3`` -> (``1001``, ``G3``); a plain card -> (``1001``, ``""``)."""
    text = "".join(
        ch for ch in str(raw_code or "").strip() if ch.isalnum() or ch == CARD_SEPARATOR
    )
    if CARD_SEPARATOR in text:
        student_code, _sep, group_code = text.partition(CARD_SEPARATOR)
        return student_code, group_code
    return text, ""


def card_code(student, group):
    """The barcode text for one student in one subject."""
    return f"{student.code}{CARD_SEPARATOR}{group.code}"


def resolve_card(raw_code):
    """Who a scanned card belongs to: ``(student, group, problem)``.

    One place decides what a card means, so the attendance scanner and the
    payment screen can never disagree about it. ``problem`` is a dict with a
    ``status`` the screens already know how to show, or None when the card is
    good.
    """
    student_code, group_code = split_card(raw_code)
    if not student_code:
        return None, None, {"status": "empty"}
    student = Student.objects.select_related("group").filter(code__iexact=student_code).first()
    if student is None:
        return None, None, {"status": "unknown", "code": student_code}
    if group_code:
        group = Group.objects.filter(code__iexact=group_code).first()
        if group is None:
            return student, None, {"status": "unknown_group", "code": group_code, "student": student}
        if not is_enrolled(student, group):
            return student, group, {
                "status": "not_enrolled",
                "student": student,
                "group": group,
                "enrolled": [
                    row.group
                    for row in Enrollment.objects.filter(student=student, active=True).select_related("group")
                ],
            }
        return student, group, None
    group = student.group
    if group is None:
        return student, None, {"status": "no_group", "student": student}
    return student, group, None


def card_lookup(raw_code, key=None):
    """Read a card without recording anything.

    The payment screen scans a student's card and needs to know who he is, what
    subject the card names and which month he still owes; attendance has its own
    path (``scan_student``) that writes.
    """
    student, group, problem = resolve_card(raw_code)
    if problem is not None:
        return problem

    current = month_key(key)
    owed = owed_month(student, current)
    months = []
    for key_row in (owed, current, month_after(current)):
        if key_row in [row["key"] for row in months]:
            continue
        months.append(
            {
                "key": key_row,
                "label": month_label(key_row),
                "paid": bool(month_paid(student, key=key_row, group=group)),
            }
        )
    return {
        "status": "ok",
        "student": student,
        "group": group,
        "month": owed,
        "months": months,
        "fee": fee_for(student, group),
        "paid": month_paid(student, key=owed, group=group),
    }


def next_group_code():
    """A short unused code for a new group: G1, G2, ... It goes inside the card code."""
    taken = set(Group.objects.values_list("code", flat=True))
    number = 1
    while f"G{number}" in taken:
        number += 1
    return f"G{number}"
