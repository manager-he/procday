"""Reminder operations (Reminder 01-04)."""

from typing import Optional

from procday.domain.item import REMINDER_STATUSES
from procday.domain.kinds import REMINDER
from procday.service.operations.base import (
    Fields,
    Notes,
    Tags,
    Title,
    choice,
    clock,
    day,
    flag,
    item_operations,
)


class _ReminderDetails(Fields):
    description: Notes = None
    begin_date: day("Day the reminder is for.") = None
    begin_time: clock("Time of day; needs begin_date") = None
    tags: Tags = None


class CreateReminder(_ReminderDetails):
    """Create a reminder: a quick note for later, optionally for a day and time."""

    title: Title


class UpdateReminder(_ReminderDetails):
    """Change a reminder; only the fields given change and null clears a field. Set status to completed to
    finish it, or todo to reopen it."""

    title: Optional[str] = None
    status: choice(REMINDER_STATUSES, "New status.") = None


class FindReminders(Fields):
    """List open reminders, or all of them with include_finished, optionally by tag."""

    include_finished: flag("Also include finished reminders.") = None
    tag: Optional[str] = None


OPERATIONS = item_operations(REMINDER, find=FindReminders, create=CreateReminder, update=UpdateReminder)
