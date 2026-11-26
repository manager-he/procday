"""Report handlers: agenda, weekly task summary, monthly record overview, and tags.

The agenda and the monthly overview are composites: they reuse the item handlers' list requests
instead of querying storage themselves.
"""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Sequence, Tuple

from procday.domain.errors import InvalidInputError
from procday.domain.item import UNFINISHED_STATUSES, Event, Recorder, Task
from procday.domain.kinds import EVENT, RECORD, TASK
from procday.domain.summary import RecorderOverview, TagTotal, WeeklySummary
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.clock import Clock
from procday.service.handlers.base import CompositeHandler, Handler, ReportHandler
from procday.service.handlers.series import anchor_of
from procday.service.requests import Action, Request, RequestBuilder
from procday.service.topics import AGENDA, MONTHLY_OVERVIEW, TAGS, WEEKLY_SUMMARY


def build_weekly_summary(tasks: List[Task], reference_date: date) -> WeeklySummary:
    """Completed and unfinished tasks for the Monday-to-Sunday week containing the reference date."""
    week_start = reference_date - timedelta(days=reference_date.weekday())
    week_end = week_start + timedelta(days=6)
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


class AgendaHandler(CompositeHandler[List[Task | Event]]):
    """Tasks and events dated within start..end, by date: a task list plus an event list."""

    topic = AGENDA

    def _split(self, request: Request) -> Sequence[Request]:
        start, end = request.values["start"], request.values["end"]
        return [
            RequestBuilder(kind, Action.LIST, request.user_id).set_start(start).set_end(end).build()
            for kind in (TASK, EVENT)
        ]

    def _combine(self, request: Request, results: List[Any]) -> List[Task | Event]:
        tasks, events = results
        return sorted(tasks + events, key=lambda item: (anchor_of(item), item.id))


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
        week_start = reference_date - timedelta(days=reference_date.weekday())
        week_end = week_start + timedelta(days=6)
        queries = [ItemQuery(TASK, request.user_id, completed_between=(week_start, week_end))] + [
            ItemQuery(TASK, request.user_id, start=week_start, end=week_end, on=on, statuses=UNFINISHED_STATUSES)
            for on in ("begin", "end")
        ]
        unique = {task.id: task for query in queries for task in uow.items.find(query)}
        return build_weekly_summary(sorted(unique.values(), key=lambda task: task.id), reference_date)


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
