"""Recurring series: rule date math, series item helpers, and `Series`, which keeps stored
occurrences of recurring tasks and events in step with their rules."""

from calendar import monthrange
from dataclasses import replace
from datetime import date, timedelta
from typing import Iterator, List, Mapping, Optional

from procday.domain.errors import InvalidInputError
from procday.domain.item import CANCELLED, FINISHED_STATUSES, Event, Task
from procday.domain.kinds import ItemKind, kind_of
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.persistence.interface import ItemQuery, UnitOfWork

Item = Task | Event


# Rule date math. Counting starts at an anchor date and steps by `interval` periods, stopping after
# `end_date` or `max_occurrences`; monthly and yearly steps clamp to the month's last day. A rule
# with neither stops at the last representable date.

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
    return _add_months(anchor, 12 * step)


def _first_step(rule: RecurrenceRule, anchor: date, start: date) -> int:
    """A step whose date is close to `start` and not after the first date on or after it, so counting can
    begin there instead of at the anchor."""
    if start <= anchor:
        return 0
    if rule.frequency in ("daily", "weekly"):
        return (start - anchor).days // (rule.interval * (7 if rule.frequency == "weekly" else 1))
    months = (start.year - anchor.year) * 12 + start.month - anchor.month
    return months // (rule.interval * (12 if rule.frequency == "yearly" else 1))


def rule_dates(rule: RecurrenceRule, anchor: date, start: Optional[date] = None) -> Iterator[date]:
    """The rule's dates from the anchor, in order."""
    n = _first_step(rule, anchor, start) if start is not None else 0
    while rule.max_occurrences is None or n < rule.max_occurrences:
        try:
            current = _nth_date(rule, anchor, n)
        except (OverflowError, ValueError):
            return
        if rule.end_date is not None and current > rule.end_date:
            return
        yield current
        n += 1


def dates_between(rule: RecurrenceRule, anchor: date, start: date, end: date) -> List[date]:
    """The rule's dates within start and end, inclusive."""
    found = []
    for current in rule_dates(rule, anchor, start):
        if current > end:
            break
        if current >= start:
            found.append(current)
    return found


def next_date_after(rule: RecurrenceRule, anchor: date, after: date) -> Optional[date]:
    """The rule's first date strictly after `after`, or None when the rule has ended."""
    for current in rule_dates(rule, anchor, after):
        if current > after:
            return current
    return None


# Series items.

def anchor_of(item: Item) -> Optional[date]:
    """The date a series occurrence sits on: the target date for tasks, the begin date for events."""
    return item.target_date if isinstance(item, Task) else item.begin_date


def is_finished(item: Item) -> bool:
    """Finished items trigger the next occurrence: completed tasks, completed or missed events."""
    return item.status in FINISHED_STATUSES


def template_of(series: List[Item]) -> Optional[Item]:
    """The earliest dated item of a series, preferring ones not cancelled; new occurrences copy its fields."""
    dated = [item for item in series if anchor_of(item) is not None and item.status != CANCELLED]
    dated = dated or [item for item in series if anchor_of(item) is not None]
    return min(dated, key=lambda item: (anchor_of(item), item.id)) if dated else None


def copy_on(template: Item, day: date) -> Item:
    """Unsaved copy of a series item moved to the given day, keeping its durations and times."""
    delta = day - anchor_of(template)
    if isinstance(template, Task):
        ddl = template.ddl_date + delta if template.ddl_date is not None else None
        return replace(
            template, id=None, status="todo", completed_at=None,
            tags=list(template.tags), target_date=day, ddl_date=ddl,
        )
    end = template.end_date + delta if template.end_date is not None else None
    return replace(template, id=None, status="todo", tags=list(template.tags), begin_date=day, end_date=end)


def series_anchor(recurrence: Recurrence, series: List[Item]) -> Optional[date]:
    """The stored anchor; series saved before anchors were stored fall back to the template's date."""
    if recurrence.anchor is not None:
        return recurrence.anchor
    template = template_of(series)
    return anchor_of(template) if template is not None else None


def occurrences_to_create(series: List[Item], recurrence: Recurrence, start: date, end: date) -> List[Item]:
    """Unsaved copies for the rule's dates inside the range that the series does not have yet.

    `series` must include cancelled occurrences: their dates count as taken, so they are not recreated.
    """
    template = template_of(series)
    anchor = series_anchor(recurrence, series)
    if template is None or anchor is None:
        return []
    existing = {anchor_of(item) for item in series if anchor_of(item) is not None}
    days = dates_between(recurrence.rule, anchor, start, end)
    return [copy_on(template, day) for day in days if day not in existing and _end_fits(template, day)]


def _end_fits(template: Item, day: date) -> bool:
    """Whether a copy on `day` keeps its deadline or end date within the calendar."""
    end = template.ddl_date if isinstance(template, Task) else template.end_date
    return end is None or (end - anchor_of(template)).days <= (date.max - day).days


class Series:
    """Collaborator of the task and event handlers.

    Stateless: every method works inside the caller's unit of work, so a series change and the item
    change that caused it commit together.
    """

    def store_rule(self, uow: UnitOfWork, user_id: int, rule: Optional[RecurrenceRule], anchor: Optional[date],
                   date_field: str) -> Optional[int]:
        """Persist the rule of a new item, anchored on the item's date, and return its recurrence id
        (None without a rule). A rule needs that date, and must not end before it."""
        if rule is None:
            return None
        if anchor is None:
            raise InvalidInputError(f"recurrence requires {date_field}")
        if rule.end_date is not None and rule.end_date < anchor:
            raise InvalidInputError(f"recurrence end_date must not be before {date_field}")
        return uow.recurrences.create(Recurrence(user_id=user_id, rule=rule, anchor=anchor)).id

    def store_edit(self, uow: UnitOfWork, before: Item, after: Item) -> Item:
        """Save an edited item. A series occurrence moved to another date becomes a new item in the
        series, and the original is cancelled so its date stays taken and is not recreated.
        The returned item then has a new id."""
        if before.recurrence_id is not None and anchor_of(after) is None:
            raise InvalidInputError(f"a recurring {kind_of(before).label} must keep its date")
        if before.recurrence_id is None or anchor_of(before) == anchor_of(after):
            return uow.items.update(after)
        self.cancel(uow, before)
        return uow.items.create(replace(after, id=None, tags=list(after.tags)))

    def cancel(self, uow: UnitOfWork, item: Item) -> Item:
        """Keep a deleted series occurrence as cancelled, so the series does not recreate its date."""
        return uow.items.update(replace(item, status=CANCELLED))

    def materialize(self, uow: UnitOfWork, kind: ItemKind, user_id: int, start: date, end: date) -> None:
        """Write step used by reads: store the missing occurrences of the user's series of this kind
        within the range. Occurrences are real rows because they need ids to be completed or edited.
        """
        series_by_id: dict[int, List[Item]] = {}
        for item in uow.items.find(ItemQuery(kind, user_id, recurring=True, include_cancelled=True)):
            series_by_id.setdefault(item.recurrence_id, []).append(item)
        for recurrence_id, series in series_by_id.items():
            recurrence = uow.recurrences.get(recurrence_id)
            if recurrence is not None and (recurrence.rule.end_date is None or recurrence.rule.end_date >= start):
                self._store(uow, occurrences_to_create(series, recurrence, start, end))

    def after_edit(self, uow: UnitOfWork, before: Item, after: Item, changes: Mapping, shared_fields: tuple) -> None:
        """Propagate shared-field edits to the series, then create the next occurrence when an item finishes."""
        if before.recurrence_id is None:
            return
        shared = {key: value for key, value in changes.items() if key in shared_fields}
        if shared:
            self._propagate(uow, before, shared)
        if is_finished(after) and not is_finished(before):
            self._create_next(uow, after)

    def edit_question(self, uow: UnitOfWork, item: Item, changes: Mapping, shared_fields: tuple) -> Optional[str]:
        """Changing a shared field of an occurrence changes the whole series, so the user is asked first."""
        # Empty values (None, "", []) count as equal, so re-sending an unchanged blank field does not ask.
        changed = [name for name in shared_fields
                   if name in changes and (changes[name] or None) != (getattr(item, name) or None)]
        if item.recurrence_id is None or not changed:
            return None
        count = sum(1 for sibling in self._series_items(uow, item) if sibling.status != CANCELLED)
        label = kind_of(item).label
        return f"Change {', '.join(changed)} on all {count} {label}s in the series?"

    def _propagate(self, uow: UnitOfWork, item: Item, shared: dict) -> None:
        for sibling in self._series_items(uow, item):
            if sibling.id != item.id:
                uow.items.update(replace(sibling, **shared))

    def _create_next(self, uow: UnitOfWork, item: Item) -> None:
        if item.recurrence_id is None or anchor_of(item) is None:
            return
        recurrence = uow.recurrences.get(item.recurrence_id)
        series = self._series_items(uow, item)
        anchor = series_anchor(recurrence, series) if recurrence is not None else None
        if anchor is None:
            return
        day = next_date_after(recurrence.rule, anchor, anchor_of(item))
        if day is not None:
            self._store(uow, occurrences_to_create(series, recurrence, day, day))

    def _store(self, uow: UnitOfWork, items: List[Item]) -> None:
        for item in items:
            uow.items.create(item)

    def _series_items(self, uow: UnitOfWork, item: Item) -> List[Item]:
        query = ItemQuery(kind_of(item), item.user_id, recurrence_id=item.recurrence_id, include_cancelled=True)
        return uow.items.find(query)
