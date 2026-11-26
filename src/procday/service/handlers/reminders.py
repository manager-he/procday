"""Reminder handler: create, edit, finish, reopen, delete, and list reminders."""

from datetime import date, time
from typing import Any, List, Mapping

from procday.domain.item import FINISHED_STATUSES, Reminder
from procday.domain.kinds import REMINDER
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.handlers.base import ItemHandler, check_time_has_date
from procday.service.requests import Request


def _reminder_order(reminder: Reminder) -> tuple:
    """Open before finished, then by date and time, undated last."""
    dated = reminder.begin_date is not None
    return (reminder.status in FINISHED_STATUSES, not dated, reminder.begin_date or date.min,
            reminder.begin_time or time.min, reminder.id)


class ReminderHandler(ItemHandler[Reminder]):
    """List filters: include_finished (default false) and tag. Listed open first, then by date and time."""

    topic = REMINDER

    def _check_item(self, item: Reminder) -> None:
        check_time_has_date("begin", item.begin_date, item.begin_time)

    def _build(self, uow: UnitOfWork, user_id: int, fields: Mapping[str, Any]) -> Reminder:
        return Reminder(user_id=user_id, **fields)

    def _list(self, request: Request[Reminder], uow: UnitOfWork) -> List[Reminder]:
        statuses = None if request.values.get("include_finished", False) else ("todo",)
        reminders = uow.items.find(ItemQuery(REMINDER, request.user_id, statuses=statuses, tag=request.values.get("tag")))
        return sorted(reminders, key=_reminder_order)
