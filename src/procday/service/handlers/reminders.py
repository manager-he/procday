"""Reminder handler: create, edit, finish, reopen, delete, and list reminders."""

from typing import Any, List, Mapping

from procday.domain.item import Reminder
from procday.domain.kinds import REMINDER
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.handlers.base import ItemHandler, check_time_has_date
from procday.service.requests import Request


class ReminderHandler(ItemHandler[Reminder]):
    """List filters: include_finished (default false) and tag."""

    topic = REMINDER

    def _check_item(self, item: Reminder) -> None:
        check_time_has_date("begin", item.begin_date, item.begin_time)

    def _build(self, uow: UnitOfWork, user_id: int, fields: Mapping[str, Any]) -> Reminder:
        return Reminder(user_id=user_id, **fields)

    def _list(self, request: Request[Reminder], uow: UnitOfWork) -> List[Reminder]:
        statuses = None if request.values.get("include_finished", False) else ("todo",)
        return uow.items.find(ItemQuery(REMINDER, request.user_id, statuses=statuses, tag=request.values.get("tag")))
