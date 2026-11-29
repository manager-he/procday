"""Tag repository: counts per kind, rename and merge, scoped to one user."""

from decimal import Decimal

from procday.domain.item import Recorder, Task
from procday.domain.kinds import RECORD, TASK
from procday.domain.user import User


def test_tag_counts_for_all_kinds_or_one(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        uow.items.create(Task(title="t", user_id=user_id, tags=["home", "work"]))
        uow.items.create(Recorder(title="r", value=Decimal("1"), unit="USD", user_id=user_id, tags=["home"]))
        assert uow.tags.counts(user_id) == [("home", 2), ("work", 1)]
        assert uow.tags.counts(user_id, RECORD) == [("home", 1)]
        assert uow.tags.counts(user_id + 1) == []


def test_tag_rename_applies_to_every_kind(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="t", user_id=user_id, tags=["home"]))
        record = uow.items.create(Recorder(title="r", value=Decimal("1"), unit="USD", user_id=user_id, tags=["home"]))
    with db_factory.create_unit_of_work() as uow:
        assert uow.tags.rename(user_id, "home", "house") == 2
    with db_factory.create_unit_of_work() as uow:
        assert uow.items.get(task.id, TASK).tags == ["house"]
        assert uow.items.get(record.id, RECORD).tags == ["house"]
        assert uow.tags.rename(user_id, "missing", "other") == 0


def test_tag_rename_merges_into_existing_tag(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        both = uow.items.create(Task(title="both", user_id=user_id, tags=["snack", "food"]))
        snack = uow.items.create(Task(title="snack", user_id=user_id, tags=["snack"]))
        assert uow.tags.rename(user_id, "snack", "food") == 2
        assert uow.items.get(both.id, TASK).tags == ["food"]
        assert uow.items.get(snack.id, TASK).tags == ["food"]
        assert uow.tags.counts(user_id) == [("food", 2)]


def test_tag_rename_only_touches_the_users_own_tag(db_factory):
    with db_factory.create_unit_of_work() as uow:
        alice = uow.users.create(User(None, "alice"))
        bob = uow.users.create(User(None, "bob"))
        uow.items.create(Task(title="a", user_id=alice.id, tags=["home"]))
        bobs = uow.items.create(Task(title="b", user_id=bob.id, tags=["home"]))
        uow.tags.rename(alice.id, "home", "house")
        assert uow.items.get(bobs.id, TASK).tags == ["home"]
