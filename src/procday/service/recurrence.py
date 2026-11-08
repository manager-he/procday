from calendar import monthrange
from datetime import date, timedelta
from typing import Iterator, List, Optional

from procday.domain.recurrence import RecurrenceRule


def _add_months(anchor: date, months: int) -> date:
    month_index = anchor.month - 1 + months
    year = anchor.year + month_index // 12
    month = month_index % 12 + 1
    return date(year, month, min(anchor.day, monthrange(year, month)[1]))


def _nth_date(rule: RecurrenceRule, anchor: date, n: int) -> date:
    step = rule.interval * n
    if rule.frequency == "daily":
        return anchor + timedelta(days=step)
    if rule.frequency == "weekly":
        return anchor + timedelta(weeks=step)
    if rule.frequency == "monthly":
        return _add_months(anchor, step)
    if rule.frequency == "yearly":
        return _add_months(anchor, 12 * step)
    raise ValueError(f"unsupported frequency: {rule.frequency}")


def iter_dates(rule: RecurrenceRule, anchor: date) -> Iterator[date]:
    """Yield the rule's dates from the anchor in order, honouring end date and max occurrences."""
    if rule.interval < 1:
        raise ValueError("interval must be at least 1")
    n = 0
    while rule.max_occurrences is None or n < rule.max_occurrences:
        current = _nth_date(rule, anchor, n)
        if rule.end_date is not None and current > rule.end_date:
            return
        yield current
        n += 1


def expand_dates(rule: RecurrenceRule, anchor: date, start: date, end: date) -> List[date]:
    """Dates of the rule within start and end, inclusive."""
    dates = []
    for current in iter_dates(rule, anchor):
        if current > end:
            break
        if current >= start:
            dates.append(current)
    return dates


def next_date_after(rule: RecurrenceRule, anchor: date, after: date) -> Optional[date]:
    """First date of the rule strictly after the given date, or None when the rule has ended."""
    for current in iter_dates(rule, anchor):
        if current > after:
            return current
    return None
