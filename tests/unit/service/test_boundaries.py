"""Boundary values: the smallest and largest numbers, dates, and windows the service accepts, and what
happens just past them. A value is either accepted and stored exactly, or rejected with InvalidInputError;
nothing past a limit may surface as a system error."""

from datetime import date, time, timedelta
from decimal import Decimal

import pytest

from procday.domain.errors import InvalidInputError, NotFoundError
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.service.topics import (
    AGENDA,
    DAILY_AGENDA,
    MONTHLY_OVERVIEW,
    WEEKLY_SUMMARY,
)
from procday.service.vocabulary import MAX_WINDOW_DAYS
from tests.known_issues import known_issue

SQLITE_MAX = 2**63 - 1


# Ids and whole numbers.

@pytest.mark.parametrize("item_id", [0, -1, -(2**63)])
def test_ids_below_one_are_invalid(service, item_id):
    with pytest.raises(InvalidInputError, match="at least 1"):
        service.get(TASK, item_id)


def test_the_largest_stored_id_is_simply_not_found(service):
    with pytest.raises(NotFoundError):
        service.get(TASK, SQLITE_MAX)


@known_issue("Out-of-range integers crash calls", raises=(OverflowError, AssertionError))
@pytest.mark.parametrize("call", ["get", "update", "delete"])
def test_an_id_past_the_storage_limit_is_not_found(service, call):
    with pytest.raises((NotFoundError, InvalidInputError)):
        {"get": lambda: service.get(TASK, 2**64), "update": lambda: service.update(TASK, 2**64, title="x"),
         "delete": lambda: service.delete(TASK, 2**64)}[call]()


def test_priority_runs_from_one_up(service):
    assert service.create(TASK, title="top", priority=1).priority == 1
    assert service.create(TASK, title="low", priority=SQLITE_MAX).priority == SQLITE_MAX
    with pytest.raises(InvalidInputError):
        service.create(TASK, title="zero", priority=0)


@known_issue("Out-of-range integers crash calls", raises=(OverflowError, AssertionError))
@pytest.mark.parametrize("fields", [
    {"priority": SQLITE_MAX + 1},
    {"target_date": date(2026, 3, 2), "recurrence": RecurrenceRule("daily", interval=SQLITE_MAX + 1)},
    {"target_date": date(2026, 3, 2), "recurrence": RecurrenceRule("daily", max_occurrences=SQLITE_MAX + 1)},
])
def test_whole_numbers_past_the_storage_limit_are_invalid(service, fields):
    with pytest.raises(InvalidInputError):
        service.create(TASK, title="huge", **fields)


def test_an_interval_too_large_for_the_calendar_gives_one_occurrence(service):
    service.create(TASK, title="once", target_date=date(2026, 3, 2),
                   recurrence=RecurrenceRule("yearly", interval=10**9))
    assert len(service.list(TASK, start=date(2026, 3, 1), end=date(2027, 3, 1))) == 1


# Dates and windows.

@pytest.mark.parametrize("day", [date.min, date.max])
def test_items_can_sit_on_the_first_and_last_dates(service, day):
    task = service.create(TASK, title="edge", target_date=day, target_time=time(23, 59, 59, 999999))
    assert service.get(TASK, task.id).target_time == time(23, 59, 59, 999999)
    assert [e.id for e in service.list(EVENT, start=day, end=day)] == []
    assert [t.id for t in service.list(TASK, start=day, end=day)] == [task.id]


@pytest.mark.parametrize("day", [date.min, date.max])
def test_reports_at_the_first_and_last_dates(service, day):
    service.create(EVENT, title="edge", begin_date=day)
    assert len(service.report(AGENDA, start=day, end=day)) == 1
    assert len(service.report(DAILY_AGENDA, start=day, end=day)[0].entries) == 1


def test_recurring_series_stop_at_the_last_date(service):
    start = date.max - timedelta(days=3)
    service.create(EVENT, title="last days", begin_date=start, recurrence=RecurrenceRule("daily"))
    assert len(service.list(EVENT, start=start, end=date.max)) == 4


def test_weekly_summary_of_the_first_week(service):
    assert service.report(WEEKLY_SUMMARY, reference_date=date.min).week_start == date.min


@known_issue("Dates near the calendar limits crash calls", raises=OverflowError)
def test_weekly_summary_of_the_last_week(service):
    service.report(WEEKLY_SUMMARY, reference_date=date.max)


@known_issue("Dates near the calendar limits crash calls", raises=OverflowError)
def test_past_unfinished_tasks_before_the_first_date(service):
    assert service.list(TASK, start=date.min, end=date.min, include_past_unfinished=True) == []


@known_issue("Dates near the calendar limits crash calls", raises=OverflowError)
def test_a_recurring_deadline_past_the_last_date(service):
    service.create(TASK, title="due", target_date=date(9999, 12, 25), ddl_date=date(9999, 12, 31),
                   recurrence=RecurrenceRule("daily"))
    service.list(TASK, start=date(9999, 12, 25), end=date(9999, 12, 31))


@pytest.mark.parametrize("year, month", [(1, 1), (9999, 12)])
def test_monthly_overview_at_the_ends_of_the_calendar(service, year, month):
    assert service.report(MONTHLY_OVERVIEW, year=year, month=month).record_count == 0


@pytest.mark.parametrize("year, month", [(0, 1), (10_000, 1), (2026, 0), (2026, 13), (True, 1), (2026, 1.0)])
def test_monthly_overview_outside_the_calendar_is_invalid(service, year, month):
    with pytest.raises(InvalidInputError):
        service.report(MONTHLY_OVERVIEW, year=year, month=month)


@pytest.mark.parametrize("report", [AGENDA, DAILY_AGENDA])
def test_report_windows_stop_at_the_limit(service, report):
    start = date(2026, 1, 1)
    assert service.report(report, start=start, end=start + timedelta(days=MAX_WINDOW_DAYS - 1)) is not None
    with pytest.raises(InvalidInputError, match="at most"):
        service.report(report, start=start, end=start + timedelta(days=MAX_WINDOW_DAYS))


@pytest.mark.parametrize("kind", [TASK, EVENT])
def test_list_windows_stop_at_the_limit(service, kind):
    start = date(2026, 1, 1)
    with pytest.raises(InvalidInputError, match="at most"):
        service.list(kind, start=start, end=start + timedelta(days=MAX_WINDOW_DAYS))


def test_a_one_day_window_and_a_reversed_window(service):
    day = date(2026, 3, 2)
    assert service.list(TASK, start=day, end=day) == []
    with pytest.raises(InvalidInputError, match="before"):
        service.list(TASK, start=day, end=day - timedelta(days=1))


def test_task_days_run_from_zero_to_one_less_than_the_window(clocked_service):
    assert clocked_service.list(TASK, days=0) == []
    assert clocked_service.list(TASK, days=MAX_WINDOW_DAYS - 1) == []
    for days in (-1, MAX_WINDOW_DAYS):
        with pytest.raises(InvalidInputError):
            clocked_service.list(TASK, days=days)


def test_event_end_may_equal_its_begin_but_not_precede_it(service):
    day = date(2026, 3, 2)
    assert service.create(EVENT, title="instant", begin_date=day, begin_time=time(9), end_date=day,
                          end_time=time(9)).end_time == time(9)
    with pytest.raises(InvalidInputError):
        service.create(EVENT, title="backwards", begin_date=day, begin_time=time(9), end_date=day,
                       end_time=time(8, 59))


def test_a_task_deadline_may_equal_its_target(service):
    day = date(2026, 3, 2)
    assert service.create(TASK, title="same", target_date=day, ddl_date=day).ddl_date == day


def test_a_reminder_time_needs_its_date_on_update_too(service):
    reminder = service.create(REMINDER, title="r", begin_date=date(2026, 3, 2), begin_time=time(9))
    with pytest.raises(InvalidInputError, match="requires begin_date"):
        service.update(REMINDER, reminder.id, begin_date=None)


# Record values.

@pytest.mark.parametrize("value", ["0", "-0", "-12.50", "0.01", "99999999.99", "1E+2"])
def test_record_values_within_the_column_are_stored_exactly(service, value):
    record = service.create(RECORD, title="r", value=Decimal(value), unit="USD")
    assert service.get(RECORD, record.id).value == Decimal(value)


def test_record_totals_are_exact_decimals(service):
    for value in ("0.10", "0.20"):
        service.create(RECORD, title="r", value=Decimal(value), unit="USD", record_date=date(2026, 3, 2))
    assert service.report(MONTHLY_OVERVIEW, year=2026, month=3).totals_by_unit == {"USD": Decimal("0.30")}


@pytest.mark.parametrize("value", ["NaN", "sNaN", "Infinity", "-Infinity"])
def test_record_values_must_be_finite(service, value):
    with pytest.raises(InvalidInputError, match="finite"):
        service.create(RECORD, title="r", value=Decimal(value), unit="USD")


@known_issue("Record values outside the stored precision are changed silently")
@pytest.mark.parametrize("value", ["1e400", "12345678901234567.89", "0.005", "10000000000.00"])
def test_record_values_the_column_cannot_hold_are_rejected(service, value):
    with pytest.raises(InvalidInputError):
        service.create(RECORD, title="r", value=Decimal(value), unit="USD")
