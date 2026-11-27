"""The tool catalog (Assistant 01, MCP 01): service operations as JSON tools, defined from the request specs."""

import json
from datetime import date, time
from decimal import Decimal

import pytest

from procday.domain.assistant import ToolResult
from procday.domain.item import EVENT_STATUSES, TASK_STATUSES
from procday.domain.kinds import RECORD, TASK
from procday.persistence.factory import PersistenceFactory
from procday.service.assistant.catalog import ToolCatalog, to_json_text
from procday.service.operations import OPERATIONS
from procday.service.vocabulary import TASK_ORDERS
from procday.service.service import Service


@pytest.fixture
def service():
    """A service with confirmations on, as the assistant and the MCP server build it."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, confirmations=True)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def catalog(service):
    return ToolCatalog(service)


def spec(catalog, name):
    return next(spec for spec in catalog.specs() if spec.name == name)


def ok(result: ToolResult):
    assert result.ok, result.error
    return result.data


# The tools follow the service's specs.
def test_one_tool_per_operation_plus_today(catalog):
    names = [spec.name for spec in catalog.specs()]
    assert names == ["today", *(op.name for op in OPERATIONS)]
    assert {"today", "find_tasks", "get_record", "update_event", "delete_reminder", "agenda",
            "rename_tag"} <= set(names)


def test_tool_parameters_are_the_names_the_service_accepts(catalog):
    create = spec(catalog, "create_record").parameters
    assert set(create["properties"]) == {"title", "value", "unit", "description", "record_date", "record_class", "tags"}
    assert sorted(create["required"]) == ["title", "unit", "value"]
    assert spec(catalog, "update_task").parameters["required"] == ["id"]


def test_choices_come_from_the_service_vocabulary(catalog):
    task_status = spec(catalog, "update_task").parameters["properties"]["status"]["anyOf"][0]
    assert task_status["enum"] == list(TASK_STATUSES)
    event_status = spec(catalog, "update_event").parameters["properties"]["status"]["anyOf"][0]
    assert event_status["enum"] == list(EVENT_STATUSES)
    assert spec(catalog, "find_tasks").parameters["properties"]["order"]["anyOf"][0]["enum"] == list(TASK_ORDERS)


def test_reads_are_marked_read_only(catalog):
    read_only = {spec.name for spec in catalog.specs() if spec.read_only}
    assert {"today", "find_tasks", "get_task", "agenda", "tags"} <= read_only
    assert not read_only & {"create_task", "update_task", "delete_task", "rename_tag"}


# JSON in, service types through, JSON out.
def test_create_converts_iso_text_and_returns_timed_json(catalog, service):
    today = service.today()
    task = ok(catalog.call("create_task", {"title": "Call mom", "target_date": today.isoformat(),
                                           "target_time": "18:00", "priority": 2, "tags": ["Family"]}))
    stored = service.get(TASK, task["id"])
    assert (stored.target_date, stored.target_time, stored.priority, stored.tags) == (today, time(18), 2, ["family"])
    assert task["kind"] == "task" and task["target_time"] == "18:00:00"
    assert (task["days_to_start"], task["overdue"], task["finished"]) == (0, False, False)
    assert "user_id" not in task


def test_record_values_keep_their_exact_decimal(catalog, service):
    from_text = ok(catalog.call("create_record", {"title": "Lunch", "value": "12.50", "unit": "USD"}))
    from_number = ok(catalog.call("create_record", {"title": "Bus", "value": 0.1, "unit": "USD"}))
    assert service.get(RECORD, from_text["id"]).value == Decimal("12.50")
    assert service.get(RECORD, from_number["id"]).value == Decimal("0.1")
    assert from_text["value"] == "12.50"


def test_update_with_null_clears_a_field(catalog, service):
    task = ok(catalog.call("create_task", {"title": "Plan", "description": "notes"}))
    ok(catalog.call("update_task", {"id": task["id"], "description": None, "status": "completed"}))
    stored = service.get(TASK, task["id"])
    assert (stored.description, stored.status) == (None, "completed")


def test_recurrence_object_creates_a_series(catalog, service):
    start = service.today()
    created = ok(catalog.call("create_task", {"title": "Gym", "target_date": start.isoformat(),
                                              "recurrence": {"frequency": "daily", "max_occurrences": 3}}))
    series = ok(catalog.call("find_tasks", {"days": 5}))
    assert created["recurrence_id"] is not None
    assert [task["title"] for task in series] == ["Gym"] * 3


def test_report_and_tag_tools(catalog):
    ok(catalog.call("create_reminder", {"title": "Milk", "tags": ["shop"]}))
    ok(catalog.call("create_record", {"title": "Lunch", "value": "9", "unit": "USD", "tags": ["food"]}))
    assert ok(catalog.call("tags", {"kind": "reminder"})) == [["shop", 1]]
    assert ok(catalog.call("rename_tag", {"old": "shop", "new": "errands"})) == 1
    today = ok(catalog.call("today", {}))
    assert today["weekday"] == date.fromisoformat(today["today"]).strftime("%A")


# Errors come back as results the model can act on.
@pytest.mark.parametrize("name, arguments, message", [
    ("create_task", {"title": "X", "target_date": "next friday"}, "target_date: Input should be a valid date"),
    ("create_task", {"title": "X", "colour": "red"}, "create_task does not accept: colour"),
    ("create_task", {}, "create_task needs: title"),
    ("create_record", {"title": "X", "value": "lots", "unit": "USD"}, "value: Input should be a valid decimal"),
    ("create_task", {"title": "X", "recurrence": {"frequency": "hourly"}}, "recurrence.frequency: Input should be"),
    ("create_task", {"title": " "}, "title must not be empty"),
    ("get_task", {"id": 999}, "not found"),
    ("get_task", {"id": 1, "title": "x"}, "get_task does not accept: title"),
    ("tags", {"kind": "note"}, "kind: Value error, must be one of: task, event, reminder, record"),
    ("today", {"x": 1}, "today takes no arguments"),
    ("launch_rocket", {}, "unknown tool: launch_rocket"),
    ("find_tasks", ["not", "an", "object"], "arguments must be a JSON object"),
])
def test_bad_calls_return_an_error_result(catalog, name, arguments, message):
    result = catalog.call(name, arguments)
    assert not result.ok and result.confirmation is None
    assert message in result.error


# Sensitive calls wait for the human (Confirm 01).
def test_delete_waits_for_confirmation_and_changes_nothing(catalog, service):
    task = ok(catalog.call("create_task", {"title": "Gym"}))
    result = catalog.call("delete_task", {"id": task["id"]})
    assert not result.ok and result.error is None
    assert result.confirmation.question == f"Delete task {task['id']} 'Gym'?"
    assert service.get(TASK, task["id"]).title == "Gym"

    deleted = ok(catalog.confirm(result.confirmation.token))
    assert deleted["id"] == task["id"]
    assert not catalog.call("get_task", {"id": task["id"]}).ok


def test_a_confirmation_token_works_once(catalog):
    task = ok(catalog.call("create_task", {"title": "Gym"}))
    token = catalog.call("delete_task", {"id": task["id"]}).confirmation.token
    ok(catalog.confirm(token))
    assert "not found or expired" in catalog.confirm(token).error


def test_the_model_never_sees_a_confirmation_token(catalog):
    task = ok(catalog.call("create_task", {"title": "Gym"}))
    result = catalog.call("delete_task", {"id": task["id"]})
    assert result.confirmation.token not in to_json_text(result)
    assert json.loads(to_json_text(ToolResult(ok=True, data=[1]))) == {"ok": True, "data": [1]}
