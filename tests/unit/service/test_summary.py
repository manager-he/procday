from datetime import date, datetime, timedelta
from decimal import Decimal

from procday.domain.item import Recorder, Task
from procday.domain.kinds import RECORD, TASK
from procday.service.handlers.reports import (
    build_recorder_overview,
    build_weekly_summary,
)
from procday.service.topics import MONTHLY_OVERVIEW, WEEKLY_SUMMARY

USER_ID = 1
TODAY = date.today()


def test_weekly_summary_lists_completed_and_unfinished_tasks(service):
    week_start = TODAY - timedelta(days=TODAY.weekday())
    done = service.create(TASK, title="done")
    service.update(TASK, done.id, status="completed")
    open_task = service.create(TASK, title="open", target_date=week_start + timedelta(days=2))
    service.create(TASK, title="next week", target_date=week_start + timedelta(days=8))

    summary = service.report(WEEKLY_SUMMARY, reference_date=TODAY)
    assert [task.id for task in summary.completed_tasks] == [done.id]
    assert [task.id for task in summary.unfinished_tasks] == [open_task.id]
    assert summary.completed_count == 1
    assert summary.unfinished_count == 1


def test_monthly_overview_totals_by_unit_and_tag(service):
    service.create(RECORD, title="Lunch", value=Decimal("12.50"), unit="USD", record_date=date(2026, 10, 15), tags=["food"])
    service.create(RECORD, title="Groceries", value=Decimal("6.00"), unit="USD", record_date=date(2026, 10, 20), tags=["food"])
    service.create(RECORD, title="Bus", value=Decimal("5.00"), unit="USD", record_date=date(2026, 10, 3), tags=["transport"])
    service.create(RECORD, title="Coffee", value=Decimal("3.00"), unit="EUR", record_date=date(2026, 10, 4), tags=["food"])
    service.create(RECORD, title="Dinner", value=Decimal("30.00"), unit="USD", record_date=date(2026, 11, 2), tags=["food"])

    overview = service.report(MONTHLY_OVERVIEW, year=2026, month=10)
    assert overview.month_start == date(2026, 10, 1)
    assert overview.record_count == 4
    assert overview.totals_by_unit == {"USD": Decimal("23.50"), "EUR": Decimal("3.00")}

    food_usd = next(entry for entry in overview.tag_totals if entry.tag == "food" and entry.unit == "USD")
    assert food_usd.total == Decimal("18.50")
    assert food_usd.count == 2


def test_build_weekly_summary_excludes_items_outside_the_week():
    monday = date(2026, 3, 2)
    done = Task(title="done", id=1, status="completed", completed_at=datetime(2026, 3, 4, 9, 0))
    done_last_week = Task(title="old", id=2, status="completed", completed_at=datetime(2026, 2, 27, 9, 0))
    open_sunday = Task(title="sunday", id=3, ddl_date=monday + timedelta(days=6))
    open_next_week = Task(title="next", id=4, target_date=monday + timedelta(days=7))

    summary = build_weekly_summary([done, done_last_week, open_sunday, open_next_week], monday + timedelta(days=2))
    assert summary.week_start == monday
    assert summary.week_end == monday + timedelta(days=6)
    assert [task.id for task in summary.completed_tasks] == [1]
    assert [task.id for task in summary.unfinished_tasks] == [3]


def test_build_recorder_overview_groups_by_unit_and_tag():
    records = [
        Recorder(title="a", value=Decimal("2"), unit="USD", tags=["food"]),
        Recorder(title="b", value=Decimal("3"), unit="USD", tags=[]),
    ]
    overview = build_recorder_overview(records, date(2026, 3, 1))
    assert overview.record_count == 2
    assert overview.totals_by_unit == {"USD": Decimal("5")}
    totals = {(entry.tag, entry.unit): entry.total for entry in overview.tag_totals}
    assert totals == {("food", "USD"): Decimal("2"), ("", "USD"): Decimal("3")}
