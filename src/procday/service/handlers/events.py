"""Event handler: create, edit, set status, and list events."""

from datetime import time
from typing import Any, List, Mapping, Optional

from procday.domain.item import Event
from procday.domain.kinds import EVENT
from procday.persistence.interface import ItemQuery, UnitOfWork
from procday.service.clock import Clock
from procday.service.handlers.base import (
    ItemHandler,
    check_not_before,
    check_time_has_date,
)
from procday.service.handlers.series import Series
from procday.service.requests import Request

EVENT_SHARED_FIELDS = ("title", "description", "tags", "location", "link")


class EventHandler(ItemHandler[Event]):
    """List filters: start/end (default today) and match="starting" (begins in the window) or
    "spanning" (runs across any day of it). Recurring occurrences in the window are created first.
    """

    topic = EVENT

    def __init__(self, clock: Clock, series: Series) -> None:
        self._clock = clock
        self._series = series

    def _build(self, uow: UnitOfWork, user_id: int, fields: Mapping[str, Any]) -> Event:
        values = dict(fields)
        rule = values.pop("recurrence", None)
        return Event(user_id=user_id, **values, recurrence_id=self._series.store_rule(
            uow, user_id, rule, values.get("begin_date"), "begin_date"))

    def _check_item(self, item: Event) -> None:
        check_time_has_date("begin", item.begin_date, item.begin_time)
        check_time_has_date("end", item.end_date, item.end_time)
        check_not_before("end", "begin", (item.begin_date, item.begin_time), (item.end_date, item.end_time))

    def _remove(self, request: Request[Event], uow: UnitOfWork, item: Event) -> Event:
        if item.recurrence_id is None:
            return super()._remove(request, uow, item)
        return self._series.cancel(uow, item)

    def _store_update(self, uow: UnitOfWork, before: Event, after: Event) -> Event:
        return self._series.store_edit(uow, before, after)

    def _update_question(self, uow: UnitOfWork, item: Event, changes: Mapping[str, Any]) -> Optional[str]:
        return self._series.edit_question(uow, item, changes, EVENT_SHARED_FIELDS)

    def _after_update(self, uow: UnitOfWork, before: Event, after: Event, changes: Mapping[str, Any]) -> None:
        self._series.after_edit(uow, before, after, changes, EVENT_SHARED_FIELDS)

    def _list(self, request: Request[Event], uow: UnitOfWork) -> List[Event]:
        today = self._clock.today()
        start = request.values.get("start", today)
        end = request.values.get("end", today)
        match = "overlaps" if request.values.get("match") == "spanning" else "within"
        self._series.materialize(uow, EVENT, request.user_id, start, end)
        events = uow.items.find(ItemQuery(EVENT, request.user_id, start=start, end=end, match=match))
        return sorted(events, key=lambda event: (event.begin_date, event.begin_time or time.min, event.id))
