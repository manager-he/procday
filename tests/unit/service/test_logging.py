"""What the service writes to the log: an id for diagnosis, never the user's content or secrets, and
never a line a caller can forge."""

import logging

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK
from procday.service.assistant.agent import Assistant
from procday.service.assistant.catalog import ToolCatalog
from tests.fakes import ScriptedModel
from tests.known_issues import known_issue

SECRET = "my bank PIN is 4321"


@pytest.fixture
def log(caplog):
    caplog.set_level(logging.DEBUG, logger="procday")
    return caplog


def messages(log):
    return [record.getMessage() for record in log.records]


def test_item_content_is_not_logged(confirming_service, log):
    task = confirming_service.create(TASK, title=SECRET, description=SECRET)
    confirming_service.update(TASK, task.id, title=SECRET + "!")
    catalog = ToolCatalog(confirming_service)
    catalog.call("create_task", {"title": SECRET})
    catalog.call("find_tasks", {})
    assert all(SECRET not in message for message in messages(log))


def test_service_calls_log_the_user_or_item_id(service, log):
    service.create(TASK, title="t")
    assert any("creating task for user 1" in message for message in messages(log))


def test_rejected_tool_calls_are_logged_as_warnings(confirming_service, log):
    ToolCatalog(confirming_service).call("get_task", {"id": 999})
    warning = next(record for record in log.records if record.levelno == logging.WARNING)
    assert "get_task id=999" in warning.getMessage()


@known_issue("Log lines carry unescaped caller text")
def test_a_tool_argument_cannot_forge_a_log_line(confirming_service, log):
    ToolCatalog(confirming_service).call("get_task", {"id": "1\n2026-01-01 - procday - ERROR - forged"})
    assert all("\n" not in message for message in messages(log))


@known_issue("Log lines carry unescaped caller text")
def test_a_conversation_id_cannot_forge_a_log_line(confirming_service, log):
    assistant = Assistant(ToolCatalog(confirming_service), ScriptedModel())
    with pytest.raises(NotFoundError):
        assistant.ask("hi", "x\nERROR forged")
    assert all("\n" not in message for message in messages(log))
