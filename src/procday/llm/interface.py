"""The language-model port. The service imports only this module; adapters (LiteLLM, the OpenAI SDK,
a scripted fake for tests) implement `ChatModel`, the same way persistence implements its interfaces."""

from dataclasses import dataclass
from typing import Literal, Optional, Protocol, Sequence

from procday.domain.assistant import ToolCall, ToolSpec

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class ChatMessage:
    """One message in OpenAI chat shape. An assistant message may carry `tool_calls`; a tool message
    answers one of them through `tool_call_id` with the result as JSON text in `content`."""

    role: Role
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: Optional[str] = None


class ChatModel(Protocol):
    """A chat model that can call tools."""

    def complete(self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]) -> ChatMessage:
        """The model's next assistant message: text, tool calls, or both.
        Raises ModelUnavailableError when the model is not configured or the provider fails."""
        ...
