"""Event operations (Event 01-04, Recurrence 01)."""

from typing import Optional

from procday.domain.item import EVENT_STATUSES
from procday.domain.kinds import EVENT
from procday.service.operations.base import (
    Fields,
    Notes,
    Recurrence,
    Tags,
    Title,
    choice,
    clock,
    day,
    item_operations,
)
from procday.service.vocabulary import EVENT_MATCHES


class _EventDetails(Fields):
    description: Notes = None
    begin_date: day("Start day.") = None
    begin_time: clock("Start time of day; needs begin_date") = None
    end_date: day("End day.") = None
    end_time: clock("End time of day") = None
    tags: Tags = None
    location: Optional[str] = None
    link: Optional[str] = None


class CreateEvent(_EventDetails):
    """Create a calendar event with an optional time range, location, link, and repeat rule."""

    title: Title
    recurrence: Optional[Recurrence] = None


class UpdateEvent(_EventDetails):
    """Change an event; only the fields given change and null clears a field. The status can be todo,
    in progress, completed, or missed."""

    title: Optional[str] = None
    status: choice(EVENT_STATUSES, "New status.") = None


class FindEvents(Fields):
    """Find events that start in, or run during, a date window (default today). Use it to get an event's
    id before changing the event."""

    start: day("First day of the window.") = None
    end: day("Last day of the window, inclusive.") = None
    match: choice(EVENT_MATCHES, "starting: events that start in the window; "
                                 "spanning: events running at any time in it.") = None


OPERATIONS = item_operations(EVENT, find=FindEvents, create=CreateEvent, update=UpdateEvent)
