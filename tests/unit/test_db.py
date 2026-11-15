import pytest
from datetime import date, datetime, time
from sqlalchemy import event

from procday.domain.errors import ConflictError, InvalidInputError, NotFoundError
from procday.persistence.factory import PersistenceFactory
from procday.domain.user import User
from procday.domain.item import Event, Task
from procday.domain.recurrence import Recurrence


@pytest.fixture(params=[
    User(0, "alice", "alice@mail.com", "pittsburgh, PA"),
    User(-1, "bob", "bob@gmail.com", "pittsburgh, PA")
])
def user(request):
    yield request.param


@pytest.fixture(params=["memory", "sqlite", "mysql"])
def user_uow(request):
    db_type = request.param
    if db_type == "memory":
        return PersistenceFactory().create_unit_of_work(from_db=False)
    url = "sqlite://" if db_type == "sqlite" else "mysql+pymysql://root:procnow@localhost:3306/test_db"
    factory = PersistenceFactory()
    factory.config_db(url, clean_mode=True, echo=True)
    return factory.create_unit_of_work(from_db=True)


@pytest.fixture
def db_factory():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return factory


@pytest.fixture
def db_owner(db_factory):
    with db_factory.create_unit_of_work() as uow:
        return uow.users.create(User(0, "item-owner"))


def test_user_create(user_uow, user: User):
    with user_uow as uow:
        created_user = uow.users.create(user)
    assert created_user.name == user.name
    assert created_user.address == user.address
    assert created_user.email == user.email

def test_user_repository_crud(db_factory):
    with db_factory.create_unit_of_work() as uow:
        repository = uow.users
        created = repository.create(User(0, "alice", "alice@example.com"))
        assert created is not None
        fetched = repository.get(created.id)
        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.name == "alice"
        assert fetched.email == "alice@example.com"

        updated = User(created.id, "alice-updated", "updated@example.com")
        result = repository.update(updated)
        assert result is not None
        assert result.name == "alice-updated"
        assert result.email == "updated@example.com"
        fetched = repository.get(created.id)
        assert fetched is not None
        assert fetched.name == "alice-updated"
        assert fetched.email == "updated@example.com"

        deleted = repository.delete(created.id)
        assert deleted is not None
        assert deleted.id == created.id
        assert deleted.name == "alice-updated"
        assert repository.get(created.id) is None


def test_task_repository_crud(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        repository = uow.items
        created = repository.create(
            Task(
                title="Review notes",
                user_id=user_id,
                target_date=date(2026, 10, 26),
                target_time=time(9, 0),
                tags=["work"],
            )
        )
        assert isinstance(created, Task)
        fetched = repository.get(created.id)
        assert isinstance(fetched, Task)
        assert fetched.id == created.id
        assert fetched.title == "Review notes"
        assert fetched.target_date == date(2026, 10, 26)
        assert fetched.target_time == time(9, 0)
        assert fetched.tags == ["work"]

        updated = Task(
            id=created.id,
            user_id=user_id,
            title="Review updated notes",
            status="completed",
            priority=1,
            tags=["school"],
            target_date=date(2026, 10, 27),
            ddl_time=time(12, 0),
        )
        result = repository.update(updated)
        assert isinstance(result, Task)
        assert result.title == "Review updated notes"
        assert result.status == "completed"
        assert result.priority == 1
        assert result.target_date == date(2026, 10, 27)
        assert result.ddl_time == time(12, 0)
        assert result.tags == ["school"]
        fetched = repository.get(created.id)
        assert isinstance(fetched, Task)
        assert fetched.title == "Review updated notes"
        assert fetched.status == "completed"

        deleted = repository.delete(created.id)
        assert isinstance(deleted, Task)
        assert deleted.id == created.id
        assert deleted.title == "Review updated notes"
        assert repository.get(created.id) is None


def test_event_repository_crud(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        repository = uow.items
        created = repository.create(
            Event(
                title="Study group",
                user_id=user_id,
                begin_date=date(2026, 10, 26),
                begin_time=time(14, 0),
                location="Library",
                tags=["school"],
            )
        )
        assert isinstance(created, Event)
        fetched = repository.get(created.id)
        assert isinstance(fetched, Event)
        assert fetched.id == created.id
        assert fetched.title == "Study group"
        assert fetched.begin_date == date(2026, 10, 26)
        assert fetched.begin_time == time(14, 0)
        assert fetched.location == "Library"
        assert fetched.tags == ["school"]

        updated = Event(
            id=created.id,
            user_id=user_id,
            title="Study group updated",
            status="completed",
            begin_date=date(2026, 10, 27),
            end_time=time(16, 0),
            location="Main library",
            tags=["friends"],
        )
        result = repository.update(updated)
        assert isinstance(result, Event)
        assert result.title == "Study group updated"
        assert result.status == "completed"
        assert result.begin_date == date(2026, 10, 27)
        assert result.end_time == time(16, 0)
        assert result.location == "Main library"
        assert result.tags == ["friends"]
        fetched = repository.get(created.id)
        assert isinstance(fetched, Event)
        assert fetched.title == "Study group updated"
        assert fetched.status == "completed"

        deleted = repository.delete(created.id)
        assert isinstance(deleted, Event)
        assert deleted.id == created.id
        assert deleted.title == "Study group updated"
        assert repository.get(created.id) is None


def test_recurrence_repository_crud(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        repository = uow.recurrences
        created = repository.create(
            Recurrence(
                user_id=db_owner.id,
                frequency="monthly",
                interval=2,
                end_date=date(2026, 12, 31),
                max_occurrences=6,
            )
        )
        assert created is not None
        assert created.id is not None
        assert created.user_id == db_owner.id
        assert created.frequency == "monthly"
        assert created.interval == 2
        assert created.end_date == date(2026, 12, 31)
        assert created.max_occurrences == 6

        fetched = repository.get(created.id)
        assert fetched is not None
        assert fetched.id == created.id
        assert fetched.frequency == "monthly"

        updated = repository.update(
            Recurrence(
                id=created.id,
                user_id=db_owner.id,
                frequency="yearly",
                interval=1,
                end_date=date(2027, 12, 31),
                max_occurrences=2,
            )
        )
        assert updated is not None
        assert updated.frequency == "yearly"
        assert updated.interval == 1
        assert updated.end_date == date(2027, 12, 31)
        assert updated.max_occurrences == 2

        deleted = repository.delete(created.id)
        assert deleted is not None
        assert deleted.id == created.id
        assert deleted.frequency == "yearly"
        assert repository.get(created.id) is None


def test_get_returns_none_for_missing_ids(db_factory):
    with db_factory.create_unit_of_work() as uow:
        assert uow.users.get(9999) is None
        assert uow.items.get(9999) is None
        assert uow.recurrences.get(9999) is None


@pytest.mark.parametrize(("write", "error"), [
    pytest.param(lambda uow: uow.users.update(User(9999, "missing")), NotFoundError, id="user-update-missing"),
    pytest.param(lambda uow: uow.users.delete(9999), NotFoundError, id="user-delete-missing"),
    pytest.param(lambda uow: uow.items.update(Task(id=9999, title="missing")), NotFoundError, id="item-update-missing"),
    pytest.param(lambda uow: uow.items.delete(9999), NotFoundError, id="item-delete-missing"),
    pytest.param(lambda uow: uow.items.update(Task(title="missing id")), InvalidInputError, id="item-update-without-id"),
    pytest.param(lambda uow: uow.items.create(Task(title="missing owner")), InvalidInputError, id="item-create-without-owner"),
    pytest.param(lambda uow: uow.recurrences.update(Recurrence(user_id=1, id=9999)), NotFoundError, id="recurrence-update-missing"),
    pytest.param(lambda uow: uow.recurrences.update(Recurrence(user_id=1)), NotFoundError, id="recurrence-update-without-id"),
    pytest.param(lambda uow: uow.recurrences.delete(9999), NotFoundError, id="recurrence-delete-missing"),
])
def test_writes_reject_missing_or_incomplete_records(db_factory, write, error):
    with pytest.raises(error):
        with db_factory.create_unit_of_work() as uow:
            write(uow)


def test_user_create_rejects_existing_id(db_factory):
    with db_factory.create_unit_of_work() as uow:
        created = uow.users.create(User(0, "alice"))
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.users.create(User(created.id, "alice again"))


def test_item_repository_rejects_mismatched_subtype(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
    assert isinstance(task, Task)
    with pytest.raises(InvalidInputError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.update(Event(id=task.id, title="Not a task", user_id=db_owner.id))


def test_item_repository_rejects_missing_required_title(db_factory, db_owner):
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task(title=None, user_id=db_owner.id))
    with db_factory.create_unit_of_work() as uow:
        valid = uow.items.create(Task(title="Valid after rollback", user_id=db_owner.id))
    assert isinstance(valid, Task)


def test_recurrence_repository_rejects_unknown_frequency(db_factory, db_owner):
    with pytest.raises(InvalidInputError):
        with db_factory.create_unit_of_work() as uow:
            uow.recurrences.create(Recurrence(user_id=db_owner.id, frequency="sometimes"))
    with db_factory.create_unit_of_work() as uow:
        valid = uow.recurrences.create(Recurrence(user_id=db_owner.id))
    assert valid.id is not None


def test_item_repository_rejects_wrong_date_type(db_factory, db_owner):
    with pytest.raises(InvalidInputError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task(title="Invalid date", user_id=db_owner.id, target_date="not a date"))
    with db_factory.create_unit_of_work() as uow:
        valid = uow.items.create(Task(title="Valid date", user_id=db_owner.id))
    assert isinstance(valid, Task)


def test_user_repository_lists_all_ids(db_factory):
    with db_factory.create_unit_of_work() as uow:
        alice = uow.users.create(User(0, "alice"))
        bob = uow.users.create(User(0, "bob"))
        assert set(uow.users.list_all_ids()) == {alice.id, bob.id}


def test_task_completed_at_round_trip(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        created = uow.items.create(Task(title="Finish", user_id=db_owner.id))
        assert created.completed_at is None
        done_at = datetime(2026, 11, 8, 18, 30)
        completed = uow.items.update(
            Task(id=created.id, user_id=db_owner.id, title="Finish", status="completed", completed_at=done_at)
        )
        assert completed.completed_at == done_at
        assert uow.items.get(created.id).completed_at == done_at


def test_item_search_by_deadline(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        repository = uow.items
        due_today = repository.create(
            Task(title="Due today", user_id=user_id, ddl_date=date(2026, 11, 8))
        )
        repository.create(
            Task(title="Due later", user_id=user_id, ddl_date=date(2026, 11, 20))
        )
        begins_today = repository.create(
            Task(title="Starts today", user_id=user_id, target_date=date(2026, 11, 8))
        )
        found = repository.search(
            user_id,
            start_datetime=datetime(2026, 11, 8, 0, 0),
            end_datetime=datetime(2026, 11, 8, 23, 59, 59),
            date_field="deadline",
        )
        assert [item.id for item in found] == [due_today.id]

        begin_found = repository.search(
            user_id,
            start_datetime=datetime(2026, 11, 8, 0, 0),
            end_datetime=datetime(2026, 11, 8, 23, 59, 59),
        )
        assert [item.id for item in begin_found] == [begins_today.id]


def test_memory_user_repository_lists_all_ids():
    with PersistenceFactory().create_unit_of_work(from_db=False) as uow:
        uow.users.create(User(9001, "carol"))
        assert 9001 in uow.users.list_all_ids()


def test_memory_user_repository_delete_returns_deleted_user():
    with PersistenceFactory().create_unit_of_work(from_db=False) as uow:
        uow.users.create(User(9002, "dave"))
        deleted = uow.users.delete(9002)
        assert deleted.name == "dave"
        assert uow.users.get(9002) is None
        with pytest.raises(NotFoundError):
            uow.users.delete(9002)


def test_item_repository_searches_items_by_begin_datetime(db_factory, db_owner):
    user_id = db_owner.id
    start = datetime(2026, 11, 1, 8, 0)
    end = datetime(2026, 11, 1, 19, 0)
    with db_factory.create_unit_of_work() as uow:
        repository = uow.items
        morning = repository.create(
            Task(title="morning", user_id=user_id, target_date=date(2026, 11, 1), target_time=time(9, 0))
        )
        evening = repository.create(
            Event(title="evening", user_id=user_id, begin_date=date(2026, 11, 1), begin_time=time(18, 0))
        )
        repository.create(
            Task(title="next week", user_id=user_id, target_date=date(2026, 11, 8), target_time=time(9, 0))
        )
        repository.create(Task(title="undated", user_id=user_id))

        found = repository.search(user_id, start_datetime=start, end_datetime=end)
        assert {item.id for item in found} == {morning.id, evening.id}
        assert repository.search(user_id + 1, start_datetime=start, end_datetime=end) == []


def test_item_repository_returns_recurrence_id(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        recurrence = uow.recurrences.create(Recurrence(user_id=db_owner.id))
        linked = uow.items.create(Task(title="linked", user_id=db_owner.id, recurrence_id=recurrence.id))
        unlinked = uow.items.create(Task(title="unlinked", user_id=db_owner.id))

        assert uow.items.get_recurrence_id(linked.id) == recurrence.id
        assert uow.items.get_recurrence_id(unlinked.id) is None
        assert uow.items.get_recurrence_id(9999) is None


def test_recurrence_repository_lists_linked_item_ids(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        recurrence = uow.recurrences.create(Recurrence(user_id=db_owner.id))
        first = uow.items.create(Task(title="first", user_id=db_owner.id, recurrence_id=recurrence.id))
        second = uow.items.create(Task(title="second", user_id=db_owner.id, recurrence_id=recurrence.id))
        uow.items.create(Task(title="unlinked", user_id=db_owner.id))

        assert set(uow.recurrences.get_item_ids(recurrence.id)) == {first.id, second.id}
        assert uow.recurrences.get_item_ids(9999) == []


def test_item_repository_list_query_count_does_not_grow_with_rows(db_factory, db_owner):
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(db_factory.engine, "before_cursor_execute", record)
    try:
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task(title="first", user_id=db_owner.id, tags=["work"]))
        statements.clear()
        with db_factory.create_unit_of_work() as uow:
            uow.items.list_by_user(db_owner.id)
        few_rows = len(statements)

        with db_factory.create_unit_of_work() as uow:
            for index in range(10):
                uow.items.create(Task(title=f"extra {index}", user_id=db_owner.id, tags=["work"]))
        statements.clear()
        with db_factory.create_unit_of_work() as uow:
            items = uow.items.list_by_user(db_owner.id)
        assert len(items) == 11
        assert len(statements) == few_rows
    finally:
        event.remove(db_factory.engine, "before_cursor_execute", record)
