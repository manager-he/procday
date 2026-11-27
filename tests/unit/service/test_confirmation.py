"""Confirm 01: sensitive requests wait for confirmation; nothing changes until confirmed."""

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from procday.domain.errors import ConfirmationRequired, NotFoundError
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.persistence.factory import PersistenceFactory
from procday.service.clock import Clock
from procday.service.service import Service
from procday.service.topics import TAGS

START = date(2026, 3, 2)


class MovableClock(Clock):
    def __init__(self) -> None:
        self.at = datetime(2026, 3, 2, 9, 0)

    def now(self) -> datetime:
        return self.at


@pytest.fixture
def clock():
    return MovableClock()


@pytest.fixture
def confirming(clock):
    """A service with confirmations on, as the console builds it."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, clock=clock, confirmations=True)
    service.set_up_user("Tester")
    return service


def ask(call) -> ConfirmationRequired:
    with pytest.raises(ConfirmationRequired) as raised:
        call()
    return raised.value


@pytest.mark.parametrize("kind, fields", [
    (TASK, {"title": "Task"}),
    (EVENT, {"title": "Event"}),
    (REMINDER, {"title": "Reminder"}),
    (RECORD, {"title": "Record", "value": Decimal("1"), "unit": "USD"}),
])
def test_delete_waits_for_confirmation(confirming, kind, fields):
    item = confirming.create(kind, **fields)

    pending = ask(lambda: confirming.delete(kind, item.id))

    assert pending.message == f"Delete {kind.label} {item.id} '{fields['title']}'?"
    assert confirming.get(kind, item.id).title == fields["title"]
    assert confirming.confirm(pending.token).id == item.id
    with pytest.raises(NotFoundError):
        confirming.get(kind, item.id)


def test_delete_of_missing_item_fails_before_asking(confirming):
    with pytest.raises(NotFoundError):
        confirming.delete(TASK, 99)


def test_token_works_once(confirming):
    item = confirming.create(REMINDER, title="Once")
    pending = ask(lambda: confirming.delete(REMINDER, item.id))
    confirming.confirm(pending.token)

    with pytest.raises(NotFoundError):
        confirming.confirm(pending.token)


def test_token_expires(confirming, clock):
    item = confirming.create(REMINDER, title="Later")
    pending = ask(lambda: confirming.delete(REMINDER, item.id))
    clock.at += timedelta(minutes=6)

    with pytest.raises(NotFoundError):
        confirming.confirm(pending.token)
    assert confirming.get(REMINDER, item.id).title == "Later"


def test_unknown_token_is_not_found(confirming):
    with pytest.raises(NotFoundError):
        confirming.confirm("nope")


def test_plain_calls_do_not_ask(confirming):
    item = confirming.create(TASK, title="Plain", target_date=START)

    assert confirming.update(TASK, item.id, title="Renamed", priority=1).title == "Renamed"
    assert confirming.rename_tag("missing", "other") == 0


def test_rename_into_existing_tag_asks(confirming):
    confirming.create(REMINDER, title="One", tags=["snack"])
    confirming.create(REMINDER, title="Two", tags=["snack", "food"])

    pending = ask(lambda: confirming.rename_tag("snack", "food"))

    assert pending.message == "Rename tag 'snack' into existing tag 'food'? 2 items will move."
    assert dict(confirming.report(TAGS))["snack"] == 2
    assert confirming.confirm(pending.token) == 2
    assert confirming.report(TAGS) == [("food", 2)]


def test_rename_to_new_tag_does_not_ask(confirming):
    confirming.create(REMINDER, title="One", tags=["snack"])

    assert confirming.rename_tag("snack", "treat") == 1


def recurring_task(service):
    task = service.create(TASK, title="Standup", target_date=START, recurrence=RecurrenceRule("daily"))
    service.list(TASK, start=START, end=START + timedelta(days=2))
    return task


def test_series_wide_edit_asks(confirming):
    task = recurring_task(confirming)

    pending = ask(lambda: confirming.update(TASK, task.id, title="Daily sync"))

    assert pending.message == "Change title on all 3 tasks in the series?"
    assert all(t.title == "Standup" for t in confirming.list(TASK, start=START, end=START + timedelta(days=2)))
    confirming.confirm(pending.token)
    assert all(t.title == "Daily sync" for t in confirming.list(TASK, start=START, end=START + timedelta(days=2)))


def test_series_edit_of_own_or_unchanged_fields_does_not_ask(confirming):
    task = recurring_task(confirming)

    assert confirming.update(TASK, task.id, title="Standup", description="", tags=[],
                             status="completed").status == "completed"


def test_recurring_event_shared_edit_asks(confirming):
    event = confirming.create(EVENT, title="Gym", begin_date=START, recurrence=RecurrenceRule("weekly"))
    confirming.list(EVENT, start=START, end=START + timedelta(days=7))

    pending = ask(lambda: confirming.update(EVENT, event.id, location="Club"))

    assert pending.message == "Change location on all 2 events in the series?"


def test_confirmations_are_off_by_default(service):
    item = service.create(REMINDER, title="Gone")

    service.delete(REMINDER, item.id)

    with pytest.raises(NotFoundError):
        service.get(REMINDER, item.id)
