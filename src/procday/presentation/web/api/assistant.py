"""Assistant endpoints (Assistant 01-04): a plain-English conversation over the same service. Each endpoint
makes one assistant call; the assistant and the service decide everything."""

from threading import Lock
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Request, status

from procday.domain.assistant import AgentReply
from procday.domain.errors import NotFoundError
from procday.presentation.web.api.schemas import (
    AgentReplyOut,
    AssistantAnswerIn,
    AssistantMessageIn,
    AssistantStatusOut,
)
from procday.service.assistant.interface import AssistantInterface

NO_ASSISTANT = "no assistant; start procday-web with --model or $PROCDAY_MODEL"


class LockedAssistant(AssistantInterface):
    """Runs one assistant call at a time. The assistant keeps conversations in memory and is not
    thread-safe, while FastAPI runs plain endpoints on a thread pool."""

    def __init__(self, inner: AssistantInterface) -> None:
        self._inner = inner
        self._lock = Lock()

    def ask(self, message: str, conversation_id: Optional[str] = None) -> AgentReply:
        with self._lock:
            return self._inner.ask(message, conversation_id)

    def resolve(self, conversation_id: str, token: str, approve: bool) -> AgentReply:
        with self._lock:
            return self._inner.resolve(conversation_id, token, approve)

    def end(self, conversation_id: str) -> None:
        with self._lock:
            self._inner.end(conversation_id)


def _configured(request: Request) -> Optional[AssistantInterface]:
    return request.app.state.assistant


def _assistant(assistant: Annotated[Optional[AssistantInterface], Depends(_configured)]) -> AssistantInterface:
    if assistant is None:
        raise NotFoundError(NO_ASSISTANT)
    return assistant


AssistantDep = Annotated[AssistantInterface, Depends(_assistant)]
router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.get("", operation_id="get_assistant_status")
def assistant_status(assistant: Annotated[Optional[AssistantInterface], Depends(_configured)]) -> AssistantStatusOut:
    """Whether the assistant is available, so a frontend can show or hide it."""
    return AssistantStatusOut(available=assistant is not None)


@router.post("/messages", operation_id="ask_assistant")
def ask(body: AssistantMessageIn, assistant: AssistantDep) -> AgentReplyOut:
    """Send a message. 404 when the conversation expired (start a new one); 503 when the model failed."""
    return AgentReplyOut.of(assistant.ask(body.message, body.conversation_id))


@router.post("/confirmations", operation_id="answer_assistant")
def answer(body: AssistantAnswerIn, assistant: AssistantDep) -> AgentReplyOut:
    """The user's answer to a reply's `pending` question; on yes the held change runs."""
    return AgentReplyOut.of(assistant.resolve(body.conversation_id, body.token, body.approve))


@router.delete("/conversations/{conversation_id}", operation_id="end_conversation",
               status_code=status.HTTP_204_NO_CONTENT)
def end(conversation_id: str, assistant: AssistantDep) -> None:
    """Forget a conversation and anything it was waiting on; unknown ids are ignored."""
    assistant.end(conversation_id)
