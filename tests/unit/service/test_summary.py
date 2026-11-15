from datetime import date, datetime, timedelta
from decimal import Decimal

from procday.domain.item import Recorder, Task
from procday.service.summary import build_recorder_overview, build_weekly_summary

USER_ID = 1
TODAY = date.today()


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


def test_monthly_overview_totals_by_unit_and_tag(service):
    service.create_record(USER_ID, "Lunch", Decimal("12.50"), "USD", record_date=date(2026, 10, 15), tags=["food"])
    service.create_record(USER_ID, "Groceries", Decimal("6.00"), "USD", record_date=date(2026, 10, 20), tags=["food"])
    service.create_record(USER_ID, "Bus", Decimal("5.00"), "USD", record_date=date(2026, 10, 3), tags=["transport"])
    service.create_record(USER_ID, "Coffee", Decimal("3.00"), "EUR", record_date=date(2026, 10, 4), tags=["food"])
    service.create_record(USER_ID, "Dinner", Decimal("30.00"), "USD", record_date=date(2026, 11, 2), tags=["food"])

    overview = service.monthly_recorder_overview(USER_ID, 2026, 10)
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
