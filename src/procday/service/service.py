from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Iterable, List, Optional

from procday.persistence.interface import UserRepository
from procday.persistence.factory import PersistenceFactory
from procday.domain.user import User
from procday.domain.item import Event, Task
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.domain.summary import WeeklySummary
from procday.logging.logging import get_logger
from procday.service.interface import ServiceInterface
from procday.service.recurrence import expand_dates, next_date_after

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


def _require_rule(frequency: str, interval: int) -> None:
    _require_choice("frequency", frequency, RECURRENCE_FREQUENCIES)
    if interval < 1:
        raise ValueError("interval must be at least 1")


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


TASK_SHARED_FIELDS = ("title", "description", "priority", "tags")
EVENT_SHARED_FIELDS = ("title", "description", "tags", "location", "link")


def _anchor(item: Task | Event) -> Optional[date]:
    return item.target_date if isinstance(item, Task) else item.begin_date


def _is_finished(item: Task | Event) -> bool:
    if isinstance(item, Task):
        return item.status == "completed"
    return item.status in ("completed", "missed")


def _template(series: List[Task | Event]) -> Optional[Task | Event]:
    dated = [item for item in series if _anchor(item) is not None]
    return min(dated, key=lambda item: (_anchor(item), item.id)) if dated else None


def _copy_on(template: Task | Event, day: date) -> Task | Event:
    """Copy of a series item moved to the given date, keeping its durations and times."""
    delta = day - _anchor(template)
    if isinstance(template, Task):
        ddl = template.ddl_date + delta if template.ddl_date is not None else None
        return replace(
            template, id=None, status="todo", completed_at=None,
            tags=list(template.tags), target_date=day, ddl_date=ddl,
        )
    end = template.end_date + delta if template.end_date is not None else None
    return replace(template, id=None, status="todo", tags=list(template.tags), begin_date=day, end_date=end)


class Service(ServiceInterface):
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

    def _series_items(self, recurrence_id: int) -> List[Task | Event]:
        with self._recurrence_repo() as repo:
            item_ids = repo.get_item_ids(recurrence_id)
        with self._item_repo() as repo:
            return [item for item in (repo.get(item_id) for item_id in item_ids) if item is not None]

    def _recurrence_rule(self, recurrence_id: int) -> Optional[RecurrenceRule]:
        with self._recurrence_repo() as repo:
            recurrence = repo.get(recurrence_id)
        if recurrence is None:
            return None
        return RecurrenceRule(recurrence.frequency, recurrence.interval, recurrence.end_date, recurrence.max_occurrences)

    def _materialize(self, series: List[Task | Event], rule: RecurrenceRule, start: date, end: date) -> None:
        """Store the series occurrences within the range that do not exist yet."""
        template = _template(series)
        if template is None:
            return
        existing = {_anchor(item) for item in series if _anchor(item) is not None}
        missing = [day for day in expand_dates(rule, _anchor(template), start, end) if day not in existing]
        if not missing:
            return
        with self._item_repo() as repo:
            for day in missing:
                repo.create(_copy_on(template, day))

    def _materialize_user(self, user_id: int, start: date, end: date) -> None:
        with self._item_repo() as repo:
            items = repo.list_by_user(user_id)
        series_by_id = {}
        for item in items:
            if item.recurrence_id is not None:
                series_by_id.setdefault(item.recurrence_id, []).append(item)
        for recurrence_id, series in series_by_id.items():
            rule = self._recurrence_rule(recurrence_id)
            if rule is not None:
                self._materialize(series, rule, start, end)

    def _create_next_occurrence(self, item: Task | Event) -> None:
        if item.recurrence_id is None or _anchor(item) is None:
            return
        rule = self._recurrence_rule(item.recurrence_id)
        series = self._series_items(item.recurrence_id)
        template = _template(series)
        if rule is None or template is None:
            return
        day = next_date_after(rule, _anchor(template), _anchor(item))
        if day is not None:
            self._materialize(series, rule, day, day)

    def _update_series(self, item: Task | Event, shared_fields: dict) -> None:
        if item.recurrence_id is None or not shared_fields:
            return
        siblings = [sibling for sibling in self._series_items(item.recurrence_id) if sibling.id != item.id]
        with self._item_repo() as repo:
            for sibling in siblings:
                repo.update(replace(sibling, **shared_fields))

    def _store_recurrence(self, user_id: int, rule: Optional[RecurrenceRule]) -> Optional[int]:
        if rule is None:
            return None
        _require_rule(rule.frequency, rule.interval)
        recurrence = Recurrence(
            user_id=user_id,
            frequency=rule.frequency,
            interval=rule.interval,
            end_date=rule.end_date,
            max_occurrences=rule.max_occurrences,
        )
        with self._recurrence_repo() as repo:
            stored = repo.create(recurrence)
        if stored is None:
            raise ValueError("recurrence could not be stored")
        return stored.id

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
            recurrence_id=self._store_recurrence(user_id, recurrence),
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
            updated = repo.update(_with_completion(replace(task, **fields), datetime.now()))
        if updated is None:
            return None
        if task.recurrence_id is not None:
            self._update_series(task, {key: value for key, value in fields.items() if key in TASK_SHARED_FIELDS})
            if _is_finished(updated) and not _is_finished(task):
                self._create_next_occurrence(updated)
        return updated

    def complete_task(self, task_id: int) -> Optional[Task]:
        return self.update_task(task_id, status="completed")

    def reopen_task(self, task_id: int) -> Optional[Task]:
        return self.update_task(task_id, status="todo")

    def list_tasks_starting(self, user_id: int, days: int, *, by_priority: bool = False) -> List[Task]:
        """Tasks starting today through the next n days, then undated tasks."""
        today = date.today()
        self._materialize_user(user_id, today, today + timedelta(days=days))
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
        recurrence: Optional[RecurrenceRule] = None,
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
            recurrence_id=self._store_recurrence(user_id, recurrence),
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
            updated = repo.update(replace(event, **fields))
        if updated is None:
            return None
        if event.recurrence_id is not None:
            self._update_series(event, {key: value for key, value in fields.items() if key in EVENT_SHARED_FIELDS})
            if _is_finished(updated) and not _is_finished(event):
                self._create_next_occurrence(updated)
        return updated

    def set_event_status(self, event_id: int, status: str) -> Optional[Event]:
        return self.update_event(event_id, status=status)

    def list_events_today(self, user_id: int) -> List[Event]:
        """Events that start today or span today, sorted by begin time."""
        today = date.today()
        self._materialize_user(user_id, today, today)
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
        _require_rule(frequency, interval)
        recurrence = Recurrence(user_id=user_id, frequency=frequency, interval=interval, end_date=end_date)
        with self._recurrence_repo() as repo:
            return repo.create(recurrence)

    def list_occurrences(self, user_id: int, start_date: date, end_date: date) -> List[Task | Event]:
        """Tasks and events dated within the range; missing recurring occurrences are created first."""
        if end_date < start_date:
            raise ValueError("end_date must not be before start_date")
        self._materialize_user(user_id, start_date, end_date)
        with self._item_repo() as repo:
            items = repo.list_by_user(user_id)
        dated = [item for item in items if _anchor(item) is not None and start_date <= _anchor(item) <= end_date]
        return sorted(dated, key=lambda item: (_anchor(item), item.id))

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
