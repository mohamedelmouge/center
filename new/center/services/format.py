from decimal import Decimal
from decimal import InvalidOperation
import logging

from center.models.center import Center

logger = logging.getLogger(__name__)

ZERO = Decimal("0")


def currency():
    try:
        return Center.get().currency
    except Exception:  # pragma: no cover - only if the table is missing
        logger.exception("could not read the center currency")
        return ""


def format_money(value, unit=None):
    try:
        amount = Decimal(str(value if value is not None else 0))
    except (InvalidOperation, ValueError):
        amount = ZERO
    if amount == amount.to_integral_value():
        text = f"{amount:,.0f}"
    else:
        text = f"{amount:,.2f}"
    unit = currency() if unit is None else unit
    return f"{text} {unit}".strip()


def _round1(value):
    """One decimal, rounded half up: 9.25 hours is 9.3, not 9.2."""
    return int(float(value) * 10 + 0.5) / 10.0


def _num(value):
    text = ("%.1f" % _round1(value)).rstrip("0").rstrip(".")
    return text or "0"
