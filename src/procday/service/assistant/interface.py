"""Service API for plain-English use (user stories Assistant 01-05, MCP 01-02).

ToolCatalogInterface  the service's operations as model tools: names, descriptions, JSON Schemas, and a
                      JSON-in, JSON-out `call`. Both the assistant and the MCP server use it, so the tool
                      list is defined once, from the request specs and domain constants.
AssistantInterface    a conversation with a language model that runs those tools for the user.

The catalog wraps a ServiceInterface built with confirmations on, and the assistant wraps a catalog; neither
changes what it wraps. Neither offers the model a way to confirm: a sensitive call comes back as a
PendingConfirmation, and only the front end, after asking the human, calls `confirm` / `resolve`.
"""

from abc import ABC, abstractmethod
from datetime import date
from typing import Any, Mapping, Optional, Sequence

from procday.domain.assistant import AgentReply, ToolResult, ToolSpec


class ToolCatalogInterface(ABC):
    @abstractmethod
    def today(self) -> date:
        """The service's today, so a model can resolve "tomorrow" or "next Friday"."""
        raise NotImplementedError

    @abstractmethod
    def specs(self) -> Sequence[ToolSpec]:
        """Every tool, in a stable order."""
        raise NotImplementedError

    @abstractmethod
    def call(self, name: str, arguments: Mapping[str, Any]) -> ToolResult:
        """Run one tool with JSON arguments (ISO dates and times, decimal strings) and return a
        JSON-ready result. Business errors (ProcdayError), an unknown tool, or bad arguments come back
        as an error result for the model to act on; ConfirmationRequired comes back as a confirmation
        result. System errors propagate."""
        raise NotImplementedError

    @abstractmethod
    def confirm(self, token: str) -> ToolResult:
        """Run a held request after the human said yes; the result the original call would have had.
        An unknown or expired token gives an error result. Never offered to a model as a tool."""
        raise NotImplementedError


class AssistantInterface(ABC):
    @abstractmethod
    def ask(self, message: str, conversation_id: Optional[str] = None) -> AgentReply:
        """Send the user's message and return the assistant's reply after the tools it ran.
        With no id, a new conversation starts; the reply carries its id. A new message while a
        confirmation is pending declines it. Raises InvalidInputError for an empty message,
        NotFoundError for an unknown or expired conversation, and ModelUnavailableError when the
        model fails (no change is made by a turn that fails before any tool runs)."""
        raise NotImplementedError

    @abstractmethod
    def resolve(self, conversation_id: str, token: str, approve: bool) -> AgentReply:
        """Give the human's answer to the reply's pending confirmation; on yes the held request runs.
        The assistant then reports the outcome. NotFoundError when the conversation or token is unknown."""
        raise NotImplementedError

    @abstractmethod
    def end(self, conversation_id: str) -> None:
        """Forget a conversation and any confirmation it holds; unknown ids are ignored."""
        raise NotImplementedError
