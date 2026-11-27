"""Ask in plain English (Assistant 01-04). The assistant does the work; this flow only reads lines, shows
replies, and puts any confirmation question to the user."""

from typing import Optional

from procday.domain.assistant import AgentReply
from procday.domain.errors import ModelUnavailableError, NotFoundError
from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.prompts import CancelFlow
from procday.service.assistant.interface import AssistantInterface

BACK = "b"
NEW = ":new"
HELP = f"\nAsk in plain English. '{NEW}' starts a new conversation, '{BACK}' goes back."


def run(ctx: ConsoleContext) -> None:
    assistant = ctx.assistant
    if assistant is None:  # The app offers this section only with an assistant.
        return
    ctx.terminal.write(HELP)
    conversation: Optional[str] = None
    try:
        while True:
            message = ctx.terminal.read("You: ").strip()
            if message == BACK:
                return
            if message == NEW:
                _end(assistant, conversation)
                conversation = None
                ctx.terminal.write("New conversation.")
            elif message:
                conversation = _turn(ctx, assistant, message, conversation)
    finally:
        _end(assistant, conversation)


def _turn(ctx: ConsoleContext, assistant: AssistantInterface, message: str,
          conversation: Optional[str]) -> Optional[str]:
    """Send one message and settle any confirmation it raises; returns the conversation to continue."""
    try:
        try:
            reply = assistant.ask(message, conversation)
        except NotFoundError:
            ctx.terminal.write("(That conversation expired; starting a new one.)")
            reply = assistant.ask(message)
        _show(ctx, reply)
        while reply.pending is not None:
            approve = _confirm(ctx, reply.pending.question)
            reply = assistant.resolve(reply.conversation_id, reply.pending.token, approve)
            _show(ctx, reply)
        return reply.conversation_id
    except ModelUnavailableError as error:
        ctx.terminal.write(f"Assistant unavailable: {error}")
        return conversation


def _confirm(ctx: ConsoleContext, question: str) -> bool:
    try:
        return ctx.prompter.yes_no(question, False)
    except CancelFlow:
        return False


def _show(ctx: ConsoleContext, reply: AgentReply) -> None:
    if reply.text:
        ctx.terminal.write(f"Assistant: {reply.text}")


def _end(assistant: AssistantInterface, conversation: Optional[str]) -> None:
    if conversation is not None:
        assistant.end(conversation)
