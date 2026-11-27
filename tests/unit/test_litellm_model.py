"""The LiteLLM adapter: our chat messages to OpenAI's wire shape and back, and provider failures."""

import json
from types import SimpleNamespace

import pytest

from procday.domain.assistant import ToolCall, ToolSpec
from procday.domain.errors import ModelUnavailableError
from procday.llm.interface import ChatMessage
from procday.llm.litellm_model import LiteLLMChatModel

TOOL = ToolSpec("today", "Today's date.", {"type": "object", "properties": {}})


def response(content=None, tool_calls=()):
    calls = [SimpleNamespace(id=c_id, function=SimpleNamespace(name=name, arguments=args))
             for c_id, name, args in tool_calls]
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=calls))])


class Recorder:
    def __init__(self, reply):
        self.reply = reply
        self.kwargs = None

    def __call__(self, **kwargs):
        self.kwargs = kwargs
        return self.reply


def test_messages_and_tools_go_out_in_openai_shape():
    completion = Recorder(response("hi"))
    history = [
        ChatMessage("system", "rules"),
        ChatMessage("user", "what day?"),
        ChatMessage("assistant", "", tool_calls=(ToolCall("c1", "today", {}),)),
        ChatMessage("tool", '{"ok": true}', tool_call_id="c1"),
    ]
    LiteLLMChatModel("openai/test", completion).complete(history, [TOOL])
    sent = completion.kwargs
    assert sent["model"] == "openai/test"
    assert sent["messages"][2] == {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "type": "function", "function": {"name": "today", "arguments": "{}"}}]}
    assert sent["messages"][3] == {"role": "tool", "content": '{"ok": true}', "tool_call_id": "c1"}
    assert sent["tools"] == [{"type": "function", "function": {
        "name": "today", "description": "Today's date.", "parameters": {"type": "object", "properties": {}}}}]


def test_tool_calls_come_back_with_decoded_arguments():
    reply = response(None, [("c1", "get_task", json.dumps({"id": 3})), ("c2", "today", "not json")])
    message = LiteLLMChatModel("m", Recorder(reply)).complete([ChatMessage("user", "x")], [])
    assert message == ChatMessage("assistant", "", tool_calls=(ToolCall("c1", "get_task", {"id": 3}),
                                                                 ToolCall("c2", "today", {})))


def test_no_tools_are_sent_as_none():
    completion = Recorder(response("ok"))
    LiteLLMChatModel("m", completion).complete([ChatMessage("user", "x")], [])
    assert completion.kwargs["tools"] is None


def test_a_provider_failure_becomes_model_unavailable():
    def failing(**kwargs):
        raise ConnectionError("down")

    with pytest.raises(ModelUnavailableError, match="ConnectionError"):
        LiteLLMChatModel("m", failing).complete([ChatMessage("user", "x")], [])
