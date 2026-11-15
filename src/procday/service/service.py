from typing import List, Optional, Tuple

from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.recurrence import Recurrence
from procday.domain.summary import RecorderOverview, WeeklySummary
from procday.domain.user import User
from procday.logging.logging import get_logger
from procday.persistence.factory import PersistenceFactory
from procday.service.context import ServiceContext
from procday.service.events import EventService
from procday.service.interface import ServiceInterface
from procday.service.records import RecordService
from procday.service.reminders import ReminderService
from procday.service.series import SeriesService
from procday.service.summary import SummaryService
from procday.service.tasks import TaskService
from procday.service.users import UserService

logger = get_logger(__name__)


class Service(ServiceInterface):
    """Public entry point; each call is delegated to the service module that owns it."""

    def __init__(self, repo_factory: PersistenceFactory, from_db: bool = True) -> None:
        self.repo_factory = repo_factory
        self.from_db = from_db
        ctx = ServiceContext(repo_factory, from_db)
        series = SeriesService(ctx)
        self._series = series
        self._users = UserService(ctx)
        self._tasks = TaskService(ctx, series)
        self._events = EventService(ctx, series)
        self._reminders = ReminderService(ctx)
        self._records = RecordService(ctx)
        self._summary = SummaryService(ctx, self._records)
        logger.info(f"Initializing Service, from db: {from_db}")

    def create_user(self, *args, **kwargs) -> User:
        return self._users.create_user(*args, **kwargs)

    def get_user_names(self, *args, **kwargs) -> List[str]:
        return self._users.get_user_names(*args, **kwargs)

    def create_task(self, *args, **kwargs) -> Optional[Task]:
        return self._tasks.create_task(*args, **kwargs)

    def update_task(self, *args, **kwargs) -> Optional[Task]:
        return self._tasks.update_task(*args, **kwargs)

    def complete_task(self, *args, **kwargs) -> Optional[Task]:
        return self._tasks.complete_task(*args, **kwargs)

    def reopen_task(self, *args, **kwargs) -> Optional[Task]:
        return self._tasks.reopen_task(*args, **kwargs)

    def list_tasks_starting(self, *args, **kwargs) -> List[Task]:
        return self._tasks.list_tasks_starting(*args, **kwargs)

    def list_tasks_due_today(self, *args, **kwargs) -> List[Task]:
        return self._tasks.list_tasks_due_today(*args, **kwargs)

    def create_event(self, *args, **kwargs) -> Optional[Event]:
        return self._events.create_event(*args, **kwargs)

    def update_event(self, *args, **kwargs) -> Optional[Event]:
        return self._events.update_event(*args, **kwargs)

    def set_event_status(self, *args, **kwargs) -> Optional[Event]:
        return self._events.set_event_status(*args, **kwargs)

    def list_events_today(self, *args, **kwargs) -> List[Event]:
        return self._events.list_events_today(*args, **kwargs)

    def create_recurrence(self, *args, **kwargs) -> Optional[Recurrence]:
        return self._series.create_recurrence(*args, **kwargs)

    def list_occurrences(self, *args, **kwargs) -> List[Task | Event]:
        return self._series.list_occurrences(*args, **kwargs)

    def weekly_summary(self, *args, **kwargs) -> WeeklySummary:
        return self._summary.weekly_summary(*args, **kwargs)

    def create_reminder(self, *args, **kwargs) -> Optional[Reminder]:
        return self._reminders.create_reminder(*args, **kwargs)

    def update_reminder(self, *args, **kwargs) -> Optional[Reminder]:
        return self._reminders.update_reminder(*args, **kwargs)

    def finish_reminder(self, *args, **kwargs) -> Optional[Reminder]:
        return self._reminders.finish_reminder(*args, **kwargs)

    def reopen_reminder(self, *args, **kwargs) -> Optional[Reminder]:
        return self._reminders.reopen_reminder(*args, **kwargs)

    def delete_reminder(self, *args, **kwargs) -> Optional[Reminder]:
        return self._reminders.delete_reminder(*args, **kwargs)

    def list_reminders(self, *args, **kwargs) -> List[Reminder]:
        return self._reminders.list_reminders(*args, **kwargs)

    def create_record(self, *args, **kwargs) -> Optional[Recorder]:
        return self._records.create_record(*args, **kwargs)

    def update_record(self, *args, **kwargs) -> Optional[Recorder]:
        return self._records.update_record(*args, **kwargs)

    def delete_record(self, *args, **kwargs) -> Optional[Recorder]:
        return self._records.delete_record(*args, **kwargs)

    def list_records(self, *args, **kwargs) -> List[Recorder]:
        return self._records.list_records(*args, **kwargs)

    def list_tags(self, *args, **kwargs) -> List[Tuple[str, int]]:
        return self._records.list_tags(*args, **kwargs)

    def rename_tag(self, *args, **kwargs) -> int:
        return self._records.rename_tag(*args, **kwargs)

    def monthly_recorder_overview(self, *args, **kwargs) -> RecorderOverview:
        return self._summary.monthly_recorder_overview(*args, **kwargs)


