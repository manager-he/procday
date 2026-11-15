"""Recurring series: occurrence rules shared by tasks and events."""

from dataclasses import replace
from datetime import date
from typing import List, Optional

from procday.domain.errors import InvalidInputError
from procday.domain.item import Event, Task
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.logging.logging import get_logger
from procday.persistence.unit_of_work import UnitOfWork
from procday.service.context import ServiceContext, of_kind
from procday.service.recurrence import expand_dates, next_date_after
from procday.service.validation import require_rule

logger = get_logger(__name__)

Item = Task | Event


def anchor_of(item: Item) -> Optional[date]:
    """The date an item sits on: the target date for tasks, the begin date for events."""
    return item.target_date if isinstance(item, Task) else item.begin_date


def is_finished(item: Item) -> bool:
    if isinstance(item, Task):
        return item.status == "completed"
    return item.status in ("completed", "missed")


def template_of(series: List[Item]) -> Optional[Item]:
    """The earliest dated item of a series; new occurrences are copied from it."""
    dated = [item for item in series if anchor_of(item) is not None]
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


def occurrences_to_create(series: List[Item], rule: RecurrenceRule, start: date, end: date) -> List[Item]:
    """Unsaved copies for the rule's dates inside the range that the series does not have yet."""
    template = template_of(series)
    if template is None:
        return []
    existing = {anchor_of(item) for item in series if anchor_of(item) is not None}
    days = expand_dates(rule, anchor_of(template), start, end)
    return [copy_on(template, day) for day in days if day not in existing]


class SeriesService:
    """Creates and maintains the occurrences of recurring tasks and events.

    Every method takes the caller's unit of work, so a series change and the item change that caused it commit together.
    """

    def __init__(self, ctx: ServiceContext) -> None:
        self._ctx = ctx

    def create_recurrence(
        self,
        user_id: int,
        frequency: str,
        interval: int = 1,
        end_date: Optional[date] = None,
    ) -> Recurrence:
        require_rule(frequency, interval)
        recurrence = Recurrence(user_id=user_id, frequency=frequency, interval=interval, end_date=end_date)
        with self._ctx.unit_of_work() as uow:
            return uow.recurrences.create(recurrence)

    def store_rule(self, uow: UnitOfWork, user_id: int, rule: Optional[RecurrenceRule]) -> Optional[int]:
        """Persist the rule of a new item and return its recurrence id, or None without a rule."""
        if rule is None:
            return None
        require_rule(rule.frequency, rule.interval)
        recurrence = Recurrence(
            user_id=user_id,
            frequency=rule.frequency,
            interval=rule.interval,
            end_date=rule.end_date,
            max_occurrences=rule.max_occurrences,
        )
        return uow.recurrences.create(recurrence).id

    def list_occurrences(self, user_id: int, start_date: date, end_date: date) -> List[Item]:
        """Tasks and events dated within the range; missing recurring occurrences are created first."""
        if end_date < start_date:
            raise InvalidInputError("end_date must not be before start_date")
        with self._ctx.unit_of_work() as uow:
            self.materialize_user(uow, user_id, start_date, end_date)
            items = of_kind(uow.items.list_starting_between(user_id, start_date, end_date, ("task", "event")), (Task, Event))
        return sorted(items, key=lambda item: (anchor_of(item), item.id))

    def materialize_user(self, uow: UnitOfWork, user_id: int, start: date, end: date) -> None:
        """Create the missing occurrences of every series the user owns within the range."""
        series_by_id: dict[int, List[Item]] = {}
        for item in of_kind(uow.items.list_recurring(user_id), (Task, Event)):
            series_by_id.setdefault(item.recurrence_id, []).append(item)
        for recurrence_id, series in series_by_id.items():
            rule = self._rule_of(uow, recurrence_id)
            if rule is not None:
                self._store(uow, occurrences_to_create(series, rule, start, end))

    def after_edit(self, uow: UnitOfWork, before: Item, after: Item, changes: dict, shared_fields: tuple) -> None:
        """Propagate shared-field edits to the series, then create the next occurrence when an item finishes."""
        if before.recurrence_id is None:
            return
        shared = {key: value for key, value in changes.items() if key in shared_fields}
        if shared:
            self._propagate(uow, before, shared)
        if is_finished(after) and not is_finished(before):
            self._create_next(uow, after)

    def _propagate(self, uow: UnitOfWork, item: Item, shared: dict) -> None:
        for sibling in self._series_items(uow, item.recurrence_id):
            if sibling.id != item.id:
                uow.items.update(replace(sibling, **shared))

    def _create_next(self, uow: UnitOfWork, item: Item) -> None:
        if item.recurrence_id is None or anchor_of(item) is None:
            return
        rule = self._rule_of(uow, item.recurrence_id)
        series = self._series_items(uow, item.recurrence_id)
        template = template_of(series)
        if rule is None or template is None:
            return
        day = next_date_after(rule, anchor_of(template), anchor_of(item))
        if day is not None:
            self._store(uow, occurrences_to_create(series, rule, day, day))

    def _store(self, uow: UnitOfWork, items: List[Item]) -> None:
        for item in items:
            uow.items.create(item)

    def _series_items(self, uow: UnitOfWork, recurrence_id: int) -> List[Item]:
        return of_kind(uow.items.list_by_recurrence(recurrence_id), (Task, Event))

    def _rule_of(self, uow: UnitOfWork, recurrence_id: int) -> Optional[RecurrenceRule]:
        recurrence = uow.recurrences.get(recurrence_id)
        if recurrence is None:
            return None
        return RecurrenceRule(recurrence.frequency, recurrence.interval, recurrence.end_date, recurrence.max_occurrences)
