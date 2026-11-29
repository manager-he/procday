from datetime import date, time, timedelta

from procday.domain.kinds import TASK
from procday.domain.recurrence import RecurrenceRule


def test_quick_task_uses_defaults_and_appears_undated(app_service, run_app):
    output = run_app(app_service, ["1", "3", "Quick capture", "", "", "", "", "", "n", "b", "q"])

    task = app_service.get(TASK, 1)
    assert any("Created task 1: Quick capture" in line for line in output)
    assert task.status == "todo"
    assert task.priority == 4
    assert task.target_date is None and task.ddl_date is None
    assert task.tags == []


def test_empty_title_retries_until_nonempty(app_service, run_app):
    output = run_app(app_service, ["1", "3", "", "Valid title", "", "", "", "", "", "n", "b", "q"])

    assert "A value is required." in output
    assert app_service.get(TASK, 1).title == "Valid title"


def test_edit_task_keeps_defaults_and_dash_clears_optional_fields(app_service, run_app):
    item = app_service.create(TASK, title="Old title", description="Keep or clear", target_date=date.today(), target_time=time(9), ddl_date=date.today() + timedelta(days=1), ddl_time=time(10), priority=3, tags=["old"])
    output = run_app(app_service, ["1", "4", str(item.id), "New title", "-", "-", "-", "1", "new", "b", "q"])

    updated = app_service.get(TASK, item.id)
    assert any(f"Updated task {item.id}." in line for line in output)
    assert updated.title == "New title"
    assert updated.description is None or updated.description == ""
    assert updated.target_date is None and updated.target_time is None
    assert updated.ddl_date is None and updated.ddl_time is None
    assert updated.priority == 1
    assert updated.tags == ["new"]


def test_due_today_list_sorts_by_priority(app_service, run_app):
    today = date.today()
    app_service.create(TASK, title="Low priority", ddl_date=today, priority=4)
    app_service.create(TASK, title="Highest priority", ddl_date=today, priority=1)
    app_service.create(TASK, title="Middle priority", ddl_date=today, priority=2)

    output = run_app(app_service, ["1", "2", "b", "q"])
    rows = [line for line in output if any(title in line for title in ("Low priority", "Highest priority", "Middle priority"))]

    assert [next(title for title in ("Highest priority", "Middle priority", "Low priority") if title in row)
            for row in rows] == ["Highest priority", "Middle priority", "Low priority"]


def test_upcoming_list_can_sort_by_priority_before_date(app_service, run_app):
    today = date.today()
    app_service.create(TASK, title="Soon but lower", target_date=today, priority=4)
    app_service.create(TASK, title="Later but higher", target_date=today + timedelta(days=2), priority=1)

    output = run_app(app_service, ["1", "1", "7", "y", "b", "q"])
    rows = [line for line in output if "Soon but lower" in line or "Later but higher" in line]

    assert "Later but higher" in rows[0]
    assert "Soon but lower" in rows[1]


def test_complete_reopen_and_missing_task_error(app_service, run_app):
    item = app_service.create(TASK, title="Finish me")
    output = run_app(app_service, ["1", "5", str(item.id), "b", "1", "6", str(item.id), "b", "1", "5", "999", "b", "q"])

    assert app_service.get(TASK, item.id).status == "todo"
    assert any(f"Completed task {item.id}" in line for line in output)
    assert any(f"Reopened task {item.id}" in line for line in output)
    assert any("Error: task 999 not found" in line for line in output)


def test_recurring_task_is_materialized_when_listing_upcoming(app_service, run_app):
    today = date.today()
    end = (today + timedelta(days=2)).isoformat()
    output = run_app(app_service, ["1", "3", "Daily practice", "", today.isoformat(), "", "", "", "4", "practice", "y",
                                   "daily", "1", end, "b", "1", "1", "2", "n", "b", "q"])

    assert any("Daily practice" in line and "todo" in line for line in output)
    occurrences = app_service.list(TASK, days=2, include_undated=True)
    assert sum(task.title == "Daily practice" for task in occurrences) == 3


def test_series_wide_edit_asks_and_decline_changes_nothing(app_service, run_app):
    today = date.today()
    task = app_service.create(TASK, title="Standup", target_date=today, recurrence=RecurrenceRule("daily"))
    app_service.list(TASK, start=today, end=today + timedelta(days=1))
    edit = ["1", "4", str(task.id), "Daily sync", "", "", "", "", "", ""]

    output = run_app(app_service, [*edit, "n", "b", "q"])
    assert any("Change title on all 2 tasks in the series?" in line for line in output)
    assert any("Cancelled." in line for line in output)
    assert app_service.get(TASK, task.id).title == "Standup"

    output = run_app(app_service, [*edit, "y", "b", "q"])
    assert any(f"Updated task {task.id}." in line for line in output)
    assert {t.title for t in app_service.list(TASK, start=today, end=today + timedelta(days=1))} == {"Daily sync"}
