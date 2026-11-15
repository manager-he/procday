"""Task use cases: create, edit, complete, and list tasks."""

from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import List, Optional

from procday.domain.item import Task
from procday.domain.recurrence import RecurrenceRule
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext, as_kind, of_kind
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
    ) -> Optional[Task]:
        """Create a task; title is required, status starts as todo."""
        require_title(title)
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
            recurrence_id=self._series.store_rule(user_id, recurrence),
        )
        logger.info(f"Service: creating task '{title}' for user {user_id}")
        with self._ctx.items() as repo:
            return repo.create(task)

    def update_task(self, task_id: int, **fields) -> Optional[Task]:
        """Partially update a task; unchanged fields are kept and completed_at follows status."""
        if "title" in fields:
            require_title(fields["title"])
        if "status" in fields:
            require_choice("status", fields["status"], TASK_STATUSES)
        with self._ctx.items() as repo:
            task = as_kind(repo.get(task_id), Task)
            if task is None:
                logger.info(f"Service: task {task_id} not found")
                return None
            updated = repo.update(with_completion(replace(task, **fields), datetime.now()))
        if updated is not None:
            self._series.after_edit(task, updated, fields, TASK_SHARED_FIELDS)
        return updated

    def complete_task(self, task_id: int) -> Optional[Task]:
        return self.update_task(task_id, status="completed")

    def reopen_task(self, task_id: int) -> Optional[Task]:
        return self.update_task(task_id, status="todo")

    def list_tasks_starting(self, user_id: int, days: int, *, by_priority: bool = False) -> List[Task]:
        """Tasks starting today through the next n days, then undated tasks."""
        today = date.today()
        self._series.materialize_user(user_id, today, today + timedelta(days=days))
        with self._ctx.items() as repo:
            dated = of_kind(
                repo.search(user_id, start_datetime=start_of(today), end_datetime=end_of(today + timedelta(days=days))),
                Task,
            )
            undated = [task for task in of_kind(repo.list_by_user(user_id), Task) if task.target_date is None]
        return order_tasks(dated + undated, by_priority)

    def list_tasks_due_today(self, user_id: int) -> List[Task]:
        """Tasks whose deadline is today, sorted by priority."""
        today = date.today()
        with self._ctx.items() as repo:
            due = of_kind(
                repo.search(
                    user_id,
                    start_datetime=start_of(today),
                    end_datetime=end_of(today),
                    date_field="deadline",
                ),
                Task,
            )
        return sorted(due, key=lambda task: (task.priority, task.ddl_time or time.min))
