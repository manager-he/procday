"""The assistant (Assistant 01-04): model and tool rounds, conversations, and human-only confirmation."""

import json
from datetime import datetime, timedelta

import pytest

from procday.domain.errors import InvalidInputError, ModelUnavailableError, NotFoundError
from procday.domain.kinds import TASK
from procday.persistence.factory import PersistenceFactory
from procday.service.assistant import agent
from procday.service.assistant.agent import DECLINED, DECLINED_REPLY, SKIPPED, STEP_LIMIT, Assistant
from procday.service.assistant.catalog import ToolCatalog
from procday.service.clock import Clock
from procday.service.service import Service
from tests.fakes import ScriptedModel, say, use


class MovableClock(Clock):
    def __init__(self) -> None:
        self.at = datetime(2026, 3, 6, 9, 0)  # A Friday.

    def now(self) -> datetime:
        return self.at


@pytest.fixture
def clock():
    return MovableClock()


@pytest.fixture
def service(clock):
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, clock=clock, confirmations=True)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def make(service, clock):
    def build(*replies):
        model = ScriptedModel(*replies)
        return Assistant(ToolCatalog(service), model, clock), model
    return build


def tool_results(messages):
    """Each tool message's decoded JSON, keyed by the call it answers."""
    return {m.tool_call_id: json.loads(m.content) for m in messages if m.role == "tool"}


def assert_every_call_answered(messages):
    """The chat format needs a tool message for every tool call before the conversation moves on."""
    answered = {m.tool_call_id for m in messages if m.role == "tool"}
    called = {call.id for m in messages for call in m.tool_calls}
    assert called == answered


# One turn.
def test_a_plain_answer_needs_no_tools(make):
    assistant, model = make(say("Hello!"))
    reply = assistant.ask("hi")
    assert (reply.text, reply.actions, reply.pending) == ("Hello!", (), None)
    assert [m.role for m in model.last_messages] == ["system", "user"]


def test_the_model_gets_every_tool_and_today(make, service):
    assistant, model = make(say("Friday."))
    assistant.ask("what day is it?")
    assert "Friday, 2026-03-06" in model.last_messages[0].content
    assert model.tools[0] == ToolCatalog(service).specs()


def test_tool_calls_run_and_their_results_go_back_to_the_model(make, service):
    assistant, model = make(use(("create_task", {"title": "Call mom", "target_date": "2026-03-07"})),
                            say("Added task 1 'Call mom' for tomorrow."))
    reply = assistant.ask("remind me to call mom tomorrow")
    assert reply.text == "Added task 1 'Call mom' for tomorrow."
    assert [action.call.name for action in reply.actions] == ["create_task"]
    assert service.get(TASK, 1).title == "Call mom"
    result = tool_results(model.last_messages)["call-create_task-0"]
    assert result["ok"] and result["data"]["days_to_start"] == 1


def test_a_rejected_call_goes_back_to_the_model_as_an_error(make):
    assistant, model = make(use(("get_task", {"id": 42})), say("There is no task 42."))
    reply = assistant.ask("show task 42")
    assert not reply.actions[0].result.ok
    assert tool_results(model.last_messages)["call-get_task-0"] == {"ok": False, "error": "task 42 not found"}


def test_a_turn_stops_after_the_round_limit(make, monkeypatch):
    monkeypatch.setattr(agent, "MAX_TOOL_ROUNDS", 2)
    assistant, _ = make(use(("today", {})), use(("today", {})))
    reply = assistant.ask("loop forever")
    assert reply.text == STEP_LIMIT and len(reply.actions) == 2


def test_a_model_failure_is_reported_and_the_conversation_survives(make):
    assistant, model = make(say("Hi."), None)
    first = assistant.ask("hi")
    with pytest.raises(ModelUnavailableError):
        assistant.ask("again", first.conversation_id)
    model.then(say("Back."))
    assert assistant.ask("again", first.conversation_id).text == "Back."


# Conversations.
def test_a_conversation_remembers_earlier_turns(make):
    assistant, model = make(say("Noted."), say("You said 'call mom'."))
    first = assistant.ask("call mom")
    second = assistant.ask("what did I say?", first.conversation_id)
    assert second.conversation_id == first.conversation_id
    assert [m.content for m in model.last_messages if m.role == "user"] == ["call mom", "what did I say?"]


def test_a_conversation_expires_after_idle_time(make, clock):
    assistant, _ = make(say("Hi."))
    reply = assistant.ask("hi")
    clock.at += agent.CONVERSATION_LIFETIME + timedelta(seconds=1)
    with pytest.raises(NotFoundError):
        assistant.ask("still there?", reply.conversation_id)


def test_end_forgets_a_conversation(make):
    assistant, _ = make(say("Hi."))
    reply = assistant.ask("hi")
    assistant.end(reply.conversation_id)
    assistant.end("never-existed")
    with pytest.raises(NotFoundError):
        assistant.ask("hello?", reply.conversation_id)


def test_an_empty_message_is_rejected(make):
    assistant, model = make()
    with pytest.raises(InvalidInputError):
        assistant.ask("   ")
    assert model.requests == []


def test_old_history_is_trimmed_from_a_user_message(make, monkeypatch):
    monkeypatch.setattr(agent, "MAX_HISTORY", 4)
    assistant, model = make(use(("today", {})), say("one"), say("two"), say("three"))
    first = assistant.ask("first")
    assistant.ask("second", first.conversation_id)
    assistant.ask("third", first.conversation_id)
    sent = model.last_messages[1:]
    assert sent[0].role == "user" and [m.content for m in sent if m.role == "user"] == ["second", "third"]
    assert_every_call_answered(sent)


# Confirmation is the human's (Assistant 04).
@pytest.fixture
def gym(service):
    return service.create(TASK, title="Gym")


def test_a_sensitive_call_ends_the_turn_with_a_question(make, service, gym):
    assistant, model = make(use(("delete_task", {"id": gym.id}), text="Deleting it."))
    reply = assistant.ask("delete gym")
    assert reply.pending.question == f"Delete task {gym.id} 'Gym'?"
    assert reply.text == "Deleting it."
    assert service.get(TASK, gym.id).title == "Gym"
    assert len(model.requests) == 1


def test_approving_runs_the_held_call_and_the_model_reports_it(make, service, gym):
    assistant, model = make(use(("delete_task", {"id": gym.id})), say("Deleted task 'Gym'."))
    pending = assistant.ask("delete gym")
    reply = assistant.resolve(pending.conversation_id, pending.pending.token, approve=True)
    assert reply.text == "Deleted task 'Gym'." and reply.pending is None
    assert reply.actions[0].result.ok
    with pytest.raises(NotFoundError):
        service.get(TASK, gym.id)
    assert tool_results(model.last_messages)["call-delete_task-0"]["ok"] is True


def test_declining_changes_nothing_and_says_so_without_the_model(make, service, gym):
    assistant, model = make(use(("delete_task", {"id": gym.id})), say("Kept it. Anything else?"))
    pending = assistant.ask("delete gym")
    reply = assistant.resolve(pending.conversation_id, pending.pending.token, approve=False)
    assert (reply.text, reply.pending) == (DECLINED_REPLY, None)
    assert not reply.actions[0].result.ok
    assert service.get(TASK, gym.id).title == "Gym"
    assert len(model.requests) == 1  # The model cannot misreport the answer.

    assistant.ask("thanks", pending.conversation_id)
    assert tool_results(model.last_messages)["call-delete_task-0"] == {"ok": False, "error": DECLINED}


def test_a_new_message_declines_a_pending_question(make, service, gym):
    assistant, model = make(use(("delete_task", {"id": gym.id})), say("Kept it. Hello!"))
    pending = assistant.ask("delete gym")
    assistant.ask("never mind", pending.conversation_id)
    with pytest.raises(NotFoundError):
        assistant.resolve(pending.conversation_id, pending.pending.token, approve=True)
    assert service.get(TASK, gym.id).title == "Gym"
    assert tool_results(model.last_messages)["call-delete_task-0"]["error"] == DECLINED


def test_calls_after_a_sensitive_one_wait_and_are_answered(make, service, gym):
    assistant, model = make(use(("delete_task", {"id": gym.id}), ("create_task", {"title": "Swim"})),
                            say("Done."))
    pending = assistant.ask("replace gym with swim")
    assert [action.call.name for action in pending.actions] == ["delete_task"]
    assert [task.title for task in service.list(TASK, include_undated=True)] == ["Gym"]
    assistant.resolve(pending.conversation_id, pending.pending.token, approve=True)
    assert tool_results(model.last_messages)["call-create_task-1"] == {"ok": False, "error": SKIPPED}
    assert_every_call_answered(model.last_messages)


def test_the_model_never_sees_the_token(make, gym):
    assistant, model = make(use(("delete_task", {"id": gym.id})), say("Deleted."))
    pending = assistant.ask("delete gym")
    assistant.resolve(pending.conversation_id, pending.pending.token, approve=True)
    sent = json.dumps([[m.content for m in request] for request in model.requests])
    assert pending.pending.token not in sent
    assert all(spec.name != "confirm" for spec in model.tools[0])


def test_resolve_needs_the_pending_token(make, gym):
    assistant, _ = make(use(("delete_task", {"id": gym.id})))
    pending = assistant.ask("delete gym")
    with pytest.raises(NotFoundError):
        assistant.resolve(pending.conversation_id, "guess", approve=True)
