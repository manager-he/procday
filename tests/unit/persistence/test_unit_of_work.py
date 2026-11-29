"""Units of work: one transaction that commits on success and rolls back on any error."""

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.item import Task
from procday.domain.kinds import TASK
from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory


def stored_titles(factory, user_id):
    from procday.persistence.interface import ItemQuery
    with factory.create_unit_of_work() as uow:
        return [task.title for task in uow.items.find(ItemQuery(TASK, user_id))]


def test_writes_commit_together_on_success(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        uow.items.create(Task("one", user_id=db_owner.id))
        uow.items.create(Task("two", user_id=db_owner.id))
    assert stored_titles(db_factory, db_owner.id) == ["one", "two"]


@pytest.mark.parametrize("error", [NotFoundError("gone"), RuntimeError("system failure")])
def test_every_write_rolls_back_when_the_block_raises(db_factory, db_owner, error):
    with pytest.raises(type(error)):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task("half done", user_id=db_owner.id))
            raise error
    assert stored_titles(db_factory, db_owner.id) == []


def test_the_session_is_closed_after_the_block(db_factory):
    uow = db_factory.create_unit_of_work()
    with uow:
        uow.users.create(User(None, "x"))
    assert not uow.session.in_transaction()


def test_in_memory_unit_of_work_holds_users_only():
    uow = PersistenceFactory().create_unit_of_work(from_db=False)
    for name in ("items", "tags", "recurrences"):
        with pytest.raises(NotImplementedError):
            getattr(uow, name)


def test_in_memory_unit_of_work_does_not_swallow_errors():
    with pytest.raises(ValueError):
        with PersistenceFactory().create_unit_of_work(from_db=False):
            raise ValueError("kept")


def test_each_factory_has_its_own_in_memory_users():
    first, second = PersistenceFactory(), PersistenceFactory()
    with first.create_unit_of_work(from_db=False) as uow:
        uow.users.create(User(None, "only in first"))
    with second.create_unit_of_work(from_db=False) as uow:
        assert uow.users.first() is None
