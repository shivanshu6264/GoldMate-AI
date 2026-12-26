"""Exact amounts, replaceable sample price feed and calendar rules."""
from datetime import date, datetime, timedelta
from calendar import monthrange
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP, ROUND_DOWN
import os
from pathlib import Path
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
PAISA = D("0.01")
UNIT = D("0.0001")
SAMPLE = "12734.41"  # INR/g, before tax. A screenshot fixture, never a live quote.


class Problem(Exception):
    def __init__(self, message, status=422):
        self.message = message
        self.status = status
        super().__init__(message)


def now():
    return datetime.now(IST).replace(microsecond=0)


def money(raw, minimum=10):
    try:
        value = D(str(raw))
        if not value.is_finite() or value < minimum or value > 100000:
            raise ValueError
        if value.as_tuple().exponent < -2:
            raise ValueError
        return value.quantize(PAISA)
    except (ValueError, InvalidOperation):
        raise Problem(f"Use INR {minimum} to 100000 with at most two decimal places.") from None


def rate():
    path = os.getenv("PRICE_FILE")
    try:
        raw = Path(path).read_text(encoding="utf8").strip() if path else SAMPLE
        value = D(raw)
        if (not value.is_finite() or not 1 <= value <= 100000 or
                value.as_tuple().exponent < -2):
            raise ValueError
        return value.quantize(PAISA)
    except (OSError, ValueError, InvalidOperation):
        raise Problem("Price unavailable. Nothing charged. Retry later.", 503) from None


def quote(amount):
    # Amount is an all-in budget. Reconcile tax as the remainder in paise.
    price = rate()
    base = (amount / D("1.03")).quantize(PAISA, rounding=ROUND_HALF_UP)
    weight = (base / price).quantize(UNIT, rounding=ROUND_DOWN)
    return dict(total_inr=str(amount), net_inr=str(base), gst_inr=str(amount - base),
                price_inr_g=str(price), grams=str(weight), simulated=True)


def month_day(year, month, day):
    return date(year, month, min(day, monthrange(year, month)[1]))


def next_due(current, frequency, anchor):
    if frequency == "daily":
        return current + timedelta(days=1)
    if frequency == "weekly":
        return current + timedelta(days=7)
    if frequency != "monthly":
        raise Problem("Choose daily, weekly or monthly.")
    return month_day(current.year + (current.month == 12), current.month % 12 + 1, anchor)


def schedule(today, frequency, start=None, day=None):
    if frequency not in ("daily", "weekly", "monthly"):
        raise Problem("Choose daily, weekly or monthly.")
    if day is not None and (frequency != "monthly" or not 1 <= day <= 31):
        raise Problem("Set a day from 1 to 31 for a monthly plan only.")
    try:
        first = date.fromisoformat(start) if start else today
    except (ValueError, TypeError):
        raise Problem("Use YYYY-MM-DD for the first payment.") from None
    if first < today or first.year > 9998:
        raise Problem(f"Choose a start on or after {today} and before year 9999.")
    if day is not None:
        candidate = month_day(first.year, first.month, day)
        first = candidate if candidate >= first else next_due(candidate, "monthly", day)
    return dict(frequency=frequency, first=str(first), anchor=day or first.day)
