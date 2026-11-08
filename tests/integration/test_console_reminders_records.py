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
    service.create_user("name1", uid=1)
    return service


def run_console(service, lines):
    output = []
    Console(service, input_fn=ScriptedInput(lines), output_fn=output.append).run()
    return output


def test_reminder_add_list_finish_flow(service):
    output = run_console(service, ["7", "Buy fruit", "", "Shopping, home", "8", "n", "9", "1", "8", "y", "q"])
    assert "Created reminder 1: Buy fruit" in output
    assert "1 [todo] Buy fruit -" in output
    assert "Finished reminder 1." in output
    assert "1 [completed] Buy fruit -" in output


def test_record_flow_retries_bad_number_and_shows_overview(service):
    month = date.today().strftime("%Y-%m")
    output = run_console(service, ["11", "Lunch", "abc", "12.50", "USD", "", "", "Food", "16", month, "q"])
    assert "Please enter a number." in output
    assert any(line.startswith("Created record 1: Lunch") for line in output)
    assert f"{month}: 1 record(s)" in output
    assert any(line.startswith("total USD: ") and "12.5" in line for line in output)
    assert any(line.startswith("food USD:") and line.endswith("(1)") for line in output)


def test_record_unit_is_required(service):
    output = run_console(service, ["11", "Lunch", "1", "", "", "", "", "q"])
    assert "Error: unit must not be empty" in output
    assert output[-1] == "Goodbye !"
