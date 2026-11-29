"""ItemQuery validation and find(): one test per query condition, and a fixed query count."""

from datetime import date, datetime, time

import pytest
from sqlalchemy import event

from procday.domain.errors import InvalidInputError
from procday.domain.item import Event, Reminder, Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import Recurrence
from procday.persistence.interface import ItemQuery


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
