from datetime import date, datetime, timedelta

import pytest

from procday.domain.item import Event, Task
from procday.domain.kinds import EVENT, TASK
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.service.handlers.series import (
    anchor_of,
    copy_on,
    is_finished,
    occurrences_to_create,
    template_of,
)
from procday.service.topics import AGENDA

USER_ID = 1
START = date(2026, 3, 2)
DAY = timedelta(days=1)
WEEK = timedelta(days=7)


def test_create_task_validates_recurrence_rule(service):
    with pytest.raises(ValueError):
        service.create(TASK, title="Bad", recurrence=RecurrenceRule("hourly"))
    with pytest.raises(ValueError):
        service.create(TASK, title="Bad", recurrence=RecurrenceRule("weekly", interval=0))


def test_create_task_with_recurrence_rule_links_recurrence(service):
    task = service.create(TASK, title="Standup", target_date=START, recurrence=RecurrenceRule("daily"))
    assert task.recurrence_id is not None
    assert service.create(TASK, title="Once").recurrence_id is None


def test_list_occurrences_expands_recurring_task_and_event(service):
    task = service.create(TASK, title="Gym", target_date=START, recurrence=RecurrenceRule("weekly"))
    event = service.create(EVENT, title="Review", begin_date=START + timedelta(days=1))
    occurrences = service.report(AGENDA, start=START, end=START + timedelta(days=7))
    assert [getattr(item, "target_date", None) or item.begin_date for item in occurrences] == [
        START,
        START + timedelta(days=1),
        START + timedelta(days=7),
    ]
    assert occurrences[0].id == task.id
    assert occurrences[1].id == event.id
    assert occurrences[2].id != task.id
    assert occurrences[2].recurrence_id == task.recurrence_id


def test_completing_recurring_task_creates_next_occurrence(service):
    task = service.create(TASK, title="Gym", target_date=START, recurrence=RecurrenceRule("weekly"))
    service.update(TASK, task.id, status="completed")
    items = service.report(AGENDA, start=START, end=START + timedelta(days=7))
    assert [item.target_date for item in items] == [START, START + timedelta(days=7)]
    assert [item.status for item in items] == ["completed", "todo"]


def test_shared_fields_update_whole_series(service):
    task = service.create(TASK, title="Gym", target_date=START, recurrence=RecurrenceRule("weekly"))
    service.report(AGENDA, start=START, end=START + timedelta(days=7))
    service.update(TASK, task.id, title="Yoga")
    titles = [item.title for item in service.report(AGENDA, start=START, end=START + timedelta(days=7))]
    assert titles == ["Yoga", "Yoga"]


def test_finished_event_creates_next_within_max_occurrences(service):
    event = service.create(EVENT, title="Standup", begin_date=START, recurrence=RecurrenceRule("daily", max_occurrences=2))
    service.update(EVENT, event.id, status="missed")
    items = service.report(AGENDA, start=START, end=START + timedelta(days=5))
    assert [item.begin_date for item in items] == [START, START + timedelta(days=1)]


def test_list_occurrences_skips_out_of_window_items(service):
    service.create(TASK, title="later", target_date=date(2030, 1, 1))
    assert service.report(AGENDA, start=date(2026, 1, 1), end=date(2026, 1, 31)) == []


def test_list_occurrences_rejects_reversed_range(service):
    with pytest.raises(ValueError):
        service.report(AGENDA, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_anchor_is_target_date_for_tasks_and_begin_date_for_events():
    assert anchor_of(Task(title="t", target_date=START)) == START
    assert anchor_of(Event(title="e", begin_date=START)) == START


def test_template_is_earliest_dated_item():
    late = Task(title="late", id=1, target_date=START + DAY)
    early = Task(title="early", id=2, target_date=START)
    assert template_of([late, early, Task(title="undated", id=3)]) is early
    assert template_of([Task(title="undated", id=4)]) is None


def test_copy_on_task_resets_status_and_keeps_deadline_offset():
    template = Task(
        title="report", id=1, target_date=START, ddl_date=START + DAY,
        status="completed", completed_at=datetime(2026, 3, 2, 9, 0), tags=["work"],
    )
    copy = copy_on(template, START + WEEK)
    assert copy.id is None
    assert copy.status == "todo"
    assert copy.completed_at is None
    assert copy.target_date == START + WEEK
    assert copy.ddl_date == START + WEEK + DAY
    assert copy.tags == ["work"]
    assert copy.tags is not template.tags


def test_copy_on_event_keeps_duration():
    template = Event(title="trip", id=1, begin_date=START, end_date=START + 2 * DAY, status="missed")
    copy = copy_on(template, START + WEEK)
    assert copy.id is None
    assert copy.status == "todo"
    assert copy.begin_date == START + WEEK
    assert copy.end_date == START + WEEK + 2 * DAY


def test_occurrences_to_create_skips_dates_the_series_already_has():
    series = [
        Task(title="s", id=1, target_date=START, recurrence_id=5),
        Task(title="s", id=2, target_date=START + DAY, recurrence_id=5),
    ]
    created = occurrences_to_create(series, Recurrence(USER_ID, RecurrenceRule("daily")), START, START + 2 * DAY)
    assert [item.target_date for item in created] == [START + 2 * DAY]


def test_occurrences_to_create_without_dated_template_is_empty():
    series = [Task(title="undated", id=1, recurrence_id=5)]
    assert occurrences_to_create(series, Recurrence(USER_ID, RecurrenceRule("daily")), START, START + DAY) == []


def test_is_finished_for_tasks_and_events():
    assert is_finished(Task(title="t", status="completed"))
    assert not is_finished(Task(title="t", status="todo"))
    assert is_finished(Event(title="e", status="missed"))
    assert not is_finished(Event(title="e", status="in progress"))
