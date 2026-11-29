"""The single user (Profile 01): set up once, looked up on start, and required before any item call."""

import pytest

from procday.domain.errors import ConflictError, InvalidInputError, NotFoundError
from procday.domain.kinds import TASK
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service
from tests.known_issues import known_issue


@pytest.fixture
def fresh(factory):
    """A service on an empty database: no user yet."""
    return Service(factory)


def test_there_is_no_user_before_setup(fresh):
    assert fresh.user() is None
    with pytest.raises(NotFoundError, match="no user"):
        fresh.list(TASK)


def test_set_up_stores_the_profile_and_items_then_work(fresh):
    user = fresh.set_up_user("Ada", "ada@example.com", "Pittsburgh")
    assert (user.name, user.email, user.address) == ("Ada", "ada@example.com", "Pittsburgh")
    assert fresh.user().id == user.id
    assert fresh.create(TASK, title="first").user_id == user.id


def test_the_user_is_set_up_only_once(fresh):
    fresh.set_up_user("Ada")
    with pytest.raises(ConflictError):
        fresh.set_up_user("Eve")
    assert fresh.user().name == "Ada"


def test_a_new_service_on_the_same_database_finds_the_user(factory, fresh):
    fresh.set_up_user("Ada")
    task = fresh.create(TASK, title="kept")
    again = Service(factory)
    assert again.get(TASK, task.id).title == "kept"


def test_set_up_in_memory():
    service = Service(PersistenceFactory(), from_db=False)
    user = service.set_up_user("name1")
    assert service.user().id == user.id


@known_issue("User name is not validated")
@pytest.mark.parametrize("name", ["", "   ", None, "n" * 10_000, 42])
def test_a_bad_name_is_invalid_input(fresh, name):
    with pytest.raises(InvalidInputError):
        fresh.set_up_user(name)
    assert fresh.user() is None
