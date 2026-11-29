"""Report handlers: agenda, daily agenda, weekly task summary, monthly record overview, tags, and units.

The agendas and the monthly overview are composites: they reuse the item handlers' list requests
instead of querying storage themselves.
"""

from calendar import monthrange
from collections import Counter
from datetime import date, time, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple

from procday.domain.errors import InvalidInputError
from procday.domain.item import UNFINISHED_STATUSES, Event, Recorder, Task
from procday.domain.kinds import EVENT, RECORD, TASK
from procday.domain.summary import DayAgenda, RecorderOverview, TagTotal, WeeklySummary
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.clock import Clock
from procday.service.handlers.base import CompositeHandler, Handler, ReportHandler
from procday.service.handlers.series import anchor_of
from procday.service.requests import Action, Request, RequestBuilder
from procday.service.topics import (
    AGENDA,
    DAILY_AGENDA,
    MONTHLY_OVERVIEW,
    TAGS,
    UNITS,
    WEEKLY_SUMMARY,
)


def week_of(day: date) -> Tuple[date, date]:
    """Monday and Sunday of the week holding `day`; the calendar's last week ends on its last day."""
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=min(6, (date.max - start).days))


def build_weekly_summary(tasks: List[Task], reference_date: date) -> WeeklySummary:
    """Completed and unfinished tasks for the Monday-to-Sunday week containing the reference date."""
    week_start, week_end = week_of(reference_date)
    completed = [
        task
        for task in tasks
        if task.status == "completed"
        and task.completed_at is not None
        and week_start <= task.completed_at.date() <= week_end
    ]
    unfinished = [
        task
        for task in tasks
        if task.status != "completed"
        and any(d is not None and week_start <= d <= week_end for d in (task.target_date, task.ddl_date))
    ]
    return WeeklySummary(week_start, week_end, completed, unfinished)


def build_recorder_overview(records: List[Recorder], month_start: date) -> RecorderOverview:
    """Record count, totals per unit, and per-tag totals for the given records."""
    totals_by_unit: Dict[str, Decimal] = {}
    by_tag: Dict[Tuple[str, str], Tuple[Decimal, int]] = {}
    for record in records:
        totals_by_unit[record.unit] = totals_by_unit.get(record.unit, Decimal("0")) + record.value
        for tag in record.tags or [""]:
            total, count = by_tag.get((tag, record.unit), (Decimal("0"), 0))
            by_tag[(tag, record.unit)] = (total + record.value, count + 1)
    tag_totals = [TagTotal(tag, unit, total, count) for (tag, unit), (total, count) in by_tag.items()]
    tag_totals.sort(key=lambda item: (-item.total, item.tag, item.unit))
    return RecorderOverview(month_start, len(records), totals_by_unit, tag_totals)


def month_range(year: Any, month: Any) -> Tuple[date, date]:
    """First and last day of a calendar month."""
    try:
        first = date(year, month, 1)
    except (TypeError, ValueError) as error:
        raise InvalidInputError(f"invalid month: {error}") from error
    return first, date(year, month, monthrange(year, month)[1])


def agenda_order(item: Task | Event) -> tuple:
    """Agenda order: by date, then time of day (untimed first), then id."""
    start = item.target_time if isinstance(item, Task) else item.begin_time
    return (anchor_of(item), start or time.min, item.id)


def covers(item: Task | Event, day: date) -> bool:
    """A task sits on its target date; an event runs from its begin date to its end date (or begin date)."""
    if isinstance(item, Task):
        return item.target_date == day
    return item.begin_date is not None and item.begin_date <= day <= (item.end_date or item.begin_date)


class AgendaHandler(CompositeHandler[List[Task | Event]]):
    """Tasks and events dated within start..end, by date and time: a task list plus an event list."""

    topic = AGENDA

    def _split(self, request: Request) -> Sequence[Request]:
        start, end = request.values["start"], request.values["end"]
        return [
            RequestBuilder(kind, Action.LIST, request.user_id).set_start(start).set_end(end).build()
            for kind in (TASK, EVENT)
        ]

    def _combine(self, request: Request, results: List[Any]) -> List[Task | Event]:
        tasks, events = results
        return sorted(tasks + events, key=agenda_order)


class DailyAgendaHandler(CompositeHandler[List[DayAgenda]]):
    """Every day of start..end with its tasks and the events running on it (multi-day events appear on
    each day they cover), by time: a task list plus a spanning event list."""

    topic = DAILY_AGENDA

    def _split(self, request: Request) -> Sequence[Request]:
        start, end = request.values["start"], request.values["end"]
        return [
            RequestBuilder(TASK, Action.LIST, request.user_id).set_start(start).set_end(end).build(),
            RequestBuilder(EVENT, Action.LIST, request.user_id).set_start(start).set_end(end).set_match("spanning").build(),
        ]

    def _combine(self, request: Request, results: List[Any]) -> List[DayAgenda]:
        entries = sorted(results[0] + results[1], key=agenda_order)
        start, end = request.values["start"], request.values["end"]
        days = (start + timedelta(days=offset) for offset in range((end - start).days + 1))
        return [DayAgenda(day, [item for item in entries if covers(item, day)]) for day in days]


class MonthlyOverviewHandler(CompositeHandler[RecorderOverview]):
    """Record count, totals per unit, and per-tag totals for one calendar month: a record list, summed."""

    topic = MONTHLY_OVERVIEW

    def _split(self, request: Request) -> Sequence[Request]:
        first, last = month_range(request.values["year"], request.values["month"])
        return [RequestBuilder(RECORD, Action.LIST, request.user_id).set_start(first).set_end(last).build()]

    def _combine(self, request: Request, results: List[Any]) -> RecorderOverview:
        first, _ = month_range(request.values["year"], request.values["month"])
        return build_recorder_overview(results[0], first)


class WeeklySummaryHandler(ReportHandler[WeeklySummary]):
    """Tasks completed during the Monday-to-Sunday week, and unfinished tasks starting or due in it."""

    topic = WEEKLY_SUMMARY

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def _report(self, request: Request, uow: UnitOfWork) -> WeeklySummary:
        reference_date = request.values.get("reference_date") or self._clock.today()
        week_start, week_end = week_of(reference_date)
        queries = [ItemQuery(TASK, request.user_id, completed_between=(week_start, week_end))] + [
            ItemQuery(TASK, request.user_id, start=week_start, end=week_end, on=on, statuses=UNFINISHED_STATUSES)
            for on in ("begin", "end")
        ]
        unique = {task.id: task for query in queries for task in uow.items.find(query)}
        return build_weekly_summary(sorted(unique.values(), key=lambda task: task.id), reference_date)


class UnitsHandler(ReportHandler[List[Tuple[str, int]]]):
    """Record units with how many records use each, most used first."""

    topic = UNITS

    def _report(self, request: Request, uow: UnitOfWork) -> List[Tuple[str, int]]:
        counts = Counter(record.unit for record in uow.items.find(ItemQuery(RECORD, request.user_id)))
        return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))


class TagHandler(Handler[List[Tuple[str, int]]]):
    """REPORT: tags with item counts (optionally for one kind), most used first.
    UPDATE: rename a tag on every item of every kind; returns how many items carried it.
    """

    topic = TAGS

    def handle(self, request: Request, uow: UnitOfWork) -> Any:
        if request.action is Action.REPORT:
            return uow.tags.counts(request.user_id, request.values.get("kind"))
        if request.action is Action.UPDATE:
            old, new = request.values["old"], request.values["new"]
            return 0 if old == new else uow.tags.rename(request.user_id, old, new)
        raise InvalidInputError(f"cannot {request.action.value} {self.topic.label}")

    def confirmation(self, request: Request, uow: UnitOfWork) -> Optional[str]:
        """Renaming into a tag that already exists merges the two, which cannot be undone."""
        if request.action is not Action.UPDATE:
            return None
        old, new = request.values["old"], request.values["new"]
        counts = dict(uow.tags.counts(request.user_id))
        if old == new or old not in counts or new not in counts:
            return None
        return f"Rename tag '{old}' into existing tag '{new}'? {counts[old]} items will move."
