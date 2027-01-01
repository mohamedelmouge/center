"""One reading of a money figure, wherever it comes in: a form, a phone, a screen.

The screens carry ``min=0`` on their number inputs for the browser, but a
browser is not a check: a posted ``-10`` used to reach the row and take the
day's totals down. Every path that turns a typed figure into money goes through
``amount_from`` so there is one answer and one set of words for a bad number.
"""
from decimal import Decimal
from decimal import InvalidOperation

from center.services.format import ZERO

# A center does not take ten million pounds in one row; this is the same ceiling
# the phone already used.
MAX_AMOUNT = Decimal("9999999")


def amount_from(raw, label="المبلغ", default=None):
    """A money figure as a Decimal, or ValueError carrying the words to show.

    ``None`` and an empty string mean "not given": the default comes back, which
    is the subject's own price wherever the price is what decides.
    """
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return ZERO if default is None else default
    if isinstance(raw, Decimal):
        amount = raw
    else:
        try:
            amount = Decimal(str(raw).strip().replace(",", ""))
        except (InvalidOperation, ValueError):
            raise ValueError(f"{label} لازم يكون رقم")
    if amount < 0:
        raise ValueError(f"{label} مينفعش يكون أقل من صفر")
    if amount > MAX_AMOUNT:
        raise ValueError(f"{label} كبير أوي")
    return amount.quantize(Decimal("0.01"))
