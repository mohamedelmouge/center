"""The documents a center actually hands over: a receipt, a statement, a card.

Each one is drawn on the printer's own page size with the tenant's colours and
logo, from the same numbers the screens show. Nothing is computed here: the
amounts come from the payment and subscription rows.
"""
from __future__ import annotations

from reportlab.graphics.barcode import code128
from reportlab.lib.units import mm

from center import services
from printing import pdf


def _money(value):
    try:
        return "%s ج.م" % ("{:,.2f}".format(float(value)).rstrip("0").rstrip("."))
    except (TypeError, ValueError):
        return str(value or "")


def receipt(payment):
    """A small receipt for one payment, on the roll printer."""
    student = payment.student
    return pdf.document(
        "إيصال دفع",
        [
            "الطالب: %s" % student.name,
            "الكود: %s" % student.code,
            "المادة: %s" % (payment.group.name if payment.group else student.group.name if student.group else ""),
            "المبلغ: %s" % _money(payment.amount),
            "عن شهر: %s" % (payment.month or ""),
            "التاريخ: %s" % (services.date_label(payment.date) if getattr(payment, "date", None) else ""),
        ],
        size=pdf.RECEIPT_SIZE,
        footer="شكراً ليكم",
    )


def statement(student, month_key=""):
    """An A4 statement of what one student owes and has paid, subject by subject."""
    from payment import services as payments
    from student.models.enrollment import Enrollment

    key = month_key or services.month_key()
    rows = []
    total_due = 0
    total_paid = 0
    subjects = [row.group for row in Enrollment.objects.filter(student=student, active=True).select_related("group")]
    if not subjects and student.group is not None:
        subjects = [student.group]
    for group in subjects:
        fee = float(payments.fee_for(student, group) or 0)
        paid = payments.month_paid(student, key, group)
        paid_amount = fee if paid else 0
        total_due += fee
        total_paid += paid_amount
        rows.append("%s — مستحق %s — %s" % (group.name, _money(fee), "مدفوع" if paid else "غير مدفوع"))
    rows += [
        "",
        "الإجمالي المستحق: %s" % _money(total_due),
        "الإجمالي المدفوع: %s" % _money(total_paid),
        "الباقي: %s" % _money(total_due - total_paid),
    ]
    return pdf.document("كشف حساب — %s" % (month_key or ""), ["الطالب: %s — كود %s" % (student.name, student.code)] + rows)


def card(student, group=None):
    """The student's card: one QR per subject, exactly the code the scanner reads.

    A card made for one subject carries ``<code>#<group code>``; a student with
    no subject yet carries his plain code, the same fallback the on-screen card
    uses (see ``manager/cards``).
    """
    from student.models.enrollment import Enrollment

    subject = group or student.group
    rows = list(
        Enrollment.objects.filter(student=student, active=True).select_related("group").order_by("group__name")
    )
    entries = [
        {"label": row.group.name, "code": "%s#%s" % (student.code, row.group.code)} for row in rows
    ]
    if not entries:
        entries = [{"label": subject.name if subject else "", "code": student.code}]
    return pdf.card_page(student, subject, entries)
