from abc import ABC, abstractmethod
from datetime import date, time
from decimal import Decimal
from typing import List, Optional, Tuple

from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.domain.summary import RecorderOverview, WeeklySummary
from procday.domain.user import User
from procday.service.validation import DEFAULT_PRIORITY


class ServiceInterface(ABC):
    @abstractmethod
    def create_user(self, name: str, uid: int = -1, email: Optional[str] = None, address: Optional[str] = None) -> User:
        raise NotImplementedError

    @abstractmethod
    def get_user_names(self, user_ids: List[int]) -> List[str]:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    def update_task(self, task_id: int, **fields) -> Optional[Task]:
        raise NotImplementedError

    @abstractmethod
    def complete_task(self, task_id: int) -> Optional[Task]:
        raise NotImplementedError

    @abstractmethod
    def reopen_task(self, task_id: int) -> Optional[Task]:
        raise NotImplementedError

    @abstractmethod
    def list_tasks_starting(self, user_id: int, days: int, *, by_priority: bool = False) -> List[Task]:
        raise NotImplementedError

    @abstractmethod
    def list_tasks_due_today(self, user_id: int) -> List[Task]:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    def update_event(self, event_id: int, **fields) -> Optional[Event]:
        raise NotImplementedError

    @abstractmethod
    def set_event_status(self, event_id: int, status: str) -> Optional[Event]:
        raise NotImplementedError

    @abstractmethod
    def list_events_today(self, user_id: int) -> List[Event]:
        raise NotImplementedError

    @abstractmethod
    def create_recurrence(
        self,
        user_id: int,
        frequency: str,
        interval: int = 1,
        end_date: Optional[date] = None,
    ) -> Optional[Recurrence]:
        raise NotImplementedError

    @abstractmethod
    def list_occurrences(self, user_id: int, start_date: date, end_date: date) -> List[Task | Event]:
        raise NotImplementedError

    @abstractmethod
    def weekly_summary(self, user_id: int, reference_date: date) -> WeeklySummary:
        raise NotImplementedError

    @abstractmethod
    def create_reminder(
        self,
        user_id: int,
        title: str,
        *,
        description: str = "",
        begin_date: Optional[date] = None,
        begin_time: Optional[time] = None,
        tags: Optional[List[str]] = None,
    ) -> Optional[Reminder]:
        raise NotImplementedError

    @abstractmethod
    def update_reminder(self, reminder_id: int, **fields) -> Optional[Reminder]:
        raise NotImplementedError

    @abstractmethod
    def finish_reminder(self, reminder_id: int) -> Optional[Reminder]:
        raise NotImplementedError

    @abstractmethod
    def reopen_reminder(self, reminder_id: int) -> Optional[Reminder]:
        raise NotImplementedError

    @abstractmethod
    def delete_reminder(self, reminder_id: int) -> Optional[Reminder]:
        raise NotImplementedError

    @abstractmethod
    def list_reminders(
        self, user_id: int, *, include_finished: bool = False, tag: Optional[str] = None
    ) -> List[Reminder]:
        raise NotImplementedError

    @abstractmethod
    def create_record(
        self,
        user_id: int,
        title: str,
        value: Decimal,
        unit: str,
        *,
        description: str = "",
        record_date: Optional[date] = None,
        record_class: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Optional[Recorder]:
        raise NotImplementedError

    @abstractmethod
    def update_record(self, record_id: int, **fields) -> Optional[Recorder]:
        raise NotImplementedError

    @abstractmethod
    def delete_record(self, record_id: int) -> Optional[Recorder]:
        raise NotImplementedError

    @abstractmethod
    def list_records(
        self, user_id: int, start_date: date, end_date: date, *, tag: Optional[str] = None
    ) -> List[Recorder]:
        raise NotImplementedError

    @abstractmethod
    def list_tags(self, user_id: int) -> List[Tuple[str, int]]:
        raise NotImplementedError

    @abstractmethod
    def rename_tag(self, user_id: int, old_name: str, new_name: str) -> int:
        raise NotImplementedError

    @abstractmethod
    def monthly_recorder_overview(self, user_id: int, year: int, month: int) -> RecorderOverview:
        raise NotImplementedError
