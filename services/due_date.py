"""Resolve a due date written without a year ("11/30(월) 22:00").

Gemini copies the deadline text as written; this module picks the year with
plain date arithmetic so the result is predictable and testable:

* a full date with a year is used as is;
* without a year, the date in the current year is used unless it is more than
  60 days in the past, in which case next year is used;
* a written weekday must match. If it does not, this year or next year is
  used when its calendar puts that weekday on the date; if neither does, the
  deadline is left blank for the user to fill in;
* several different dates, or a relative date ("다음 주 금요일"), stay blank.
"""
import re
from datetime import date, timedelta

WEEKDAYS = "월화수목금토일"
_FULL = re.compile(r"(\d{4})\s*[.\-/년]\s*(\d{1,2})\s*[.\-/월]\s*(\d{1,2})")
_MONTH_DAY = re.compile(r"(?<![\d.])(\d{1,2})\s*(?:월\s*(\d{1,2})\s*일|[/.]\s*(\d{1,2})(?![\d.]))")
_WEEKDAY = re.compile(r"[(（]\s*([월화수목금토일])(?:요일)?\s*[)）]|([월화수목금토일])요일")
PAST_GRACE = timedelta(days=60)


def _valid(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return None


def resolve_due_text(text, today=None):
    """Return (YYYY-MM-DD or "", note). The note says what was assumed."""
    if not isinstance(text, str) or not text.strip():
        return "", ""
    today = today or date.today()
    text = text.strip()[:100]

    full = {(int(y), int(m), int(d)) for y, m, d in _FULL.findall(text)}
    if full:
        if len(full) != 1:
            return "", ""
        found = _valid(*full.pop())
        return (found.isoformat(), "") if found else ("", "")

    pairs = {(int(m), int(d1 or d2)) for m, d1, d2 in _MONTH_DAY.findall(text)}
    if len(pairs) != 1:
        return "", ""
    month, day = pairs.pop()
    weekdays = {a or b for a, b in _WEEKDAY.findall(text)}
    if len(weekdays) > 1:
        return "", ""
    weekday = WEEKDAYS.index(weekdays.pop()) if weekdays else None

    default_year = today.year
    first = _valid(default_year, month, day) or _valid(default_year + 1, month, day)
    if first is None:
        return "", ""
    if first < today - PAST_GRACE:
        default_year += 1
    chosen = _valid(default_year, month, day)
    if weekday is not None and (chosen is None or chosen.weekday() != weekday):
        options = [c for c in (_valid(y, month, day) for y in (today.year, today.year + 1))
                   if c is not None and c.weekday() == weekday and c >= today - PAST_GRACE]
        if not options:
            return "", ""
        chosen = min(options, key=lambda c: abs((c - today).days))
    if chosen is None:
        return "", ""
    return chosen.isoformat(), f"공지에 연도가 없어 {chosen.year}년으로 계산했어요. 맞는지 확인해 주세요."
