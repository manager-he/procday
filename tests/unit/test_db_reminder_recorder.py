from dataclasses import replace
from decimal import Decimal

import pytest

from procday.domain.item import Recorder, Reminder
from procday.domain.kinds import RECORD, REMINDER
from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory
from procday.persistence.interface import ItemQuery


@pytest.fixture
def factory():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return factory


def make_user(factory, name):
    with factory.create_unit_of_work() as uow:
        return uow.users.create(User(None, name))


def test_reminder_round_trip_and_status_update(factory):
    user = make_user(factory, "gene")
    with factory.create_unit_of_work() as uow:
        created = uow.items.create(Reminder(title="Buy fruit", user_id=user.id, tags=["shopping"]))
        assert isinstance(created, Reminder)
        assert created.begin_date is None
        assert created.begin_time is None
        assert created.status == "todo"
        assert created.tags == ["shopping"]

        done = uow.items.update(replace(created, status="completed"))
        assert done.status == "completed"


def test_recorder_round_trip_keeps_decimal_and_default_class(factory):
    user = make_user(factory, "gene")
    with factory.create_unit_of_work() as uow:
        created = uow.items.create(
            Recorder(title="Lunch", value=Decimal("12.50"), unit="USD", user_id=user.id, tags=["food"])
        )
        assert isinstance(created, Recorder)
        assert created.value == Decimal("12.50")
        assert created.unit == "USD"
        assert created.record_class == "daily record"
        assert created.tags == ["food"]


def test_find_separates_reminders_and_recorders(factory):
    user = make_user(factory, "gene")
    with factory.create_unit_of_work() as uow:
        uow.items.create(Reminder(title="Call mom", user_id=user.id))
        uow.items.create(Recorder(title="Bus", value=Decimal("5"), unit="USD", user_id=user.id))

        reminders = uow.items.find(ItemQuery(REMINDER, user.id))
        recorders = uow.items.find(ItemQuery(RECORD, user.id))
        assert [type(item) for item in reminders] == [Reminder]
        assert [type(item) for item in recorders] == [Recorder]


def test_same_tag_name_is_allowed_for_different_users(factory):
    first = make_user(factory, "alice")
    second = make_user(factory, "bob")
    with factory.create_unit_of_work() as uow:
        a = uow.items.create(Recorder(title="Lunch", value=Decimal("1"), unit="USD", user_id=first.id, tags=["food"]))
        b = uow.items.create(Recorder(title="Dinner", value=Decimal("2"), unit="USD", user_id=second.id, tags=["food"]))
        assert a.tags == ["food"]
        assert b.tags == ["food"]
