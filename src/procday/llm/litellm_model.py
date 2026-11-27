"""ChatModel on LiteLLM: one OpenAI-shaped API for OpenAI, Anthropic, Gemini, and local Ollama models.
The model string picks the provider (for example "openai/gpt-5-mini" or "ollama/llama3.1"); API keys come
from the provider's own environment variables and never pass through procday."""

import json
from typing import Any, Callable, Optional, Sequence

import litellm

from procday.domain.assistant import ToolCall, ToolSpec
from procday.domain.errors import ModelUnavailableError
from procday.llm.interface import ChatMessage
from procday.logging.logging import get_logger

logger = get_logger(__name__)
litellm.suppress_debug_info = True  # LiteLLM prints hints to stdout, which belongs to the console UI.


class LiteLLMChatModel:
    """`completion` is LiteLLM's by default; tests pass a stand-in with the same signature."""

    def __init__(self, model: str, completion: Optional[Callable[..., Any]] = None) -> None:
        self._model = model
        self._completion = completion or litellm.completion

    def complete(self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec]) -> ChatMessage:
        try:
            response = self._completion(model=self._model, messages=[_wire_message(m) for m in messages],
                                        tools=[_wire_tool(t) for t in tools] or None)
        except Exception as error:  # LiteLLM raises a different type per provider and failure.
            logger.error(f"LiteLLMChatModel.complete: model {self._model} failed: {type(error).__name__}: {error}")
            raise ModelUnavailableError(f"the language model {self._model} failed ({type(error).__name__}). Check the "
                                        f"model name and its API key; details are in the log.") from error
        return _from_wire(response.choices[0].message)


def _wire_message(message: ChatMessage) -> dict[str, Any]:
    wire: dict[str, Any] = {"role": message.role, "content": message.content}
    if message.tool_calls:
        wire["content"] = message.content or None
        wire["tool_calls"] = [
            {"id": call.id, "type": "function",
             "function": {"name": call.name, "arguments": json.dumps(dict(call.arguments))}}
            for call in message.tool_calls
        ]
    if message.tool_call_id is not None:
        wire["tool_call_id"] = message.tool_call_id
    return wire


def _wire_tool(tool: ToolSpec) -> dict[str, Any]:
    return {"type": "function",
            "function": {"name": tool.name, "description": tool.description, "parameters": dict(tool.parameters)}}


def _from_wire(message: Any) -> ChatMessage:
    calls = tuple(ToolCall(call.id, call.function.name, _arguments(call.function.name, call.function.arguments))
                  for call in message.tool_calls or ())
    return ChatMessage("assistant", message.content or "", tool_calls=calls)


def _arguments(name: str, text: Optional[str]) -> dict[str, Any]:
    """Decoded tool arguments. Malformed JSON becomes no arguments; the tool then reports what is missing,
    and the model can try again."""
    try:
        arguments = json.loads(text or "{}")
    except json.JSONDecodeError:
        logger.warning(f"LiteLLMChatModel: tool {name} got arguments that are not JSON")
        return {}
    return arguments if isinstance(arguments, dict) else {}
