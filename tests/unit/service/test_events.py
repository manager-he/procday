from datetime import date, timedelta

import pytest

from procday.domain.kinds import EVENT
from procday.domain.recurrence import RecurrenceRule

USER_ID = 1
TODAY = date.today()


def test_create_event_keeps_link_and_location(service):
    event = service.create(EVENT, title="Standup", location="Room 2", link="https://example.com/m")
    assert event.location == "Room 2"
    assert event.link == "https://example.com/m"


def test_set_event_status_rejects_unknown_status(service):
    event = service.create(EVENT, title="Party")
    with pytest.raises(ValueError):
        service.update(EVENT, event.id, status="cancelled")
    assert service.update(EVENT, event.id, status="missed").status == "missed"


def test_list_events_today_includes_spanning_event(service):
    spanning = service.create(EVENT, title="Trip", begin_date=TODAY - timedelta(days=1), end_date=TODAY + timedelta(days=1))
    service.create(EVENT, title="Next week", begin_date=TODAY + timedelta(days=7))
    assert [event.id for event in service.list(EVENT, match="spanning")] == [spanning.id]


def test_create_event_rejects_invalid_recurrence_rule(service):
    with pytest.raises(ValueError):
        service.create(EVENT, title="Bad", recurrence=RecurrenceRule("hourly"))
