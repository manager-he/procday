"""Event use cases: create, edit, set status, and list events."""

from dataclasses import replace
from datetime import date, time
from typing import List, Optional

from procday.domain.item import Event
from procday.domain.recurrence import RecurrenceRule
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext, find_kind, of_kind
from procday.service.series import SeriesService
from procday.service.validation import EVENT_STATUSES, require_choice, require_title

logger = get_logger(__name__)

EVENT_SHARED_FIELDS = ("title", "description", "tags", "location", "link")


def spans(event: Event, day: date) -> bool:
    """True when the event starts on the day or runs across it."""
    return event.begin_date is not None and event.begin_date <= day <= (event.end_date or event.begin_date)


class EventService:
    def __init__(self, ctx: ServiceContext, series: SeriesService) -> None:
        self._ctx = ctx
        self._series = series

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
    ) -> Event:
        """Create an event; title is required, status starts as todo."""
        require_title(title)
        logger.info(f"Service: creating event '{title}' for user {user_id}")
        with self._ctx.unit_of_work() as uow:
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
                recurrence_id=self._series.store_rule(uow, user_id, recurrence),
            )
            return uow.items.create(event)

    def update_event(self, event_id: int, **fields) -> Event:
        """Partially update an event; unchanged fields are kept."""
        if "title" in fields:
            require_title(fields["title"])
        if "status" in fields:
            require_choice("status", fields["status"], EVENT_STATUSES)
        with self._ctx.unit_of_work() as uow:
            event = find_kind(uow.items.get(event_id), Event, f"event {event_id}")
            updated = uow.items.update(replace(event, **fields))
            self._series.after_edit(uow, event, updated, fields, EVENT_SHARED_FIELDS)
        return updated

    def set_event_status(self, event_id: int, status: str) -> Event:
        return self.update_event(event_id, status=status)

    def list_events_today(self, user_id: int) -> List[Event]:
        """Events that start today or span today, sorted by begin time."""
        today = self._ctx.today()
        with self._ctx.unit_of_work() as uow:
            self._series.materialize_user(uow, user_id, today, today)
            events = of_kind(uow.items.list_spanning(user_id, today, today, ("event",)), Event)
        return sorted(events, key=lambda event: event.begin_time or time.min)
