"""Test doubles shared by unit and integration tests."""

from datetime import datetime, timedelta
from typing import Any, Sequence

from procday.domain.assistant import ToolCall, ToolSpec
from procday.domain.errors import ModelUnavailableError
from procday.llm.interface import ChatMessage
from procday.service.clock import Clock


class FixedClock(Clock):
    """A clock that stands still until the test moves it."""

    def __init__(self, at: datetime = datetime(2026, 3, 2, 9, 0)) -> None:
        self.at = at

    def now(self) -> datetime:
        return self.at

    def advance(self, **delta: float) -> None:
        self.at += timedelta(**delta)


def say(text: str) -> ChatMessage:
    """A model reply in plain text."""
    return ChatMessage("assistant", text)


def use(*calls: tuple[str, dict[str, Any]], text: str = "") -> ChatMessage:
    """A model reply that calls tools, given as (name, arguments) pairs."""
    tool_calls = tuple(ToolCall(f"call-{name}-{index}", name, arguments)
                       for index, (name, arguments) in enumerate(calls))
    return ChatMessage("assistant", text, tool_calls=tool_calls)


class ScriptedModel:
    """A ChatModel that returns preset replies in order and records every request it gets.
    A reply of None raises ModelUnavailableError, as a failing provider would."""

    def __init__(self, *replies: ChatMessage | None) -> None:
        self._replies = list(replies)
        self.requests: list[list[ChatMessage]] = []
        self.tools: list[Sequence[ToolSpec]] = []

    def complete(self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]) -> ChatMessage:
        self.requests.append(list(messages))
        self.tools.append(tools)
        if not self._replies:
            raise AssertionError("the scripted model ran out of replies")
        reply = self._replies.pop(0)
        if reply is None:
            raise ModelUnavailableError("scripted failure")
        return reply

    def then(self, *replies: ChatMessage | None) -> "ScriptedModel":
        self._replies.extend(replies)
        return self

    @property
    def last_messages(self) -> list[ChatMessage]:
        return self.requests[-1]
