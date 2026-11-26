import pytest
from datetime import date, datetime, time
from decimal import Decimal
from sqlalchemy import event

from procday.domain.errors import ConflictError, InvalidInputError, NotFoundError
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.domain.user import User
from procday.persistence.factory import PersistenceFactory
from procday.persistence.interface import ItemQuery


@pytest.fixture(params=[
    User(None, "alice", "alice@mail.com", "pittsburgh, PA"),
    User(77, "bob", "bob@gmail.com", "pittsburgh, PA"),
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
        return uow.users.create(User(None, "item-owner"))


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
        fetched = repository.get(created.id, TASK)
        assert fetched == created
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
        assert result.title == "Review updated notes"
        assert result.status == "completed"
        assert result.priority == 1
        assert result.target_date == date(2026, 10, 27)
        assert result.ddl_time == time(12, 0)
        assert result.tags == ["school"]
        assert repository.get(created.id, TASK).status == "completed"

        deleted = repository.delete(created.id, TASK)
        assert deleted.title == "Review updated notes"
        assert repository.get(created.id, TASK) is None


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
                link="https://example.com",
                tags=["school"],
            )
        )
        fetched = repository.get(created.id, EVENT)
        assert fetched == created
        assert fetched.location == "Library"
        assert fetched.link == "https://example.com"

        result = repository.update(
            Event(
                id=created.id,
                user_id=user_id,
                title="Study group updated",
                status="completed",
                begin_date=date(2026, 10, 27),
                end_time=time(16, 0),
                location="Main library",
                tags=["friends"],
            )
        )
        assert result.status == "completed"
        assert result.begin_date == date(2026, 10, 27)
        assert result.end_time == time(16, 0)
        assert result.tags == ["friends"]

        assert repository.delete(created.id, EVENT).title == "Study group updated"
        assert repository.get(created.id, EVENT) is None


def test_get_only_returns_the_requested_kind(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
        assert uow.items.get(task.id, TASK) == task
        assert uow.items.get(task.id, EVENT) is None
        assert uow.items.get(task.id, REMINDER) is None
        assert uow.items.get(task.id, RECORD) is None


def test_delete_of_another_kind_raises_not_found_and_keeps_item(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
    with pytest.raises(NotFoundError, match="event .* not found"):
        with db_factory.create_unit_of_work() as uow:
            uow.items.delete(task.id, EVENT)
    with db_factory.create_unit_of_work() as uow:
        assert uow.items.get(task.id, TASK) is not None


def test_recurrence_repository_create_and_get(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        created = uow.recurrences.create(
            Recurrence(
                user_id=db_owner.id,
                rule=RecurrenceRule("monthly", interval=2, end_date=date(2026, 12, 31), max_occurrences=6),
            )
        )
        assert created.id is not None
        fetched = uow.recurrences.get(created.id)
        assert fetched == created
        assert (fetched.rule.frequency, fetched.rule.interval, fetched.rule.max_occurrences) == ("monthly", 2, 6)


def test_get_returns_none_for_missing_ids(db_factory):
    with db_factory.create_unit_of_work() as uow:
        assert uow.users.get(9999) is None
        assert uow.items.get(9999, TASK) is None
        assert uow.recurrences.get(9999) is None


@pytest.mark.parametrize(("write", "error"), [
    pytest.param(lambda uow: uow.items.update(Task(id=9999, title="missing")), NotFoundError, id="item-update-missing"),
    pytest.param(lambda uow: uow.items.delete(9999, TASK), NotFoundError, id="item-delete-missing"),
    pytest.param(lambda uow: uow.items.update(Task(title="missing id")), InvalidInputError, id="item-update-without-id"),
    pytest.param(lambda uow: uow.items.create(Task(title="missing owner")), InvalidInputError, id="item-create-without-owner"),
])
def test_writes_reject_missing_or_incomplete_records(db_factory, write, error):
    with pytest.raises(error):
        with db_factory.create_unit_of_work() as uow:
            write(uow)


def test_user_create_rejects_existing_id(db_factory):
    with db_factory.create_unit_of_work() as uow:
        created = uow.users.create(User(None, "alice"))
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.users.create(User(created.id, "alice again"))


def test_item_repository_cannot_change_an_items_kind(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
    with pytest.raises(NotFoundError):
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
            uow.recurrences.create(Recurrence(user_id=db_owner.id, rule=RecurrenceRule("sometimes")))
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


def test_task_completed_at_round_trip(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        created = uow.items.create(Task(title="Finish", user_id=db_owner.id))
        assert created.completed_at is None
        done_at = datetime(2026, 11, 8, 18, 30)
        completed = uow.items.update(
            Task(id=created.id, user_id=db_owner.id, title="Finish", status="completed", completed_at=done_at)
        )
        assert completed.completed_at == done_at
        assert uow.items.get(created.id, TASK).completed_at == done_at


# find(): one test per ItemQuery condition.

def ids(items):
    return [item.id for item in items]


def test_find_by_begin_window_keeps_only_the_kind_and_user(db_factory, db_owner):
    user_id = db_owner.id
    day = date(2026, 11, 1)
    with db_factory.create_unit_of_work() as uow:
        morning = uow.items.create(Task(title="morning", user_id=user_id, target_date=day, target_time=time(9, 0)))
        uow.items.create(Event(title="evening", user_id=user_id, begin_date=day, begin_time=time(18, 0)))
        uow.items.create(Task(title="next week", user_id=user_id, target_date=date(2026, 11, 8)))
        uow.items.create(Task(title="undated", user_id=user_id))

        assert ids(uow.items.find(ItemQuery(TASK, user_id, start=day, end=day))) == [morning.id]
        assert uow.items.find(ItemQuery(TASK, user_id + 1, start=day, end=day)) == []


def test_find_by_deadline_window(db_factory, db_owner):
    user_id = db_owner.id
    day = date(2026, 11, 8)
    with db_factory.create_unit_of_work() as uow:
        due_today = uow.items.create(Task(title="Due today", user_id=user_id, ddl_date=day, ddl_time=time(23, 0)))
        uow.items.create(Task(title="Due later", user_id=user_id, ddl_date=date(2026, 11, 20)))
        begins_today = uow.items.create(Task(title="Starts today", user_id=user_id, target_date=day))

        assert ids(uow.items.find(ItemQuery(TASK, user_id, start=day, end=day, on="end"))) == [due_today.id]
        assert ids(uow.items.find(ItemQuery(TASK, user_id, start=day, end=day))) == [begins_today.id]


def test_find_overlapping_span(db_factory, db_owner):
    user_id = db_owner.id
    day = date(2026, 11, 8)
    with db_factory.create_unit_of_work() as uow:
        trip = uow.items.create(
            Event(title="Trip", user_id=user_id, begin_date=date(2026, 11, 7), end_date=date(2026, 11, 9))
        )
        uow.items.create(Event(title="Yesterday", user_id=user_id, begin_date=date(2026, 11, 7)))
        found = uow.items.find(ItemQuery(EVENT, user_id, start=day, end=day, match="overlaps"))
        assert ids(found) == [trip.id]


def test_find_dated_and_undated(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        dated = uow.items.create(Task(title="dated", user_id=user_id, target_date=date(2026, 1, 1)))
        undated = uow.items.create(Task(title="undated", user_id=user_id))
        assert ids(uow.items.find(ItemQuery(TASK, user_id, dated=True))) == [dated.id]
        assert ids(uow.items.find(ItemQuery(TASK, user_id, dated=False))) == [undated.id]


def test_find_by_recurrence(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        recurrence = uow.recurrences.create(Recurrence(user_id=user_id))
        first = uow.items.create(Task(title="first", user_id=user_id, recurrence_id=recurrence.id))
        second = uow.items.create(Task(title="second", user_id=user_id, recurrence_id=recurrence.id))
        single = uow.items.create(Task(title="single", user_id=user_id))

        assert ids(uow.items.find(ItemQuery(TASK, user_id, recurrence_id=recurrence.id))) == [first.id, second.id]
        assert ids(uow.items.find(ItemQuery(TASK, user_id, recurring=True))) == [first.id, second.id]
        assert ids(uow.items.find(ItemQuery(TASK, user_id, recurring=False))) == [single.id]


def test_find_by_status_and_tag(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        open_home = uow.items.create(Reminder(title="open", user_id=user_id, tags=["home"]))
        uow.items.create(Reminder(title="done", user_id=user_id, status="completed", tags=["home"]))
        uow.items.create(Reminder(title="work", user_id=user_id, tags=["work"]))

        found = uow.items.find(ItemQuery(REMINDER, user_id, statuses=("todo",), tag="home"))
        assert ids(found) == [open_home.id]


def test_find_completed_between(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        inside = uow.items.create(
            Task(title="inside", user_id=user_id, status="completed", completed_at=datetime(2026, 3, 8, 23, 30))
        )
        uow.items.create(
            Task(title="outside", user_id=user_id, status="completed", completed_at=datetime(2026, 3, 9, 0, 1))
        )
        uow.items.create(Task(title="open", user_id=user_id))
        found = uow.items.find(ItemQuery(TASK, user_id, completed_between=(date(2026, 3, 2), date(2026, 3, 8))))
        assert ids(found) == [inside.id]


@pytest.mark.parametrize("conditions", [
    pytest.param({"start": date(2026, 1, 1)}, id="start-without-end"),
    pytest.param({"start": date(2026, 2, 1), "end": date(2026, 1, 1)}, id="reversed-window"),
    pytest.param({"match": "overlaps"}, id="overlaps-without-window"),
    pytest.param({"start": date(2026, 1, 1), "end": date(2026, 1, 2), "on": "end", "match": "overlaps"},
                 id="overlaps-on-end"),
    pytest.param({"on": "middle"}, id="unknown-on"),
])
def test_item_query_rejects_inconsistent_conditions(conditions):
    with pytest.raises(InvalidInputError):
        ItemQuery(TASK, 1, **conditions)


def test_item_query_rejects_conditions_the_kind_does_not_have():
    with pytest.raises(InvalidInputError):
        ItemQuery(RECORD, 1, recurring=True)
    with pytest.raises(InvalidInputError):
        ItemQuery(EVENT, 1, completed_between=(date(2026, 1, 1), date(2026, 1, 2)))


def test_find_query_count_does_not_grow_with_rows(db_factory, db_owner):
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    query = ItemQuery(TASK, db_owner.id)
    event.listen(db_factory.engine, "before_cursor_execute", record)
    try:
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task(title="first", user_id=db_owner.id, tags=["work"]))
        statements.clear()
        with db_factory.create_unit_of_work() as uow:
            uow.items.find(query)
        few_rows = len(statements)

        with db_factory.create_unit_of_work() as uow:
            for index in range(10):
                uow.items.create(Task(title=f"extra {index}", user_id=db_owner.id, tags=["work"]))
        statements.clear()
        with db_factory.create_unit_of_work() as uow:
            items = uow.items.find(query)
        assert len(items) == 11
        assert len(statements) == few_rows
    finally:
        event.remove(db_factory.engine, "before_cursor_execute", record)


# Tags.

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
