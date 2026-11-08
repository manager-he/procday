import pytest
from datetime import date, timedelta

from procday.domain.recurrence import RecurrenceRule
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service

USER_ID = 1
TODAY = date.today()


@pytest.fixture
def service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return Service(factory, from_db=True)


def test_create_task_defaults(service):
    task = service.create_task(USER_ID, "Write report")
    assert task.priority == 4
    assert task.status == "todo"
    assert task.completed_at is None


def test_create_task_rejects_empty_title(service):
    with pytest.raises(ValueError):
        service.create_task(USER_ID, "   ")


def test_complete_and_reopen_task(service):
    task = service.create_task(USER_ID, "Pay bill")
    done = service.complete_task(task.id)
    assert done.status == "completed"
    assert done.completed_at is not None

    reopened = service.reopen_task(task.id)
    assert reopened.status == "todo"
    assert reopened.completed_at is None


def test_update_task_keeps_unchanged_fields(service):
    task = service.create_task(USER_ID, "Original", description="keep me", priority=2)
    updated = service.update_task(task.id, priority=1)
    assert updated.title == "Original"
    assert updated.description == "keep me"
    assert updated.priority == 1


def test_update_task_rejects_empty_title_and_unknown_status(service):
    task = service.create_task(USER_ID, "Original")
    with pytest.raises(ValueError):
        service.update_task(task.id, title="")
    with pytest.raises(ValueError):
        service.update_task(task.id, status="missed")


def test_list_tasks_starting_puts_undated_last(service):
    service.create_task(USER_ID, "later", target_date=TODAY + timedelta(days=2))
    service.create_task(USER_ID, "soon", target_date=TODAY)
    service.create_task(USER_ID, "undated")
    service.create_task(USER_ID, "outside", target_date=TODAY + timedelta(days=10))
    titles = [task.title for task in service.list_tasks_starting(USER_ID, days=3)]
    assert titles == ["soon", "later", "undated"]


def test_list_tasks_starting_sorts_by_priority(service):
    service.create_task(USER_ID, "low", target_date=TODAY, priority=4)
    service.create_task(USER_ID, "high", target_date=TODAY + timedelta(days=1), priority=1)
    titles = [task.title for task in service.list_tasks_starting(USER_ID, days=3, by_priority=True)]
    assert titles == ["high", "low"]


def test_list_tasks_due_today(service):
    due = service.create_task(USER_ID, "due", ddl_date=TODAY)
    service.create_task(USER_ID, "not due", ddl_date=TODAY + timedelta(days=1))
    assert [task.id for task in service.list_tasks_due_today(USER_ID)] == [due.id]


def test_create_event_keeps_link_and_location(service):
    event = service.create_event(USER_ID, "Standup", location="Room 2", link="https://example.com/m")
    assert event.location == "Room 2"
    assert event.link == "https://example.com/m"


def test_set_event_status_rejects_unknown_status(service):
    event = service.create_event(USER_ID, "Party")
    with pytest.raises(ValueError):
        service.set_event_status(event.id, "cancelled")
    assert service.set_event_status(event.id, "missed").status == "missed"


def test_list_events_today_includes_spanning_event(service):
    spanning = service.create_event(
        USER_ID, "Trip", begin_date=TODAY - timedelta(days=1), end_date=TODAY + timedelta(days=1)
    )
    service.create_event(USER_ID, "Next week", begin_date=TODAY + timedelta(days=7))
    assert [event.id for event in service.list_events_today(USER_ID)] == [spanning.id]


def test_create_recurrence_validates_frequency(service):
    with pytest.raises(ValueError):
        service.create_recurrence(USER_ID, "hourly")
    recurrence = service.create_recurrence(USER_ID, "weekly", interval=2)
    assert recurrence.frequency == "weekly"
    assert recurrence.interval == 2


def test_weekly_summary_lists_completed_and_unfinished_tasks(service):
    week_start = TODAY - timedelta(days=TODAY.weekday())
    done = service.create_task(USER_ID, "done")
    service.complete_task(done.id)
    open_task = service.create_task(USER_ID, "open", target_date=week_start + timedelta(days=2))
    service.create_task(USER_ID, "next week", target_date=week_start + timedelta(days=8))

    summary = service.weekly_summary(USER_ID, TODAY)
    assert [task.id for task in summary.completed_tasks] == [done.id]
    assert [task.id for task in summary.unfinished_tasks] == [open_task.id]
    assert summary.completed_count == 1
    assert summary.unfinished_count == 1


def test_create_task_with_recurrence_rule_links_recurrence(service):
    task = service.create_task(USER_ID, "Standup", target_date=TODAY, recurrence=RecurrenceRule("daily"))
    assert task.recurrence_id is not None
    assert service.create_task(USER_ID, "Once").recurrence_id is None


def test_create_event_rejects_invalid_recurrence_rule(service):
    with pytest.raises(ValueError):
        service.create_event(USER_ID, "Bad", recurrence=RecurrenceRule("hourly"))


def test_list_occurrences_expands_recurring_task_and_event(service):
    start = date(2026, 3, 2)
    task = service.create_task(USER_ID, "Gym", target_date=start, recurrence=RecurrenceRule("weekly"))
    event = service.create_event(USER_ID, "Review", begin_date=start + timedelta(days=1))
    occurrences = service.list_occurrences(USER_ID, start, start + timedelta(days=7))
    assert [getattr(item, "target_date", None) or item.begin_date for item in occurrences] == [
        start,
        start + timedelta(days=1),
        start + timedelta(days=7),
    ]
    assert occurrences[0].id == task.id
    assert occurrences[1].id == event.id
    assert occurrences[2].id != task.id
    assert occurrences[2].recurrence_id == task.recurrence_id


def test_completing_recurring_task_creates_next_occurrence(service):
    start = date(2026, 3, 2)
    task = service.create_task(USER_ID, "Gym", target_date=start, recurrence=RecurrenceRule("weekly"))
    service.complete_task(task.id)
    items = service.list_occurrences(USER_ID, start, start + timedelta(days=7))
    assert [item.target_date for item in items] == [start, start + timedelta(days=7)]
    assert [item.status for item in items] == ["completed", "todo"]


def test_shared_fields_update_whole_series(service):
    start = date(2026, 3, 2)
    task = service.create_task(USER_ID, "Gym", target_date=start, recurrence=RecurrenceRule("weekly"))
    service.list_occurrences(USER_ID, start, start + timedelta(days=7))
    service.update_task(task.id, title="Yoga")
    titles = [item.title for item in service.list_occurrences(USER_ID, start, start + timedelta(days=7))]
    assert titles == ["Yoga", "Yoga"]


def test_finished_event_creates_next_within_max_occurrences(service):
    start = date(2026, 3, 2)
    event = service.create_event(
        USER_ID, "Standup", begin_date=start, recurrence=RecurrenceRule("daily", max_occurrences=2)
    )
    service.set_event_status(event.id, "missed")
    items = service.list_occurrences(USER_ID, start, start + timedelta(days=5))
    assert [item.begin_date for item in items] == [start, start + timedelta(days=1)]


def test_list_occurrences_skips_undated_and_out_of_window_items(service):
    service.create_task(USER_ID, "undated", recurrence=RecurrenceRule("daily"))
    service.create_task(USER_ID, "later", target_date=date(2030, 1, 1))
    assert service.list_occurrences(USER_ID, date(2026, 1, 1), date(2026, 1, 31)) == []


def test_list_occurrences_rejects_reversed_range(service):
    with pytest.raises(ValueError):
        service.list_occurrences(USER_ID, date(2026, 2, 1), date(2026, 1, 1))
