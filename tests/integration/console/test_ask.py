"""The console's Ask section (Assistant 01-04) with a scripted model on the real service."""

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK
from procday.presentation.console import ConsoleApp
from procday.service.assistant.agent import Assistant
from procday.service.assistant.catalog import ToolCatalog
from tests.fakes import ScriptedModel, say, use
from tests.integration.console.conftest import ScriptedInput


def run_with(service, model, values):
    output = []
    assistant = Assistant(ToolCatalog(service), model)
    ConsoleApp(service, input_fn=ScriptedInput(values, output), output_fn=output.append, assistant=assistant).run()
    return output


def test_ask_is_offered_only_with_an_assistant(app_service, run_app):
    output = run_app(app_service, ["q"])
    assert not any("Ask" in line for line in output)
    output = run_with(app_service, ScriptedModel(), ["q"])
    assert any("a  Ask" in line for line in output)


def test_ask_creates_an_item_in_plain_english(app_service):
    model = ScriptedModel(use(("create_task", {"title": "Call mom"})), say("Added task 1 'Call mom'."))
    output = run_with(app_service, model, ["a", "add a task to call mom", "b", "q"])
    assert "Assistant: Added task 1 'Call mom'." in output
    assert app_service.get(TASK, 1).title == "Call mom"


@pytest.mark.parametrize("answer, kept", [("y", False), ("n", True)])
def test_the_user_answers_the_confirmation(app_service, answer, kept):
    task = app_service.create(TASK, title="Gym")
    model = ScriptedModel(use(("delete_task", {"id": task.id})), say("Done."))
    output = run_with(app_service, model, ["a", "delete gym", answer, "b", "q"])
    assert any(f"Delete task {task.id} 'Gym'?" in line for line in output)
    if kept:
        assert "Assistant: OK, nothing changed." in output
        assert app_service.get(TASK, task.id).title == "Gym"
    else:
        with pytest.raises(NotFoundError):
            app_service.get(TASK, task.id)


def test_new_starts_a_fresh_conversation(app_service):
    model = ScriptedModel(say("Hi."), say("Fresh."))
    run_with(app_service, model, ["a", "hello", ":new", "who am I talking to?", "b", "q"])
    assert [m.content for m in model.last_messages if m.role == "user"] == ["who am I talking to?"]


def test_a_model_failure_is_shown_and_the_section_continues(app_service):
    model = ScriptedModel(None, say("Back."))
    output = run_with(app_service, model, ["a", "hello", "hello again", "b", "q"])
    assert "Assistant unavailable: scripted failure" in output
    assert "Assistant: Back." in output
