"""Task use cases: create, edit, complete, and list tasks."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import List, Optional

from procday.domain.item import Task
from procday.domain.recurrence import RecurrenceRule
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext, find_kind, of_kind
from procday.service.series import SeriesService
from procday.service.validation import DEFAULT_PRIORITY, TASK_STATUSES, require_choice, require_title

logger = get_logger(__name__)

TASK_SHARED_FIELDS = ("title", "description", "priority", "tags")


def start_of(day: date) -> datetime:
    return datetime.combine(day, time.min)


def end_of(day: date) -> datetime:
    return datetime.combine(day, time.max)


def with_completion(task: Task, now: datetime) -> Task:
    """Keep completed_at in step with the status: set when completed, cleared otherwise."""
    if task.status != "completed":
        return replace(task, completed_at=None)
    return task if task.completed_at is not None else replace(task, completed_at=now)


def order_tasks(tasks: List[Task], by_priority: bool) -> List[Task]:
    """Dated tasks first (by date and time, or by priority then date), undated tasks last."""
    dated = [task for task in tasks if task.target_date is not None]
    undated = [task for task in tasks if task.target_date is None]

    def date_key(task: Task):
        return (task.target_date, task.target_time or time.min)

    if by_priority:
        dated.sort(key=lambda task: (task.priority, date_key(task)))
        undated.sort(key=lambda task: task.priority)
    else:
        dated.sort(key=date_key)
    return dated + undated


class TaskService:
    def __init__(self, ctx: ServiceContext, series: SeriesService) -> None:
        self._ctx = ctx
        self._series = series

    def create_task(
        self,
        user_id: int,
        title: str,
        *,
        description: str = "",
        target_date: Optional[date] = None,
        target_time: Optional[time] = None,
        ddl_date: Optional[date] = None,
        ddl_time: Optional[time] = None,
        tags: Optional[List[str]] = None,
        priority: int = DEFAULT_PRIORITY,
        recurrence: Optional[RecurrenceRule] = None,
    ) -> Task:
        """Create a task; title is required, status starts as todo."""
        require_title(title)
        logger.info(f"Service: creating task '{title}' for user {user_id}")
        with self._ctx.unit_of_work() as uow:
            task = Task(
                title=title,
                user_id=user_id,
                description=description,
                tags=list(tags or []),
                priority=priority,
                target_date=target_date,
                target_time=target_time,
                ddl_date=ddl_date,
                ddl_time=ddl_time,
                recurrence_id=self._series.store_rule(uow, user_id, recurrence),
            )
            return uow.items.create(task)

    def update_task(self, task_id: int, **fields) -> Task:
        """Partially update a task; unchanged fields are kept and completed_at follows status."""
        if "title" in fields:
            require_title(fields["title"])
        if "status" in fields:
            require_choice("status", fields["status"], TASK_STATUSES)
        with self._ctx.unit_of_work() as uow:
            task = find_kind(uow.items.get(task_id), Task, f"task {task_id}")
            updated = uow.items.update(with_completion(replace(task, **fields), self._ctx.now()))
            self._series.after_edit(uow, task, updated, fields, TASK_SHARED_FIELDS)
        return updated

    def complete_task(self, task_id: int) -> Task:
        return self.update_task(task_id, status="completed")

    def reopen_task(self, task_id: int) -> Task:
        return self.update_task(task_id, status="todo")

    def list_tasks_starting(self, user_id: int, days: int, *, by_priority: bool = False) -> List[Task]:
        """Tasks starting today through the next n days, then undated tasks."""
        today = self._ctx.today()
        last_day = today + timedelta(days=days)
        with self._ctx.unit_of_work() as uow:
            self._series.materialize_user(uow, user_id, today, last_day)
            dated = of_kind(uow.items.search(user_id, start_datetime=start_of(today), end_datetime=end_of(last_day)), Task)
            undated = of_kind(uow.items.list_undated(user_id, "task"), Task)
        return order_tasks(dated + undated, by_priority)

    def list_tasks_due_today(self, user_id: int) -> List[Task]:
        """Tasks whose deadline is today, sorted by priority."""
        today = self._ctx.today()
        with self._ctx.unit_of_work() as uow:
            due = of_kind(
                uow.items.search(
                    user_id,
                    start_datetime=start_of(today),
                    end_datetime=end_of(today),
                    date_field="deadline",
                ),
                Task,
            )
        return sorted(due, key=lambda task: (task.priority, task.ddl_time or time.min))
