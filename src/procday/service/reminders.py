"""Reminder use cases: create, edit, finish, reopen, delete, and list reminders."""

from dataclasses import replace
from datetime import date, time
from typing import List, Optional

from procday.domain.item import Reminder
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext, as_kind, of_kind
from procday.service.validation import (
    REMINDER_EDITABLE_FIELDS,
    normalize_tag,
    normalize_tags,
    require_fields,
    require_time_has_date,
    require_title,
)

logger = get_logger(__name__)


class ReminderService:
    def __init__(self, ctx: ServiceContext) -> None:
        self._ctx = ctx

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
        """Create a reminder; the title is required and the date and time are optional."""
        require_title(title)
        require_time_has_date(begin_date, begin_time)
        reminder = Reminder(
            title=title,
            user_id=user_id,
            description=description,
            tags=normalize_tags(tags),
            begin_date=begin_date,
            begin_time=begin_time,
        )
        logger.info(f"Service: creating reminder '{title}' for user {user_id}")
        with self._ctx.items() as repo:
            return repo.create(reminder)

    def update_reminder(self, reminder_id: int, **fields) -> Optional[Reminder]:
        """Partially update a reminder; status changes only through finish and reopen."""
        require_fields(fields, REMINDER_EDITABLE_FIELDS)
        if "title" in fields:
            require_title(fields["title"])
        if "tags" in fields:
            fields["tags"] = normalize_tags(fields["tags"])
        with self._ctx.items() as repo:
            reminder = as_kind(repo.get(reminder_id), Reminder)
            if reminder is None:
                return None
            merged = replace(reminder, **fields)
            require_time_has_date(merged.begin_date, merged.begin_time)
            return repo.update(merged)

    def finish_reminder(self, reminder_id: int) -> Optional[Reminder]:
        return self._set_status(reminder_id, "completed")

    def reopen_reminder(self, reminder_id: int) -> Optional[Reminder]:
        return self._set_status(reminder_id, "todo")

    def delete_reminder(self, reminder_id: int) -> Optional[Reminder]:
        with self._ctx.items() as repo:
            if as_kind(repo.get(reminder_id), Reminder) is None:
                return None
            return repo.delete(reminder_id)

    def list_reminders(
        self, user_id: int, *, include_finished: bool = False, tag: Optional[str] = None
    ) -> List[Reminder]:
        """Reminders of the user; finished ones are hidden unless requested, and the tag filter is optional."""
        with self._ctx.items() as repo:
            reminders = of_kind(repo.list_by_type(user_id, "reminder"), Reminder)
        if not include_finished:
            reminders = [reminder for reminder in reminders if reminder.status != "completed"]
        if tag:
            name = normalize_tag(tag)
            reminders = [reminder for reminder in reminders if name in reminder.tags]
        return reminders

    def _set_status(self, reminder_id: int, status: str) -> Optional[Reminder]:
        with self._ctx.items() as repo:
            reminder = as_kind(repo.get(reminder_id), Reminder)
            if reminder is None:
                return None
            return repo.update(replace(reminder, status=status))
