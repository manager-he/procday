"""Task handler: create, edit, complete, and list tasks."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Any, List, Mapping, Optional

from procday.domain.errors import InvalidInputError
from procday.domain.item import UNFINISHED_STATUSES, Task
from procday.domain.kinds import TASK
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.clock import Clock
from procday.service.handlers.base import (
    ItemHandler,
    check_not_before,
    check_time_has_date,
)
from procday.service.handlers.series import Series
from procday.service.requests import Request

TASK_SHARED_FIELDS = ("title", "description", "priority", "tags")


def with_completion(task: Task, now: datetime) -> Task:
    """Keep completed_at in step with the status: set when completed, cleared otherwise."""
    if task.status != "completed":
        return replace(task, completed_at=None)
    return task if task.completed_at is not None else replace(task, completed_at=now)


def order_tasks(tasks: List[Task], by_priority: bool, *, deadline: bool = False) -> List[Task]:
    """Dated tasks first (by date and time, or by priority then date), undated tasks last.

    The date is the start date, or the deadline when `deadline` is true.
    """
    def date_of(task: Task):
        return task.ddl_date if deadline else task.target_date

    def date_key(task: Task):
        return (date_of(task), (task.ddl_time if deadline else task.target_time) or time.min)

    dated = [task for task in tasks if date_of(task) is not None]
    undated = [task for task in tasks if date_of(task) is None]
    if by_priority:
        dated.sort(key=lambda task: (task.priority, date_key(task)))
        undated.sort(key=lambda task: task.priority)
    else:
        dated.sort(key=date_key)
    return dated + undated


# With no window given, a task list covers today and this many days after it.
DEFAULT_WINDOW_DAYS = 60


def list_window(filters: Mapping[str, Any], today: date) -> tuple[date, date]:
    """The list window: `days` counts forward from today; start/end as given (a missing one is today);
    with neither, today and the next DEFAULT_WINDOW_DAYS days."""
    if "days" in filters:
        if "start" in filters or "end" in filters:
            raise InvalidInputError("give either days or start and end, not both")
        return today, today + timedelta(days=filters["days"])
    if "start" in filters or "end" in filters:
        return filters.get("start", today), filters.get("end", today)
    return today, today + timedelta(days=DEFAULT_WINDOW_DAYS)


class TaskHandler(ItemHandler[Task]):
    """List filters: start/end or days (from today; default today and the next 60 days), by="begin"|"deadline",
    include_undated, include_past_unfinished (unfinished tasks dated before the window), status="todo"|"completed", order="date"|"priority"|"completion" (latest completed first). Recurring occurrences in the window are created first.
    """

    topic = TASK

    def __init__(self, clock: Clock, series: Series) -> None:
        self._clock = clock
        self._series = series

    def _build(self, uow: UnitOfWork, user_id: int, fields: Mapping[str, Any]) -> Task:
        values = dict(fields)
        rule = values.pop("recurrence", None)
        return Task(user_id=user_id, **values, recurrence_id=self._series.store_rule(
            uow, user_id, rule, values.get("target_date"), "target_date"))

    def _check_item(self, item: Task) -> None:
        check_time_has_date("target", item.target_date, item.target_time)
        check_time_has_date("ddl", item.ddl_date, item.ddl_time)
        check_not_before("deadline", "target date", (item.target_date, item.target_time), (item.ddl_date, item.ddl_time))

    def _apply(self, item: Task, fields: Mapping[str, Any]) -> Task:
        return with_completion(replace(item, **fields), self._clock.now())

    def _remove(self, request: Request[Task], uow: UnitOfWork, item: Task) -> Task:
        if item.recurrence_id is None:
            return super()._remove(request, uow, item)
        return self._series.cancel(uow, replace(item, completed_at=None))

    def _store_update(self, uow: UnitOfWork, before: Task, after: Task) -> Task:
        return self._series.store_edit(uow, before, after)

    def _update_question(self, uow: UnitOfWork, item: Task, changes: Mapping[str, Any]) -> Optional[str]:
        return self._series.edit_question(uow, item, changes, TASK_SHARED_FIELDS)

    def _after_update(self, uow: UnitOfWork, before: Task, after: Task, changes: Mapping[str, Any]) -> None:
        self._series.after_edit(uow, before, after, changes, TASK_SHARED_FIELDS)

    def _list(self, request: Request[Task], uow: UnitOfWork) -> List[Task]:
        filters = request.values
        start, end = list_window(filters, self._clock.today())
        deadline = filters.get("by") == "deadline"
        on = "end" if deadline else "begin"
        statuses = (filters["status"],) if "status" in filters else None
        self._series.materialize(uow, TASK, request.user_id, start, end)
        tasks = uow.items.find(ItemQuery(TASK, request.user_id, start=start, end=end, on=on, statuses=statuses))
        if filters.get("include_undated", False):
            tasks += uow.items.find(ItemQuery(TASK, request.user_id, on=on, dated=False, statuses=statuses))
        past = tuple(s for s in UNFINISHED_STATUSES if statuses is None or s in statuses)
        if filters.get("include_past_unfinished", False) and past and start > date.min:
            before = ItemQuery(TASK, request.user_id, start=date.min, end=start - timedelta(days=1), on=on, statuses=past)
            tasks += uow.items.find(before)
        if filters.get("order") == "completion":
            return sorted(tasks, key=lambda task: task.completed_at or datetime.min, reverse=True)
        return order_tasks(tasks, filters.get("order") == "priority", deadline=deadline)
