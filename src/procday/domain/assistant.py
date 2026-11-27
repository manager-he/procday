"""Assistant and tool data (user stories Assistant 01-05, MCP 01-02): plain data shared by the service,
the language-model adapter, and the front ends. No behavior."""

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class ToolSpec:
    """One operation offered to a language model: a unique snake_case `name`, a `description` the model
    reads to choose it, and `parameters` as a JSON Schema object. `read_only` tools never change data."""

    name: str
    description: str
    parameters: Mapping[str, Any]
    read_only: bool = False


@dataclass(frozen=True)
class ToolCall:
    """A model's request to run one tool with JSON arguments; `id` pairs it with its result."""

    id: str
    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PendingConfirmation:
    """A sensitive request the service is holding (Confirm 01): the question for the human and the
    single-use token that runs it."""

    token: str
    question: str


@dataclass(frozen=True)
class ToolResult:
    """What one tool call produced, JSON-ready. Exactly one outcome holds:
    ok with `data`; an `error` message the model can act on; or a `confirmation` waiting for the human."""

    ok: bool
    data: Any = None
    error: Optional[str] = None
    confirmation: Optional[PendingConfirmation] = None


@dataclass(frozen=True)
class AgentAction:
    """One tool the assistant ran during a turn, so a front end can show what changed."""

    call: ToolCall
    result: ToolResult


@dataclass(frozen=True)
class AgentReply:
    """The assistant's answer to one message: its `text`, the `actions` it ran, and a `pending`
    confirmation the front end must put to the user before anything sensitive happens."""

    conversation_id: str
    text: str
    actions: tuple[AgentAction, ...] = ()
    pending: Optional[PendingConfirmation] = None
