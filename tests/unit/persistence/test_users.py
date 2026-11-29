"""User repositories (SQL and in-memory): create, get, first, and id conflicts."""


import pytest

from procday.domain.errors import ConflictError
from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory
from tests.conftest import MYSQL_URL, requires_mysql


@pytest.fixture(params=[
    User(None, "alice", "alice@mail.com", "pittsburgh, PA"),
    User(77, "bob", "bob@gmail.com", "pittsburgh, PA"),
])
def user(request):
    yield request.param


@pytest.fixture(params=["memory", "sqlite", pytest.param("mysql", marks=requires_mysql)])
def user_uow(request):
    if request.param == "memory":
        return PersistenceFactory().create_unit_of_work(from_db=False)
    factory = PersistenceFactory()
    factory.config_db("sqlite://" if request.param == "sqlite" else MYSQL_URL, clean_mode=True)
    return factory.create_unit_of_work(from_db=True)


def test_user_create(user_uow, user: User):
    with user_uow as uow:
        created_user = uow.users.create(user)
    assert created_user.id is not None
    if user.id is not None:
        assert created_user.id == user.id
    assert created_user.name == user.name
    assert created_user.address == user.address
    assert created_user.email == user.email


def test_user_repository_get_and_first(db_factory):
    with db_factory.create_unit_of_work() as uow:
        alice = uow.users.create(User(None, "alice", "alice@example.com"))
        bob = uow.users.create(User(None, "bob"))
        fetched = uow.users.get(alice.id)
        assert fetched is not None
        assert (fetched.name, fetched.email) == ("alice", "alice@example.com")
        assert uow.users.get(bob.id).name == "bob"
        assert uow.users.first().id == alice.id


def test_memory_user_repository_assigns_ids_and_finds_first():
    with PersistenceFactory().create_unit_of_work(from_db=False) as uow:
        first = uow.users.create(User(None, "carol"))
        second = uow.users.create(User(None, "dave"))
        assert second.id == first.id + 1
        assert uow.users.first() is first
        assert uow.users.get(second.id).name == "dave"
        with pytest.raises(ConflictError):
            uow.users.create(User(first.id, "again"))


def test_user_create_rejects_existing_id(db_factory):
    with db_factory.create_unit_of_work() as uow:
        created = uow.users.create(User(None, "alice"))
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.users.create(User(created.id, "alice again"))
