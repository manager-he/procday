"""PersistenceFactory: engine setup, non-destructive schema creation and upgrade, and what it logs."""

import logging

import pytest
from sqlalchemy import create_engine, inspect, text

from procday.database.dbmodel import Base
from procday.domain.item import Task
from procday.domain.kinds import TASK
from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory
from tests.known_issues import known_issue


def file_factory(path, **options):
    factory = PersistenceFactory()
    factory.config_db(f"sqlite:///{path}", **options)
    return factory


def test_reopening_a_database_keeps_its_data(tmp_path):
    with file_factory(tmp_path / "p.db").create_unit_of_work() as uow:
        owner = uow.users.create(User(None, "kept"))
        task = uow.items.create(Task("kept", user_id=owner.id))
    with file_factory(tmp_path / "p.db").create_unit_of_work() as uow:
        assert uow.items.get(task.id, TASK).title == "kept"


def test_clean_mode_starts_from_an_empty_database(tmp_path):
    with file_factory(tmp_path / "p.db").create_unit_of_work() as uow:
        uow.users.create(User(None, "dropped"))
    with file_factory(tmp_path / "p.db", clean_mode=True).create_unit_of_work() as uow:
        assert uow.users.first() is None


def test_config_db_adds_the_anchor_column_to_an_old_database(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE recurrence DROP COLUMN anchor_date"))
    engine.dispose()
    PersistenceFactory().config_db(url)
    columns = {column["name"] for column in inspect(create_engine(url)).get_columns("recurrence")}
    assert "anchor_date" in columns


def test_in_memory_database_is_one_database_for_every_unit_of_work():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    with factory.create_unit_of_work() as uow:
        uow.users.create(User(None, "shared"))
    with factory.create_unit_of_work() as uow:
        assert uow.users.first().name == "shared"


@known_issue("Database URL with password is logged")
def test_the_database_password_is_not_logged(caplog):
    caplog.set_level(logging.DEBUG, logger="procday")
    with pytest.raises(Exception):  # Nothing listens on port 1; the URL is logged before connecting.
        PersistenceFactory().config_db("mysql+pymysql://planner:s3cret-pass@127.0.0.1:1/procday")
    assert "s3cret-pass" not in caplog.text
