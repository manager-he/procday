from datetime import date, timedelta

from procday.domain.kinds import EVENT, TASK


def test_empty_lists_and_empty_tag_catalog_are_explained(app_service, run_app):
    today = date.today()
    tomorrow = today + timedelta(days=1)
    output = run_app(app_service, ["1", "1", "7", "n", "b", "1", "2", "b",
                                  "2", "1", "b", "2", "2", today.isoformat(), tomorrow.isoformat(), "b",
                                  "3", "1", "n", "", "b",
                                  "4", "2", today.isoformat(), today.isoformat(), "", "b", "4", "5", "b", "q"])

    assert output.count("No tasks found.") == 2
    assert output.count("No events found.") == 2
    assert "No reminders found." in output
    assert "No records found." in output
    assert "No tags found." in output


def test_cancelled_task_creation_does_not_persist(app_service, run_app):
    output = run_app(app_service, ["1", "3", "Do not save", ":cancel", "b", "q"])

    assert "Cancelled." in output
    assert app_service.list(TASK, days=7, include_undated=True) == []


def test_editing_task_with_an_event_id_reports_a_type_safe_error(app_service, run_app):
    event = app_service.create(EVENT, title="Not a task")
    output = run_app(app_service, ["1", "4", str(event.id), "q"])

    assert any(f"Error: task {event.id} not found" in line for line in output)
