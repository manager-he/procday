from datetime import date

import pytest

from procday.console import Console
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service


class ScriptedInput:
    def __init__(self, lines):
        self.lines = iter(lines)

    def __call__(self, prompt=""):
        return next(self.lines)


@pytest.fixture
def service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, from_db=True)
    for uid in (1, 2, 3):
        service.create_user(f"name{uid}", uid=uid)
    return service


def run_console(service, lines):
    output = []
    Console(service, input_fn=ScriptedInput(lines), output_fn=output.append).run()
    return output


def test_quit_says_goodbye(service):
    output = run_console(service, ["q"])
    assert output[-1] == "Goodbye !"


def test_view_users_lists_seeded_users(service):
    output = run_console(service, ["1", "q"])
    assert "1-name1" in output
    assert "3-name3" in output


def test_unknown_option_reprompts(service):
    output = run_console(service, ["99", "q"])
    assert "Unknown option, try again." in output
    assert output[-1] == "Goodbye !"


def test_add_task_then_list_shows_it(service):
    output = run_console(service, ["2", "Buy milk", "", "3", "q"])
    assert "Created task 1: Buy milk" in output
    assert any(line.startswith("1 [todo] Buy milk") for line in output)


def test_add_task_rejects_empty_title(service):
    output = run_console(service, ["2", "", "", "q"])
    assert "Error: title must not be empty" in output


def test_add_task_rejects_invalid_deadline_then_accepts_valid(service):
    today = date.today().isoformat()
    output = run_console(service, ["2", "Pay rent", "not-a-date", today, "q"])
    assert "Invalid date." in output
    tasks = service.list_tasks_due_today(1)
    assert [task.title for task in tasks] == ["Pay rent"]


def test_complete_task_marks_it_completed(service):
    task = service.create_task(1, "Write report")
    output = run_console(service, ["4", str(task.id), "q"])
    assert f"Completed task {task.id}." in output
    assert service.list_tasks_starting(1, days=7)[0].status == "completed"


def test_complete_task_reports_missing_id(service):
    output = run_console(service, ["4", "abc", "999", "q"])
    assert "Please enter a number." in output
    assert "Error: task 999 not found" in output


def test_add_event_then_list_today(service):
    today = date.today().isoformat()
    output = run_console(service, ["5", "Lunch", today, "6", "q"])
    assert "Created event 1: Lunch" in output
    assert any(line.startswith("1 Lunch") for line in output)


def test_list_today_with_no_events(service):
    output = run_console(service, ["6", "q"])
    assert "No events today." in output
