"""The assistant over HTTP (Assistant 01-04) with a scripted model on the real service."""

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK
from procday.presentation.web.api.app import create_app
from procday.service.assistant.agent import Assistant
from procday.service.assistant.catalog import ToolCatalog
from tests.fakes import ScriptedModel, say, use
from tests.integration.web.conftest import local_client


def chat(service, *replies):
    return local_client(create_app(service, assistant=Assistant(ToolCatalog(service), ScriptedModel(*replies))))


def test_without_a_model_the_assistant_is_unavailable(client):
    assert client.get("/api/assistant").json() == {"available": False}
    assert client.post("/api/assistant/messages", json={"message": "hi"}).status_code == 404


def test_a_message_runs_tools_and_reports_them(confirming_service):
    client = chat(confirming_service, use(("create_task", {"title": "Call mom"})), say("Added it."))
    assert client.get("/api/assistant").json() == {"available": True}
    reply = client.post("/api/assistant/messages", json={"message": "add call mom"}).json()
    assert reply["text"] == "Added it." and reply["pending"] is None
    assert reply["actions"] == [{"tool": "create_task", "ok": True, "error": None}]
    assert confirming_service.list(TASK, include_undated=True)[0].title == "Call mom"


@pytest.mark.parametrize("approve", [True, False])
def test_a_sensitive_change_waits_for_the_users_answer(confirming_service, approve):
    task = confirming_service.create(TASK, title="Gym")
    client = chat(confirming_service, use(("delete_task", {"id": task.id})), say("Deleted."))
    reply = client.post("/api/assistant/messages", json={"message": "delete gym"}).json()
    pending = reply["pending"]
    assert "Gym" in pending["question"]
    assert confirming_service.get(TASK, task.id).title == "Gym"

    answer = {"conversation_id": reply["conversation_id"], "token": pending["token"], "approve": approve}
    assert client.post("/api/assistant/confirmations", json=answer).status_code == 200
    if approve:
        with pytest.raises(NotFoundError):
            confirming_service.get(TASK, task.id)
    else:
        assert confirming_service.get(TASK, task.id).title == "Gym"


def test_an_ended_conversation_is_gone(confirming_service):
    client = chat(confirming_service, say("Hi."))
    conversation = client.post("/api/assistant/messages", json={"message": "hi"}).json()["conversation_id"]
    assert client.delete(f"/api/assistant/conversations/{conversation}").status_code == 204
    response = client.post("/api/assistant/messages", json={"message": "again", "conversation_id": conversation})
    assert response.status_code == 404


def test_a_failing_model_is_service_unavailable(confirming_service):
    client = chat(confirming_service, None)
    assert client.post("/api/assistant/messages", json={"message": "hi"}).status_code == 503
