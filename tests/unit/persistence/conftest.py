"""Fixtures for repository tests: an in-memory SQLite factory and one stored user who owns items."""


import pytest

from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory


@pytest.fixture
def db_factory():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return factory


@pytest.fixture
def db_owner(db_factory):
    with db_factory.create_unit_of_work() as uow:
        return uow.users.create(User(None, "item-owner"))
