"""`procday-mcp` facing a hostile or sloppy MCP client: bad tool names and arguments are tool errors, tool
annotations tell clients which tools change data, and no tool lets the client's model confirm."""

import json
from datetime import date

import pytest

from procday.domain.kinds import TASK
from procday.domain.recurrence import RecurrenceRule
from tests.integration.mcp.test_server import ERAS, answering, call, list_tools, text


@pytest.mark.parametrize("name, arguments", [
    ("create_task", {}),
    ("create_task", {"title": "x", "user_id": 2}),
    ("create_task", {"title": "x", "id": 5}),
    ("create_task", {"title": "x", "priority": "urgent"}),
    ("create_task", {"title": "x", "target_date": "next tuesday"}),
    ("get_task", {"id": "1 OR 1=1"}),
    ("get_task", {"id": -1}),
    ("find_tasks", {"days": 10_000}),
    ("today", {"extra": True}),
])
def test_bad_arguments_are_tool_errors_and_store_nothing(server, service, name, arguments):
    result = call(server, name, arguments)
    assert result.is_error
    assert service.list(TASK, include_undated=True) == []


def test_an_unknown_tool_is_refused(server):
    result = call(server, "drop_database", {})
    assert result.is_error


def test_no_tool_can_confirm(server):
    names = {tool.name for tool in list_tools(server)}
    assert not {name for name in names if "confirm" in name or "resolve" in name}


def test_annotations_mark_every_tool_that_changes_data(server):
    for tool in list_tools(server):
        changes = tool.name.split("_")[0] in ("create", "update", "delete", "rename")
        assert tool.annotations.read_only_hint is (not changes), tool.name


@pytest.mark.parametrize("mode", ERAS)
def test_a_series_wide_edit_asks_the_human(server, service, mode):
    task = service.create(TASK, title="Gym", target_date=date(2026, 3, 2), recurrence=RecurrenceRule("daily"))
    service.list(TASK, start=date(2026, 3, 2), end=date(2026, 3, 4))
    asked = []
    result = call(server, "update_task", {"id": task.id, "title": "Swim"}, mode=mode, handler=answering(None, asked))
    assert result.is_error and asked and "all 3 tasks" in asked[0]
    assert service.get(TASK, task.id).title == "Gym"


@pytest.mark.parametrize("mode", ERAS)
def test_a_tag_merge_asks_the_human(server, service, mode):
    service.create(TASK, title="a", tags=["snack"])
    service.create(TASK, title="b", tags=["food"])
    asked = []
    result = call(server, "rename_tag", {"old": "snack", "new": "food"}, mode=mode, handler=answering(True, asked))
    assert "into existing tag 'food'" in asked[0]
    assert json.loads(text(result)) == 1


def test_tool_results_never_carry_the_owner(server):
    result = call(server, "create_task", {"title": "x"})
    assert "user_id" not in json.loads(text(result))
