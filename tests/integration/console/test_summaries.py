"""Summaries section: weekly task summary and monthly record overview."""

from datetime import date, timedelta
from decimal import Decimal

from procday.domain.kinds import RECORD, TASK
from procday.service.service import Service
from tests.known_issues import known_issue


def test_weekly_summary_lists_completed_and_unfinished_tasks(app_service, run_app):
    today = date.today()
    completed = app_service.create(TASK, title="Completed this week")
    app_service.update(TASK, completed.id, status="completed")
    app_service.create(TASK, title="Still to do", target_date=today)

    output = run_app(app_service, ["5", "1", "", "b", "q"])

    assert any("Completed (1)" in line for line in output)
    assert any("Completed this week" in line for line in output)
    assert any("Unfinished (1)" in line for line in output)
    assert any("Still to do" in line for line in output)


def test_monthly_overview_defaults_to_last_month(app_service, run_app):
    previous_month = date.today().replace(day=1) - timedelta(days=1)
    app_service.create(RECORD, title="Transit", value=Decimal("18.00"), unit="USD", record_date=previous_month, tags=["travel"])
    app_service.create(RECORD, title="Lunch", value=Decimal("6.00"), unit="USD", record_date=previous_month, tags=["food"])
    app_service.create(RECORD, title="Study", value=Decimal("40"), unit="minutes", record_date=previous_month, tags=["learning"])

    output = run_app(app_service, ["5", "2", "", "b", "q"])

    assert any(f"{previous_month:%Y-%m}: 3 record(s)" in line for line in output)
    assert any("Total USD: 24.00" in line for line in output)
    assert any("Total minutes: 40" in line for line in output)
    tag_rows = [line for line in output if any(tag in line for tag in ("learning", "travel", "food"))]
    assert [next(tag for tag in ("learning", "travel", "food") if tag in row) for row in tag_rows] == [
        "learning", "travel", "food"
    ]


@known_issue("Console summaries use the system date")
def test_summary_defaults_come_from_the_service_today(run_app, factory, clock):
    """On a service whose today is 2026-03-02, the default week and month follow that day."""
    service = Service(factory, clock=clock)
    service.set_up_user("Tester")
    output = run_app(service, ["5", "1", "", "2", "", "b", "q"])
    assert "Week: 2026-03-02 through 2026-03-08" in output
    assert "2026-02: 0 record(s)" in output
