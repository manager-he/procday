"""Series lifecycle: cancelled occurrences, the stored anchor, rule checks, and bounded materialization."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, inspect, text

from procday.database.dbmodel import Base
from procday.domain.errors import InvalidInputError, NotFoundError
from procday.domain.item import Task
from procday.domain.kinds import EVENT, RECORD, TASK
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.persistence.factory import PersistenceFactory
from procday.service.handlers.series import rule_dates, series_anchor
from procday.service.topics import AGENDA, TAGS, WEEKLY_SUMMARY

START = date(2026, 3, 2)
DAY = timedelta(days=1)


def daily_task(service, **fields):
    return service.create(TASK, title="daily", target_date=START, recurrence=RecurrenceRule("daily"), **fields)


def dates(items, field="target_date"):
    return [getattr(item, field) for item in items]


# Deleting an occurrence of a series cancels it.

def test_deleted_occurrence_is_not_recreated(service):
    daily_task(service)
    second = service.list(TASK, start=START, end=START + 3 * DAY)[1]
    service.delete(TASK, second.id)
    assert dates(service.list(TASK, start=START, end=START + 3 * DAY)) == [START, START + 2 * DAY, START + 3 * DAY]


def test_cancelled_occurrence_is_gone_for_callers(service):
    daily_task(service)
    second = service.list(TASK, start=START, end=START + DAY)[1]
    deleted = service.delete(TASK, second.id)
    assert deleted.id == second.id
    for call in (lambda: service.get(TASK, second.id), lambda: service.update(TASK, second.id, title="x"),
                 lambda: service.delete(TASK, second.id)):
        with pytest.raises(NotFoundError):
            call()


def test_cancelled_occurrence_is_left_out_of_reports_and_tag_counts(service):
    daily_task(service, tags=["gym"])
    second = service.list(TASK, start=START, end=START + DAY)[1]
    service.delete(TASK, second.id)
    assert service.report(TAGS) == [("gym", 1)]
    assert dates(service.report(AGENDA, start=START, end=START + DAY)) == [START]
    unfinished = service.report(WEEKLY_SUMMARY, reference_date=START).unfinished_tasks
    assert second.id not in [task.id for task in unfinished]


def test_cancelling_the_first_occurrence_keeps_the_series_going(service):
    first = daily_task(service)
    service.delete(TASK, first.id)
    assert dates(service.list(TASK, start=START, end=START + 2 * DAY)) == [START + DAY, START + 2 * DAY]


def test_cancelled_occurrences_take_edits_to_shared_fields(service):
    first = daily_task(service)
    second = service.list(TASK, start=START, end=START + 2 * DAY)[1]
    service.delete(TASK, first.id)
    service.update(TASK, second.id, title="renamed")
    assert {task.title for task in service.list(TASK, start=START, end=START + 3 * DAY)} == {"renamed"}


def test_deleted_event_occurrence_is_not_recreated(service):
    service.create(EVENT, title="standup", begin_date=START, recurrence=RecurrenceRule("daily"))
    second = service.list(EVENT, start=START, end=START + 2 * DAY)[1]
    service.delete(EVENT, second.id)
    assert dates(service.list(EVENT, start=START, end=START + 2 * DAY), "begin_date") == [START, START + 2 * DAY]


def test_items_outside_a_series_are_still_deleted(service, sql_statements):
    task = service.create(TASK, title="once", target_date=START)
    sql_statements.clear()
    service.delete(TASK, task.id)
    assert any(statement.lstrip().upper().startswith("DELETE") for statement in sql_statements)
    with pytest.raises(NotFoundError):
        service.get(TASK, task.id)


def test_cancelled_is_not_a_status_callers_can_set(service):
    task = daily_task(service)
    with pytest.raises(InvalidInputError):
        service.update(TASK, task.id, status="cancelled")


# The series counts from the anchor stored when it was created.

def test_month_end_series_keeps_its_day_after_the_first_occurrence_is_cancelled(service):
    first = service.create(TASK, title="rent", target_date=date(2026, 1, 31), recurrence=RecurrenceRule("monthly"))
    service.list(TASK, start=date(2026, 1, 1), end=date(2026, 2, 28))
    service.delete(TASK, first.id)
    assert dates(service.list(TASK, start=date(2026, 1, 1), end=date(2026, 6, 30))) == [
        date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30), date(2026, 5, 31), date(2026, 6, 30)]


def test_moving_an_occurrence_does_not_shift_the_series(service):
    first = daily_task(service)
    service.update(TASK, first.id, target_date=START + 10 * DAY)
    listed = dates(service.list(TASK, start=START + DAY, end=START + 3 * DAY))
    assert listed == [START + DAY, START + 2 * DAY, START + 3 * DAY]


# Moving an occurrence to another date: a new item in the series, the original cancelled.

def test_moved_occurrence_is_a_new_item_and_its_old_date_is_not_refilled(service):
    first = daily_task(service)
    moved = service.update(TASK, first.id, target_date=START + 10 * DAY)
    assert moved.id != first.id
    assert moved.recurrence_id == first.recurrence_id and moved.target_date == START + 10 * DAY
    with pytest.raises(NotFoundError):
        service.get(TASK, first.id)
    assert dates(service.list(TASK, start=START, end=START + DAY)) == [START + DAY]


def test_moved_occurrence_keeps_the_other_changes_and_fields(service):
    first = daily_task(service, tags=["gym"], priority=2)
    moved = service.update(TASK, first.id, target_date=START + 10 * DAY, title="moved")
    assert (moved.title, moved.tags, moved.priority) == ("moved", ["gym"], 2)
    assert service.get(TASK, moved.id) == moved
    assert service.report(TAGS) == [("gym", 1)]


def test_moved_occurrence_stays_in_the_series(service):
    first = daily_task(service)
    moved = service.update(TASK, first.id, target_date=START + 10 * DAY)
    service.update(TASK, moved.id, title="renamed")
    assert {task.title for task in service.list(TASK, start=START + DAY, end=START + 2 * DAY)} == {"renamed"}


def test_moving_onto_another_series_date_takes_that_date(service):
    daily_task(service)
    second = service.list(TASK, start=START, end=START + 2 * DAY)[1]
    moved = service.update(TASK, second.id, target_date=START + 2 * DAY)
    listed = service.list(TASK, start=START, end=START + 2 * DAY)
    assert dates(listed) == [START, START + 2 * DAY, START + 2 * DAY]
    assert moved.id in [task.id for task in listed]


def test_completing_a_moved_occurrence_creates_the_next_one(service):
    first = service.create(TASK, title="weekly", target_date=START, recurrence=RecurrenceRule("weekly"))
    moved = service.update(TASK, first.id, target_date=START + DAY)
    service.update(TASK, moved.id, status="completed")
    assert dates(service.list(TASK, start=START, end=START + 8 * DAY)) == [START + DAY, START + 7 * DAY]


def test_moving_a_completed_occurrence_does_not_create_another_next_one(service):
    first = service.create(TASK, title="weekly", target_date=START, recurrence=RecurrenceRule("weekly"))
    service.update(TASK, first.id, status="completed")
    moved = service.update(TASK, first.id, target_date=START + DAY)
    assert moved.status == "completed" and moved.completed_at is not None
    assert dates(service.list(TASK, start=START, end=START + 14 * DAY)) == [START + DAY, START + 7 * DAY, START + 14 * DAY]


def test_edits_that_keep_the_date_keep_the_id(service):
    first = daily_task(service)
    assert service.update(TASK, first.id, title="renamed", ddl_date=START + DAY).id == first.id


def test_moving_an_item_outside_a_series_keeps_the_id(service):
    task = service.create(TASK, title="once", target_date=START)
    assert service.update(TASK, task.id, target_date=START + DAY).id == task.id


def test_moved_event_occurrence_is_a_new_item_and_its_old_date_is_not_refilled(service):
    first = service.create(EVENT, title="standup", begin_date=START, end_date=START,
                           recurrence=RecurrenceRule("daily"))
    moved = service.update(EVENT, first.id, begin_date=START + 5 * DAY, end_date=START + 5 * DAY)
    assert moved.id != first.id
    assert dates(service.list(EVENT, start=START, end=START + DAY), "begin_date") == [START + DAY]


def test_series_saved_without_an_anchor_falls_back_to_the_earliest_item():
    series = [Task(title="s", id=2, target_date=START + DAY), Task(title="s", id=1, target_date=START)]
    assert series_anchor(Recurrence(1, RecurrenceRule("daily")), series) == START
    assert series_anchor(Recurrence(1, RecurrenceRule("daily"), anchor=START - DAY), series) == START - DAY


# Rules are checked against the item's date.

@pytest.mark.parametrize("kind, field", [(TASK, "target_date"), (EVENT, "begin_date")])
def test_recurrence_requires_the_items_date(service, kind, field):
    with pytest.raises(InvalidInputError, match=f"recurrence requires {field}"):
        service.create(kind, title="x", recurrence=RecurrenceRule("daily"))
    assert service.list(kind, start=START, end=START) == []


def test_rule_must_not_end_before_the_items_date(service):
    with pytest.raises(InvalidInputError, match="recurrence end_date must not be before target_date"):
        service.create(TASK, title="x", target_date=START, recurrence=RecurrenceRule("daily", end_date=START - DAY))
    service.create(TASK, title="once", target_date=START, recurrence=RecurrenceRule("daily", end_date=START))
    assert dates(service.list(TASK, start=START, end=START + 3 * DAY)) == [START]


# Materialization is bounded.

@pytest.mark.parametrize("call", [
    lambda s, end: s.list(TASK, start=START, end=end),
    lambda s, end: s.list(EVENT, start=START, end=end),
    lambda s, end: s.report(AGENDA, start=START, end=end),
])
def test_window_is_at_most_366_days(service, call):
    call(service, START + 365 * DAY)
    with pytest.raises(InvalidInputError, match="at most 366 days"):
        call(service, START + 366 * DAY)


def test_days_is_at_most_365(service):
    service.list(TASK, days=365)
    with pytest.raises(InvalidInputError, match="days"):
        service.list(TASK, days=366)


def test_record_lists_are_not_limited(service):
    service.create(RECORD, title="r", value=Decimal("1"), unit="u", record_date=START)
    assert len(service.list(RECORD, start=date(2000, 1, 1), end=date(2100, 1, 1))) == 1


def test_one_list_creates_at_most_a_windows_worth_of_occurrences(service):
    daily_task(service)
    assert len(service.list(TASK, start=START, end=START + 365 * DAY)) == 366


@pytest.mark.parametrize("frequency", ["daily", "weekly", "monthly", "yearly"])
def test_rule_dates_stop_at_the_last_representable_date(frequency):
    anchor = date.max - timedelta(days=40) if frequency != "yearly" else date(9998, 6, 1)
    found = list(rule_dates(RecurrenceRule(frequency), anchor))
    assert found[0] == anchor and found[-1] <= date.max


def test_list_near_the_last_date_does_not_overflow(service):
    service.create(TASK, title="late", target_date=date.max - 3 * DAY, recurrence=RecurrenceRule("daily"))
    assert len(service.list(TASK, start=date.max - 10 * DAY, end=date.max)) == 4


# Small input fixes.

def test_title_is_trimmed(service):
    assert service.create(TASK, title="  padded  ").title == "padded"


def test_record_value_accepts_whole_numbers_but_not_bool(service):
    record = service.create(RECORD, title="r", value=3, unit="u")
    assert record.value == Decimal("3") and isinstance(record.value, Decimal)
    with pytest.raises(InvalidInputError):
        service.create(RECORD, title="r", value=True, unit="u")


# Existing databases gain the anchor column.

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
