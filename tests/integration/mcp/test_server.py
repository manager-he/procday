"""`procday-mcp` (MCP 01-02) through a real MCP client in memory, on both protocol eras:
"auto" negotiates MCP 2026-07-28 (input-required rounds); "legacy" uses server-pushed elicitation."""

import asyncio
import json

import pytest
from fastmcp import Client
from fastmcp.client.elicitation import ElicitResult

from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK
from procday.persistence.factory import PersistenceFactory
from procday.presentation.mcp.server import NO_ELICITATION, NOT_CHANGED, build_server
from procday.service.assistant.catalog import ToolCatalog
from procday.service.service import Service

ERAS = ["auto", "legacy"]


@pytest.fixture
def service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, confirmations=True)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def server(service):
    return build_server(ToolCatalog(service))


def answering(value, asked):
    """An elicitation handler: accept with `value`, or decline when it is None; questions go to `asked`."""
    async def handler(message, response_type, params, context):
        asked.append(message)
        if value is None:
            return ElicitResult(action="decline")
        return ElicitResult(action="accept", content={"value": value})
    return handler


def call(server, name, arguments, *, mode="auto", handler=None):
    async def run():
        async with Client(server, mode=mode, elicitation_handler=handler) as client:
            return await client.call_tool(name, arguments, raise_on_error=False)
    return asyncio.run(run())


def text(result):
    return result.content[0].text


def test_every_catalog_tool_is_served_with_its_schema(server, service):
    async def listed():
        async with Client(server) as client:
            return await client.list_tools()

    tools = {tool.name: tool for tool in asyncio.run(listed())}
    specs = ToolCatalog(service).specs()
    assert set(tools) == {spec.name for spec in specs}
    create = next(spec for spec in specs if spec.name == "create_task")
    assert tools["create_task"].input_schema == create.parameters
    assert tools["find_tasks"].annotations.read_only_hint is True
    assert tools["delete_task"].annotations.read_only_hint is False


def test_a_call_runs_one_service_call(server, service):
    result = call(server, "create_task", {"title": "Call mom", "priority": 2})
    task = json.loads(text(result))
    assert not result.is_error
    assert service.get(TASK, task["id"]).priority == 2


def test_a_business_error_is_a_tool_error(server):
    result = call(server, "get_task", {"id": 99})
    assert result.is_error and "not found" in text(result)


@pytest.mark.parametrize("mode", ERAS)
def test_the_user_approves_a_delete(server, service, mode):
    task = service.create(TASK, title="Gym")
    asked = []
    result = call(server, "delete_task", {"id": task.id}, mode=mode, handler=answering(True, asked))
    assert asked == [f"Delete task {task.id} 'Gym'?"]
    assert json.loads(text(result))["id"] == task.id
    with pytest.raises(NotFoundError):
        service.get(TASK, task.id)


@pytest.mark.parametrize("mode", ERAS)
@pytest.mark.parametrize("answer", [False, None], ids=["unticked", "declined"])
def test_anything_but_a_yes_changes_nothing(server, service, mode, answer):
    task = service.create(TASK, title="Gym")
    result = call(server, "delete_task", {"id": task.id}, mode=mode, handler=answering(answer, []))
    assert result.is_error and text(result) == NOT_CHANGED
    assert service.get(TASK, task.id).title == "Gym"


def test_a_client_that_cannot_ask_is_refused(server, service):
    task = service.create(TASK, title="Gym")
    result = call(server, "delete_task", {"id": task.id}, mode="legacy")
    assert result.is_error and text(result) == NO_ELICITATION
    assert service.get(TASK, task.id).title == "Gym"
