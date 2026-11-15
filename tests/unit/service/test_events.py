from datetime import date, timedelta

import pytest

from procday.domain.item import Event
from procday.domain.recurrence import RecurrenceRule
from procday.service.events import spans

USER_ID = 1
TODAY = date.today()


def test_create_event_keeps_link_and_location(service):
    event = service.create_event(USER_ID, "Standup", location="Room 2", link="https://example.com/m")
    assert event.location == "Room 2"
    assert event.link == "https://example.com/m"


def test_set_event_status_rejects_unknown_status(service):
    event = service.create_event(USER_ID, "Party")
    with pytest.raises(ValueError):
        service.set_event_status(event.id, "cancelled")
    assert service.set_event_status(event.id, "missed").status == "missed"


def test_list_events_today_includes_spanning_event(service):
    spanning = service.create_event(
        USER_ID, "Trip", begin_date=TODAY - timedelta(days=1), end_date=TODAY + timedelta(days=1)
    )
    service.create_event(USER_ID, "Next week", begin_date=TODAY + timedelta(days=7))
    assert [event.id for event in service.list_events_today(USER_ID)] == [spanning.id]


def test_create_event_rejects_invalid_recurrence_rule(service):
    with pytest.raises(ValueError):
        service.create_event(USER_ID, "Bad", recurrence=RecurrenceRule("hourly"))


def test_spans_includes_days_inside_event_range():
    event = Event(title="Trip", begin_date=date(2026, 3, 2), end_date=date(2026, 3, 4))
    assert spans(event, date(2026, 3, 3))
    assert not spans(event, date(2026, 3, 5))


def test_spans_is_false_for_undated_event():
    assert not spans(Event(title="undated"), TODAY)
