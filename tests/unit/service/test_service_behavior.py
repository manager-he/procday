from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from procday.database.dbmodel import Recurrence as DBRecurrence
from procday.domain.errors import ConflictError, InvalidInputError, NotFoundError
from procday.domain.item import Task
from procday.domain.recurrence import RecurrenceRule
from procday.domain.user import User
from procday.persistence.db import DBItemRepository
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service
from procday.domain.kinds import TASK, EVENT, REMINDER, RECORD
from procday.service.topics import AGENDA

USER_ID = 1
START = date(2026, 1, 5)
DAY = timedelta(days=1)
WEEK = timedelta(days=7)


def test_recurring_task_materializes_occurrences_on_query(service):
    service.create(TASK, title="Stretch", target_date=START, recurrence=RecurrenceRule(frequency="daily"))
    occurrences = service.report(AGENDA, start=START, end=START + 2 * DAY)
    assert [item.target_date for item in occurrences] == [START, START + DAY, START + 2 * DAY]


def test_list_tasks_starting_includes_materialized_occurrences(service):
    today = date.today()
    service.create(TASK, title="Stretch", target_date=today, recurrence=RecurrenceRule(frequency="daily"))
    assert [task.title for task in service.list(TASK, days=2, include_undated=True)] == ["Stretch"] * 3


def test_task_series_edit_updates_shared_fields_and_keeps_dates(service):
    first = service.create(TASK, title="Stretch", target_date=START, priority=2, recurrence=RecurrenceRule(frequency="daily"))
    service.report(AGENDA, start=START, end=START + 2 * DAY)
    service.update(TASK, first.id, title="Stretch more", priority=1)

    occurrences = service.report(AGENDA, start=START, end=START + 2 * DAY)
    assert [item.title for item in occurrences] == ["Stretch more"] * 3
    assert [item.priority for item in occurrences] == [1, 1, 1]
    assert [item.target_date for item in occurrences] == [START, START + DAY, START + 2 * DAY]


def test_completing_one_task_occurrence_leaves_siblings_todo(service):
    first = service.create(TASK, title="Stretch", target_date=START, recurrence=RecurrenceRule(frequency="daily"))
    service.report(AGENDA, start=START, end=START + 2 * DAY)
    service.update(TASK, first.id, status="completed")
    statuses = [item.status for item in service.report(AGENDA, start=START, end=START + 2 * DAY)]
    assert statuses == ["completed", "todo", "todo"]


def test_completing_recurring_task_creates_next_occurrence_within_rule(service):
    rule = RecurrenceRule(frequency="daily", max_occurrences=2)
    first = service.create(TASK, title="Water", target_date=START, recurrence=rule)
    service.update(TASK, first.id, status="completed")
    dates = [item.target_date for item in service.report(AGENDA, start=START, end=START + 5 * DAY)]
    assert dates == [START, START + DAY]


def test_event_series_copies_keep_duration(service):
    service.create(EVENT, title="Trip", begin_date=START, end_date=START + DAY, recurrence=RecurrenceRule(frequency="weekly"))
    occurrences = service.report(AGENDA, start=START, end=START + WEEK)
    assert [(item.begin_date, item.end_date) for item in occurrences] == [
        (START, START + DAY),
        (START + WEEK, START + WEEK + DAY),
    ]


def test_event_series_edit_updates_location_on_every_occurrence(service):
    first = service.create(EVENT, title="Standup", begin_date=START, recurrence=RecurrenceRule(frequency="weekly"))
    service.report(AGENDA, start=START, end=START + 2 * WEEK)
    service.update(EVENT, first.id, location="Room B")
    locations = [item.location for item in service.report(AGENDA, start=START, end=START + 2 * WEEK)]
    assert locations == ["Room B"] * 3


def test_missed_event_occurrence_creates_next_one(service):
    rule = RecurrenceRule(frequency="weekly", max_occurrences=2)
    first = service.create(EVENT, title="Gym", begin_date=START, recurrence=rule)
    service.update(EVENT, first.id, status="missed")
    occurrences = service.report(AGENDA, start=START, end=START + WEEK)
    assert [(item.begin_date, item.status) for item in occurrences] == [(START, "missed"), (START + WEEK, "todo")]


def test_updates_and_deletes_raise_not_found_for_unknown_ids(service):
    with pytest.raises(NotFoundError):
        service.update(TASK, 999, title="Missing")
    with pytest.raises(NotFoundError):
        service.update(TASK, 999, status="completed")
    with pytest.raises(NotFoundError):
        service.update(EVENT, 999, title="Missing")
    with pytest.raises(NotFoundError):
        service.delete(REMINDER, 999)
    with pytest.raises(NotFoundError):
        service.delete(RECORD, 999)


def test_record_class_is_normalized(service):
    record = service.create(RECORD, title="Lunch", value=Decimal("1"), unit="USD", record_class="  Work ")
    assert record.record_class == "work"


def test_update_record_date_moves_record_into_new_range(service):
    record = service.create(RECORD, title="Lunch", value=Decimal("1"), unit="USD", record_date=date(2026, 10, 1))
    service.update(RECORD, record.id, record_date=date(2026, 11, 1))
    assert service.list(RECORD, start=date(2026, 10, 1), end=date(2026, 10, 31)) == []
    assert [item.id for item in service.list(RECORD, start=date(2026, 11, 1), end=date(2026, 11, 30))] == [record.id]


def test_update_record_rejects_non_decimal_value(service):
    record = service.create(RECORD, title="Lunch", value=Decimal("1"), unit="USD")
    with pytest.raises(ValueError):
        service.update(RECORD, record.id, value=1.5)


def test_update_reminder_normalizes_tags(service):
    reminder = service.create(REMINDER, title="Call mom")
    updated = service.update(REMINDER, reminder.id, tags=[" Family ", "family"])
    assert updated.tags == ["family"]


def test_user_is_set_up_once(factory):
    service = Service(factory)
    assert service.user() is None
    user = service.set_up_user("Ann")
    assert user.id is not None
    assert service.user().name == "Ann"
    with pytest.raises(ConflictError):
        service.set_up_user("Bob")
    with factory.create_unit_of_work() as uow:
        assert uow.users.get(user.id) is not None


def test_in_memory_user_round_trip():
    service = Service(PersistenceFactory(), from_db=False)
    service.set_up_user("Ann")
    assert service.user().name == "Ann"


def test_item_calls_need_a_user_first(factory):
    with pytest.raises(NotFoundError, match="no user yet"):
        Service(factory).list(TASK)


def test_items_stored_for_another_user_are_not_visible(service, factory):
    with factory.create_unit_of_work() as uow:
        other = uow.users.create(User(None, "Other"))
        foreign = uow.items.create(Task(title="Not mine", user_id=other.id, target_date=START))
    assert service.list(TASK, start=START, end=START) == []
    with pytest.raises(NotFoundError):
        service.get(TASK, foreign.id)
    with pytest.raises(NotFoundError):
        service.update(TASK, foreign.id, title="Mine now")
    with pytest.raises(NotFoundError):
        service.delete(TASK, foreign.id)


def test_listing_tasks_query_count_does_not_grow_with_rows(service, sql_statements):
    service.create(TASK, title="first", target_date=START, tags=["work"])
    sql_statements.clear()
    service.list(TASK, days=7, include_undated=True)
    few_rows = len(sql_statements)

    for index in range(10):
        service.create(TASK, title=f"extra {index}", target_date=START, tags=["work"])
    sql_statements.clear()
    service.list(TASK, days=7, include_undated=True)
    assert len(sql_statements) == few_rows


def test_failed_recurring_task_create_leaves_no_recurrence(service, factory, monkeypatch):
    def fail(self, item):
        raise RuntimeError("disk full")

    monkeypatch.setattr(DBItemRepository, "create", fail)
    with pytest.raises(RuntimeError):
        service.create(TASK, title="Stretch", target_date=START, recurrence=RecurrenceRule(frequency="daily"))
    with factory.engine.connect() as conn:
        assert conn.execute(select(func.count()).select_from(DBRecurrence)).scalar() == 0


def test_create_task_rejects_invalid_time_instead_of_returning_none(service):
    with pytest.raises(InvalidInputError):
        service.create(TASK, title="Stretch", target_time="09:00")
