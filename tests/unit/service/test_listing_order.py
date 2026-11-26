"""Ordering and filtering the service owns, so front ends only present."""

from datetime import date, time, timedelta
from decimal import Decimal

import pytest

from procday.domain.errors import InvalidInputError
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.summary import WeeklySummary
from procday.service.topics import AGENDA, DAILY_AGENDA, UNITS

TODAY = date.today()


def test_agenda_is_ordered_by_date_then_time(service):
    late = service.create(TASK, title="Late", target_date=TODAY, target_time=time(17, 0))
    untimed = service.create(TASK, title="Any time", target_date=TODAY)
    early = service.create(EVENT, title="Early", begin_date=TODAY, begin_time=time(8, 0))
    agenda = service.report(AGENDA, start=TODAY, end=TODAY)
    assert [item.title for item in agenda] == [untimed.title, early.title, late.title]


def test_daily_agenda_lists_every_day_with_events_on_each_day_they_run(service):
    service.create(EVENT, title="Trip", begin_date=TODAY, end_date=TODAY + timedelta(days=2))
    service.create(TASK, title="Pack", target_date=TODAY + timedelta(days=1), target_time=time(7, 0))
    days = service.report(DAILY_AGENDA, start=TODAY, end=TODAY + timedelta(days=3))
    assert [d.day for d in days] == [TODAY + timedelta(days=n) for n in range(4)]
    assert [[e.title for e in d.entries] for d in days] == [["Trip"], ["Trip", "Pack"], ["Trip"], []]


def test_daily_agenda_window_is_limited(service):
    with pytest.raises(InvalidInputError):
        service.report(DAILY_AGENDA, start=TODAY, end=TODAY + timedelta(days=400))


def test_task_status_filter_and_completion_order(service):
    first = service.create(TASK, title="First", target_date=TODAY)
    second = service.create(TASK, title="Second", target_date=TODAY)
    service.create(TASK, title="Open", target_date=TODAY)
    service.update(TASK, first.id, status="completed")
    service.update(TASK, second.id, status="completed")
    completed = service.list(TASK, status="completed", order="completion")
    assert [t.title for t in completed] == ["Second", "First"]
    assert [t.title for t in service.list(TASK, status="todo")] == ["Open"]


def test_reminders_list_open_first_then_by_date_and_time(service):
    undated = service.create(REMINDER, title="Undated")
    later = service.create(REMINDER, title="Later", begin_date=TODAY + timedelta(days=2))
    soon = service.create(REMINDER, title="Soon", begin_date=TODAY, begin_time=time(9, 0))
    done = service.create(REMINDER, title="Done", begin_date=TODAY - timedelta(days=1))
    service.update(REMINDER, done.id, status="completed")
    listed = service.list(REMINDER, include_finished=True)
    assert [r.title for r in listed] == [soon.title, later.title, undated.title, "Done"]


def test_records_can_be_listed_newest_first(service):
    for offset in (0, 2, 1):
        service.create(RECORD, title=f"r{offset}", value=Decimal(1), unit="USD", record_date=TODAY - timedelta(days=offset))
    window = {"start": TODAY - timedelta(days=5), "end": TODAY}
    assert [r.title for r in service.list(RECORD, **window)] == ["r2", "r1", "r0"]
    assert [r.title for r in service.list(RECORD, order="newest", **window)] == ["r0", "r1", "r2"]


def test_order_choices_depend_on_the_kind(service):
    with pytest.raises(InvalidInputError):
        service.list(RECORD, start=TODAY, end=TODAY, order="priority")
    with pytest.raises(InvalidInputError):
        service.list(REMINDER, order="date")


def test_units_report_counts_record_units_most_used_first(service):
    for unit in ("USD", "minutes", "USD"):
        service.create(RECORD, title="x", value=Decimal(1), unit=unit)
    assert service.report(UNITS) == [("USD", 2), ("minutes", 1)]


def test_weekly_completion_rate():
    assert WeeklySummary(TODAY, TODAY).completion_rate == 0.0
    summary = WeeklySummary(TODAY, TODAY, completed_tasks=[object()], unfinished_tasks=[object(), object(), object()])
    assert summary.completion_rate == 0.25


def test_task_list_defaults_to_today_and_the_next_60_days(service):
    for offset in (-1, 0, 60, 61):
        service.create(TASK, title=f"d{offset}", target_date=TODAY + timedelta(days=offset))
    assert [t.title for t in service.list(TASK)] == ["d0", "d60"]
    assert [t.title for t in service.list(TASK, days=0)] == ["d0"]


def test_past_unfinished_tasks_can_be_included(service):
    late = service.create(TASK, title="Late", target_date=TODAY - timedelta(days=30))
    done = service.create(TASK, title="Done", target_date=TODAY - timedelta(days=2))
    service.update(TASK, done.id, status="completed")
    service.create(TASK, title="Now", target_date=TODAY)
    listed = service.list(TASK, include_past_unfinished=True)
    assert [t.title for t in listed] == [late.title, "Now"]
    assert service.list(TASK, status="completed", include_past_unfinished=True) == []
