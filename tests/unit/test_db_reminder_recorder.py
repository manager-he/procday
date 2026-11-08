from dataclasses import replace
from decimal import Decimal

import pytest

from procday.domain.item import Recorder, Reminder
from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory


@pytest.fixture
def factory():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return factory


def make_user(factory, name):
    with factory.create_user_repo() as repository:
        return repository.create(User(0, name))


def test_reminder_round_trip_and_status_update(factory):
    user = make_user(factory, "gene")
    repo = factory.create_item_repo()
    with repo:
        created = repo.create(Reminder(title="Buy fruit", user_id=user.id, tags=["shopping"]))
        assert isinstance(created, Reminder)
        assert created.begin_date is None
        assert created.begin_time is None
        assert created.status == "todo"
        assert created.tags == ["shopping"]

        done = repo.update(replace(created, status="completed"))
        assert done is not None
        assert done.status == "completed"


def test_recorder_round_trip_keeps_decimal_and_default_class(factory):
    user = make_user(factory, "gene")
    repo = factory.create_item_repo()
    with repo:
        created = repo.create(
            Recorder(title="Lunch", value=Decimal("12.50"), unit="USD", user_id=user.id, tags=["food"])
        )
        assert isinstance(created, Recorder)
        assert created.value == Decimal("12.50")
        assert created.unit == "USD"
        assert created.record_class == "daily record"
        assert created.tags == ["food"]


def test_list_by_type_separates_reminders_and_recorders(factory):
    user = make_user(factory, "gene")
    repo = factory.create_item_repo()
    with repo:
        repo.create(Reminder(title="Call mom", user_id=user.id))
        repo.create(Recorder(title="Bus", value=Decimal("5"), unit="USD", user_id=user.id))

        reminders = repo.list_by_type(user.id, "reminder")
        recorders = repo.list_by_type(user.id, "recorder")
        assert [type(item) for item in reminders] == [Reminder]
        assert [type(item) for item in recorders] == [Recorder]
        assert len(repo.list_by_user(user.id)) == 2


def test_same_tag_name_is_allowed_for_different_users(factory):
    first = make_user(factory, "alice")
    second = make_user(factory, "bob")
    repo = factory.create_item_repo()
    with repo:
        a = repo.create(Recorder(title="Lunch", value=Decimal("1"), unit="USD", user_id=first.id, tags=["food"]))
        b = repo.create(Recorder(title="Dinner", value=Decimal("2"), unit="USD", user_id=second.id, tags=["food"]))
        assert a is not None and b is not None
        assert a.tags == ["food"]
        assert b.tags == ["food"]
