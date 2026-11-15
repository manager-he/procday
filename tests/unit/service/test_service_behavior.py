from datetime import date, timedelta
from decimal import Decimal

import pytest

from procday.domain.recurrence import RecurrenceRule
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service

USER_ID = 1
START = date(2026, 1, 5)
DAY = timedelta(days=1)
WEEK = timedelta(days=7)


def test_recurring_task_materializes_occurrences_on_query(service):
    service.create_task(USER_ID, "Stretch", target_date=START, recurrence=RecurrenceRule(frequency="daily"))
    occurrences = service.list_occurrences(USER_ID, START, START + 2 * DAY)
    assert [item.target_date for item in occurrences] == [START, START + DAY, START + 2 * DAY]


def test_list_tasks_starting_includes_materialized_occurrences(service):
    today = date.today()
    service.create_task(USER_ID, "Stretch", target_date=today, recurrence=RecurrenceRule(frequency="daily"))
    assert [task.title for task in service.list_tasks_starting(USER_ID, days=2)] == ["Stretch"] * 3


def test_task_series_edit_updates_shared_fields_and_keeps_dates(service):
    first = service.create_task(
        USER_ID, "Stretch", target_date=START, priority=2, recurrence=RecurrenceRule(frequency="daily")
    )
    service.list_occurrences(USER_ID, START, START + 2 * DAY)
    service.update_task(first.id, title="Stretch more", priority=1)

    occurrences = service.list_occurrences(USER_ID, START, START + 2 * DAY)
    assert [item.title for item in occurrences] == ["Stretch more"] * 3
    assert [item.priority for item in occurrences] == [1, 1, 1]
    assert [item.target_date for item in occurrences] == [START, START + DAY, START + 2 * DAY]


def test_completing_one_task_occurrence_leaves_siblings_todo(service):
    first = service.create_task(USER_ID, "Stretch", target_date=START, recurrence=RecurrenceRule(frequency="daily"))
    service.list_occurrences(USER_ID, START, START + 2 * DAY)
    service.complete_task(first.id)
    statuses = [item.status for item in service.list_occurrences(USER_ID, START, START + 2 * DAY)]
    assert statuses == ["completed", "todo", "todo"]


def test_completing_recurring_task_creates_next_occurrence_within_rule(service):
    rule = RecurrenceRule(frequency="daily", max_occurrences=2)
    first = service.create_task(USER_ID, "Water", target_date=START, recurrence=rule)
    service.complete_task(first.id)
    dates = [item.target_date for item in service.list_occurrences(USER_ID, START, START + 5 * DAY)]
    assert dates == [START, START + DAY]


def test_event_series_copies_keep_duration(service):
    service.create_event(
        USER_ID, "Trip", begin_date=START, end_date=START + DAY, recurrence=RecurrenceRule(frequency="weekly")
    )
    occurrences = service.list_occurrences(USER_ID, START, START + WEEK)
    assert [(item.begin_date, item.end_date) for item in occurrences] == [
        (START, START + DAY),
        (START + WEEK, START + WEEK + DAY),
    ]


def test_event_series_edit_updates_location_on_every_occurrence(service):
    first = service.create_event(USER_ID, "Standup", begin_date=START, recurrence=RecurrenceRule(frequency="weekly"))
    service.list_occurrences(USER_ID, START, START + 2 * WEEK)
    service.update_event(first.id, location="Room B")
    locations = [item.location for item in service.list_occurrences(USER_ID, START, START + 2 * WEEK)]
    assert locations == ["Room B"] * 3


def test_missed_event_occurrence_creates_next_one(service):
    rule = RecurrenceRule(frequency="weekly", max_occurrences=2)
    first = service.create_event(USER_ID, "Gym", begin_date=START, recurrence=rule)
    service.set_event_status(first.id, "missed")
    occurrences = service.list_occurrences(USER_ID, START, START + WEEK)
    assert [(item.begin_date, item.status) for item in occurrences] == [(START, "missed"), (START + WEEK, "todo")]


def test_updates_and_deletes_return_none_for_unknown_ids(service):
    assert service.update_task(999, title="Missing") is None
    assert service.complete_task(999) is None
    assert service.update_event(999, title="Missing") is None
    assert service.delete_reminder(999) is None
    assert service.delete_record(999) is None


def test_record_class_is_normalized(service):
    record = service.create_record(USER_ID, "Lunch", Decimal("1"), "USD", record_class="  Work ")
    assert record.record_class == "work"


def test_update_record_date_moves_record_into_new_range(service):
    record = service.create_record(USER_ID, "Lunch", Decimal("1"), "USD", record_date=date(2026, 10, 1))
    service.update_record(record.id, record_date=date(2026, 11, 1))
    assert service.list_records(USER_ID, date(2026, 10, 1), date(2026, 10, 31)) == []
    assert [item.id for item in service.list_records(USER_ID, date(2026, 11, 1), date(2026, 11, 30))] == [record.id]


def test_update_record_rejects_non_decimal_value(service):
    record = service.create_record(USER_ID, "Lunch", Decimal("1"), "USD")
    with pytest.raises(ValueError):
        service.update_record(record.id, value=1.5)


def test_update_reminder_normalizes_tags(service):
    reminder = service.create_reminder(USER_ID, "Call mom")
    updated = service.update_reminder(reminder.id, tags=[" Family ", "family"])
    assert updated.tags == ["family"]


def test_get_user_names_skips_unknown_ids(service):
    service.create_user("Ann", uid=1)
    assert service.get_user_names([1, 2]) == ["1-Ann"]


def test_in_memory_user_round_trip():
    service = Service(PersistenceFactory(), from_db=False)
    service.create_user("Ann", uid=1)
    assert service.get_user_names([1]) == ["1-Ann"]
