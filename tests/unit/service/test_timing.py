from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.summary import DayAgenda
from procday.persistence.factory import PersistenceFactory
from procday.service.clock import Clock
from procday.service.service import Service
from procday.service.timing import Timed, TimedService
from procday.service.topics import AGENDA, DAILY_AGENDA, WEEKLY_SUMMARY

TODAY = date(2026, 11, 26)


class FixedClock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 11, 26, 9, 0)


@pytest.fixture
def timed_service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, clock=FixedClock())
    service.set_up_user("Tester")
    return TimedService(service)


def days(n: int) -> date:
    return TODAY + timedelta(days=n)


def test_timed_reads_through_to_the_item_and_adds_day_counts():
    task = Timed(Task("Report", id=7, target_date=days(2), ddl_date=days(5)), TODAY)
    assert (task.id, task.title, task.status) == (7, "Report", "todo")
    assert (task.days_to_start, task.days_to_end) == (2, 5)
    assert not task.overdue and not task.finished
    assert task.item_kind is TASK


def test_undated_items_have_no_day_counts():
    task = Timed(Task("Someday"), TODAY)
    assert task.days_to_start is None and task.days_to_end is None and not task.overdue


def test_overdue_uses_the_end_date_or_else_the_start_date():
    assert Timed(Task("Late", ddl_date=days(-1)), TODAY).overdue
    assert Timed(Task("Late", target_date=days(-3)), TODAY).overdue
    assert not Timed(Task("Due later", target_date=days(-3), ddl_date=days(1)), TODAY).overdue
    assert not Timed(Task("Done", ddl_date=days(-1), status="completed"), TODAY).overdue
    assert Timed(Reminder("Call", begin_date=days(-1)), TODAY).overdue


def test_missed_and_completed_events_are_finished_and_never_overdue():
    for status in ("completed", "missed"):
        event = Timed(Event("Sync", begin_date=days(-2), status=status), TODAY)
        assert event.finished and not event.overdue
    running = Timed(Event("Trip", begin_date=days(-2), end_date=days(1), status="in progress"), TODAY)
    assert (running.days_to_start, running.days_to_end, running.finished, running.overdue) == (-2, 1, False, False)


def test_records_count_days_since_they_happened_and_are_never_overdue():
    record = Timed(Recorder("Coffee", Decimal("4.5"), "USD", begin_date=days(-4)), TODAY)
    assert record.days_to_start == -4 and record.days_to_end is None
    assert record.finished and not record.overdue
    assert record.item_kind is RECORD


def test_timed_service_decorates_every_item_it_returns(timed_service):
    created = timed_service.create(TASK, title="Plan", target_date=days(1))
    assert isinstance(created, Timed) and created.days_to_start == 1
    assert timed_service.get(TASK, created.id).days_to_start == 1
    assert all(isinstance(t, Timed) for t in timed_service.list(TASK, days=3))
    assert timed_service.update(TASK, created.id, target_date=days(2)).days_to_start == 2
    assert timed_service.create(REMINDER, title="Call").days_to_start is None
    assert isinstance(timed_service.delete(TASK, created.id), Timed)


def test_timed_service_decorates_items_inside_reports(timed_service):
    timed_service.create(TASK, title="Plan", target_date=TODAY)
    timed_service.create(EVENT, title="Trip", begin_date=days(-1), end_date=days(1))
    assert all(isinstance(e, Timed) for e in timed_service.report(AGENDA, start=days(-1), end=TODAY))
    week = timed_service.report(DAILY_AGENDA, start=TODAY, end=days(1))
    assert all(isinstance(day, DayAgenda) for day in week)
    assert [e.days_to_end for e in week[0].entries if e.item_kind is EVENT] == [1]
    summary = timed_service.report(WEEKLY_SUMMARY)
    assert summary.unfinished_tasks[0].days_to_start == 0


def test_timed_service_measures_from_the_service_clock(timed_service):
    assert timed_service.today() == TODAY
    assert timed_service.user().name == "Tester"
