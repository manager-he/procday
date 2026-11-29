"""CatalogTool pieces that a real MCP client cannot easily reach: how a retried call's answer is read, and
which call a sealed request state may settle."""

import asyncio
from types import SimpleNamespace

import pytest
from mcp.types import ElicitResult

from procday.domain.assistant import ToolResult
from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK
from procday.presentation.mcp import server
from procday.presentation.mcp.server import CONFIRM_KEY, CatalogTool, _approved, _seal, _to_mcp
from procday.service.assistant.catalog import ToolCatalog


@pytest.mark.parametrize("answer, approved", [
    (ElicitResult(action="accept", content={"value": True}), True),
    (ElicitResult(action="accept", content={"value": False}), False),
    (ElicitResult(action="accept", content={"value": "true"}), True),  # Pydantic's lax booleans.
    (ElicitResult(action="accept", content={"value": "no"}), False),
    (ElicitResult(action="accept", content={"value": "maybe"}), False),
    (ElicitResult(action="accept", content={"other": True}), False),
    (ElicitResult(action="accept", content=None), False),
    (ElicitResult(action="decline"), False),
    (ElicitResult(action="cancel"), False),
])
def test_only_an_explicit_yes_approves(answer, approved):
    assert _approved(answer) is approved


def test_an_error_result_without_a_message_still_says_it_failed():
    result = _to_mcp(ToolResult(ok=False))
    assert result.is_error


def retried(monkeypatch, tool, state, answer):
    """Run `tool` as the retried call of an MCP 2026-07-28 round carrying `state` and `answer`."""
    ctx = SimpleNamespace(request_state=state, input_responses={CONFIRM_KEY: answer})
    monkeypatch.setattr(server, "get_context", lambda: ctx)
    return asyncio.run(tool.run({}))


def held_delete(confirming_service):
    catalog = ToolCatalog(confirming_service)
    task = confirming_service.create(TASK, title="Gym")
    pending = catalog.call("delete_task", {"id": task.id}).confirmation
    tools = {spec.name: CatalogTool.of(catalog, spec) for spec in catalog.specs()}
    return task, _seal("delete_task", pending.token), tools


def test_a_retried_call_with_a_yes_runs_its_held_request(confirming_service, monkeypatch):
    task, state, tools = held_delete(confirming_service)
    retried(monkeypatch, tools["delete_task"], state, ElicitResult(action="accept", content={"value": True}))
    with pytest.raises(NotFoundError):
        confirming_service.get(TASK, task.id)


def test_a_retried_call_with_a_no_changes_nothing(confirming_service, monkeypatch):
    task, state, tools = held_delete(confirming_service)
    result = retried(monkeypatch, tools["delete_task"], state, ElicitResult(action="decline"))
    assert result.is_error
    assert confirming_service.get(TASK, task.id).title == "Gym"


def test_a_retried_call_without_an_answer_changes_nothing(confirming_service, monkeypatch):
    task, state, tools = held_delete(confirming_service)
    retried(monkeypatch, tools["delete_task"], state, None)
    assert confirming_service.get(TASK, task.id).title == "Gym"


def test_a_held_delete_cannot_be_settled_through_another_tool(confirming_service, monkeypatch):
    task, state, tools = held_delete(confirming_service)
    retried(monkeypatch, tools["get_task"], state, ElicitResult(action="accept", content={"value": True}))
    assert confirming_service.get(TASK, task.id).title == "Gym"


@pytest.mark.parametrize("forged", ["not json", '"a string"', '{"tool": "delete_task"}', "[]"])
def test_a_state_the_server_did_not_seal_changes_nothing(confirming_service, monkeypatch, forged):
    task, _state, tools = held_delete(confirming_service)
    result = retried(monkeypatch, tools["delete_task"], forged, ElicitResult(action="accept", content={"value": True}))
    assert result.is_error
    assert confirming_service.get(TASK, task.id).title == "Gym"
