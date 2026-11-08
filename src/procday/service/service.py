from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Iterable, List, Optional

from procday.persistence.interface import UserRepository
from procday.persistence.factory import PersistenceFactory
from procday.domain.user import User
from procday.domain.item import Event, Task
from procday.domain.recurrence import Recurrence
from procday.domain.summary import WeeklySummary
from procday.logging.logging import get_logger

logger = get_logger(__name__)

DEFAULT_PRIORITY = 4  # Lower number means higher priority.
TASK_STATUSES = ("todo", "completed")
EVENT_STATUSES = ("todo", "in progress", "completed", "missed")
RECURRENCE_FREQUENCIES = ("daily", "weekly", "monthly", "yearly")


def _require_title(title: Optional[str]) -> None:
    if not title or not title.strip():
        raise ValueError("title must not be empty")


def _require_choice(name: str, value: str, choices: tuple) -> None:
    if value not in choices:
        raise ValueError(f"{name} must be one of: {', '.join(choices)}")


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min)


def _end_of(day: date) -> datetime:
    return datetime.combine(day, time.max)


def _tasks_only(items: Iterable) -> List[Task]:
    return [item for item in items if isinstance(item, Task)]


def _with_completion(task: Task, now: datetime) -> Task:
    if task.status != "completed":
        return replace(task, completed_at=None)
    return task if task.completed_at is not None else replace(task, completed_at=now)


def _order_tasks(tasks: List[Task], by_priority: bool) -> List[Task]:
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


class Service:
    def __init__(self, repo_factory: PersistenceFactory, from_db = True) -> None:
        self.repo_factory = repo_factory
        self.from_db = from_db
        logger.info(f"Initializing Service, from db: {from_db}")

    def get_user_names(self, user_ids: List[int]) -> List[str]:
        logger.info(f"Service: getting user names for {user_ids}")
        with self.repo_factory.create_user_repo(from_db=self.from_db) as repo:
            users = [repo.get(user_id) for user_id in user_ids]
            return [f"{user.id}-{user.name}" for user in users if user is not None]

    def create_user(self, name, uid = -1, email=None, address=None):
        logger.info(f"Service: creating user {name} with uid {uid}")
        with self.repo_factory.create_user_repo(from_db=self.from_db) as repo:
            user = User(id=uid, name=name, email=email, address=address)
            repo.create(user)
            return user

    def _item_repo(self):
        return self.repo_factory.create_item_repo(from_db=self.from_db)

    def _recurrence_repo(self):
        return self.repo_factory.create_recurrence_repo(from_db=self.from_db)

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
        recurrence_id: Optional[int] = None,
    ) -> Optional[Task]:
        """Create a task; title is required, status starts as todo."""
        _require_title(title)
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
            recurrence_id=recurrence_id,
        )
        logger.info(f"Service: creating task '{title}' for user {user_id}")
        with self._item_repo() as repo:
            return repo.create(task)

    def update_task(self, task_id: int, **fields) -> Optional[Task]:
        """Partially update a task; unchanged fields are kept and completed_at follows status."""
        if "title" in fields:
            _require_title(fields["title"])
        if "status" in fields:
            _require_choice("status", fields["status"], TASK_STATUSES)
        with self._item_repo() as repo:
            task = repo.get(task_id)
            if not isinstance(task, Task):
                logger.info(f"Service: task {task_id} not found")
                return None
            updated = _with_completion(replace(task, **fields), datetime.now())
            return repo.update(updated)

    def complete_task(self, task_id: int) -> Optional[Task]:
        return self.update_task(task_id, status="completed")

    def reopen_task(self, task_id: int) -> Optional[Task]:
        return self.update_task(task_id, status="todo")

    def list_tasks_starting(self, user_id: int, days: int, *, by_priority: bool = False) -> List[Task]:
        """Tasks starting today through the next n days, then undated tasks."""
        today = date.today()
        with self._item_repo() as repo:
            dated = _tasks_only(
                repo.search(user_id, start_datetime=_start_of(today), end_datetime=_end_of(today + timedelta(days=days)))
            )
            undated = [task for task in _tasks_only(repo.list_by_user(user_id)) if task.target_date is None]
        return _order_tasks(dated + undated, by_priority)

    def list_tasks_due_today(self, user_id: int) -> List[Task]:
        """Tasks whose deadline is today, sorted by priority."""
        today = date.today()
        with self._item_repo() as repo:
            due = _tasks_only(
                repo.search(
                    user_id,
                    start_datetime=_start_of(today),
                    end_datetime=_end_of(today),
                    date_field="deadline",
                )
            )
        return sorted(due, key=lambda task: (task.priority, task.ddl_time or time.min))

    def create_event(
        self,
        user_id: int,
        title: str,
        *,
        description: str = "",
        begin_date: Optional[date] = None,
        begin_time: Optional[time] = None,
        end_date: Optional[date] = None,
        end_time: Optional[time] = None,
        tags: Optional[List[str]] = None,
        location: Optional[str] = None,
        link: Optional[str] = None,
        recurrence_id: Optional[int] = None,
    ) -> Optional[Event]:
        """Create an event; title is required, status starts as todo."""
        _require_title(title)
        event = Event(
            title=title,
            user_id=user_id,
            description=description,
            tags=list(tags or []),
            begin_date=begin_date,
            begin_time=begin_time,
            end_date=end_date,
            end_time=end_time,
            location=location,
            link=link,
            recurrence_id=recurrence_id,
        )
        logger.info(f"Service: creating event '{title}' for user {user_id}")
        with self._item_repo() as repo:
            return repo.create(event)

    def update_event(self, event_id: int, **fields) -> Optional[Event]:
        """Partially update an event; unchanged fields are kept."""
        if "title" in fields:
            _require_title(fields["title"])
        if "status" in fields:
            _require_choice("status", fields["status"], EVENT_STATUSES)
        with self._item_repo() as repo:
            event = repo.get(event_id)
            if not isinstance(event, Event):
                logger.info(f"Service: event {event_id} not found")
                return None
            return repo.update(replace(event, **fields))

    def set_event_status(self, event_id: int, status: str) -> Optional[Event]:
        return self.update_event(event_id, status=status)

    def list_events_today(self, user_id: int) -> List[Event]:
        """Events that start today or span today, sorted by begin time."""
        today = date.today()
        with self._item_repo() as repo:
            events = [item for item in repo.list_by_user(user_id) if isinstance(item, Event)]
        active = [
            event
            for event in events
            if event.begin_date is not None and event.begin_date <= today <= (event.end_date or event.begin_date)
        ]
        return sorted(active, key=lambda event: event.begin_time or time.min)

    def create_recurrence(
        self,
        user_id: int,
        frequency: str,
        interval: int = 1,
        end_date: Optional[date] = None,
    ) -> Optional[Recurrence]:
        """Create a recurrence rule for tasks or events."""
        _require_choice("frequency", frequency, RECURRENCE_FREQUENCIES)
        if interval < 1:
            raise ValueError("interval must be at least 1")
        recurrence = Recurrence(user_id=user_id, frequency=frequency, interval=interval, end_date=end_date)
        with self._recurrence_repo() as repo:
            return repo.create(recurrence)

    def weekly_summary(self, user_id: int, reference_date: date) -> WeeklySummary:
        """Completed and unfinished tasks for the Monday-to-Sunday week containing the reference date."""
        week_start = reference_date - timedelta(days=reference_date.weekday())
        week_end = week_start + timedelta(days=6)
        with self._item_repo() as repo:
            tasks = _tasks_only(repo.list_by_user(user_id))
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
