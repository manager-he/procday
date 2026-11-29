"""`procday-mcp` (MCP 01-02): the planner's tools for MCP clients such as Claude Desktop, over stdio on
this machine. A thin adapter: each MCP tool is one catalog tool and each call is one catalog call.

Sensitive calls (Confirm 01) are put to the human through the client, never to its model:
    MCP 2026-07-28 and later  the tool returns an input-required result asking the client to elicit a yes;
                              the token rides in the sealed request state, and the retried call carries
                              the answer.
                              The state names the tool too, so it settles only a retry of the call
                              that raised it.
    earlier MCP versions      the tool asks with `ctx.elicit` and waits.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_context
from fastmcp.server.elicitation import (
    AcceptedElicitation,
    handle_elicit_accept,
    parse_elicit_response_type,
)
from fastmcp.tools.base import InputRequiredToolResult, Tool, ToolResult
from mcp.shared.exceptions import MCPError
from mcp.types import (
    ElicitRequest,
    ElicitRequestFormParams,
    ElicitResult,
    InputRequiredResult,
    ToolAnnotations,
)
from mcp_types.version import MODERN_PROTOCOL_VERSIONS
from pydantic import PrivateAttr

from procday.bootstrap import build_service, setup_logging
from procday.domain.assistant import PendingConfirmation, ToolSpec
from procday.domain.assistant import ToolResult as CatalogResult
from procday.logging.logging import get_logger
from procday.service.assistant.catalog import ToolCatalog
from procday.service.assistant.interface import ToolCatalogInterface

logger = get_logger(__name__)

INSTRUCTIONS = """ProcDay is the user's personal planner: tasks, events, reminders, and records (things that \
happened, with a value and unit). Call `today` first to resolve relative dates. Look an item up before \
changing it. Deletes, tag merges, and edits to a whole recurring series ask the user to confirm."""

CONFIRM_KEY = "confirm"
APPROVAL_TITLE = "Yes, do it"
APPROVAL = parse_elicit_response_type(bool, response_title=APPROVAL_TITLE)
NO_ELICITATION = "This change needs the user's confirmation, and this client cannot ask for it. " \
                 "Make the change in the ProcDay console or web app."
NOT_CHANGED = "The user declined; nothing changed."


class CatalogTool(Tool):
    """One catalog tool served over MCP."""

    _catalog: ToolCatalogInterface = PrivateAttr()

    @classmethod
    def of(cls, catalog: ToolCatalogInterface, spec: ToolSpec) -> "CatalogTool":
        tool = cls(name=spec.name, description=spec.description, parameters=dict(spec.parameters),
                   annotations=ToolAnnotations(read_only_hint=spec.read_only))
        tool._catalog = catalog
        return tool

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        # The service is synchronous and quick; it runs on the event loop so an in-memory dev database,
        # which lives on one thread, keeps working.
        ctx = get_context()
        if ctx.request_state is not None:
            return self._answered(ctx)
        result = self._catalog.call(self.name, arguments)
        if result.confirmation is None:
            return _to_mcp(result)
        logger.info(f"MCP: {self.name} asks the user to confirm")
        if _is_modern(ctx):
            return InputRequiredToolResult(_ask(self.name, result.confirmation))
        return await self._elicit(ctx, result.confirmation)

    def _answered(self, ctx: Context) -> ToolResult:
        """The retried call of a 2026-07-28 connection, carrying the user's answer."""
        token = _unseal(ctx.request_state, self.name)
        if token is None:
            logger.warning(f"MCP: {self.name} got a request state it did not raise")
            return _to_mcp(CatalogResult(ok=False, error=NOT_CHANGED))
        answer = (ctx.input_responses or {}).get(CONFIRM_KEY)
        return self._settle(token, isinstance(answer, ElicitResult) and _approved(answer))

    async def _elicit(self, ctx: Context, pending: PendingConfirmation) -> ToolResult:
        try:
            answer = await ctx.elicit(pending.question, bool, response_title=APPROVAL_TITLE)
        except (MCPError, ToolError) as error:
            logger.warning(f"MCP: {self.name} could not ask for confirmation: {error}")
            return _to_mcp(CatalogResult(ok=False, error=NO_ELICITATION))
        return self._settle(pending.token, isinstance(answer, AcceptedElicitation) and answer.data is True)

    def _settle(self, token: str, approved: bool) -> ToolResult:
        logger.info(f"MCP: {self.name} {'approved' if approved else 'declined'} by the user")
        return _to_mcp(self._catalog.confirm(token) if approved else CatalogResult(ok=False, error=NOT_CHANGED))


def _seal(tool: str, token: str) -> str:
    """The request state for a held call: its token, bound to the tool that raised it."""
    return json.dumps({"tool": tool, "token": token})


def _unseal(state: str, tool: str) -> str | None:
    """The token in `state` if `tool` raised it, else None."""
    try:
        sealed = json.loads(state)
    except (TypeError, ValueError):
        return None
    if not isinstance(sealed, dict) or sealed.get("tool") != tool or not isinstance(sealed.get("token"), str):
        return None
    return sealed["token"]


def _is_modern(ctx: Context) -> bool:
    """True on MCP versions where a server can no longer push requests to the client."""
    request = ctx.request_context
    return request is not None and request.protocol_version in MODERN_PROTOCOL_VERSIONS


def _ask(tool: str, pending: PendingConfirmation) -> InputRequiredResult:
    question = ElicitRequest(params=ElicitRequestFormParams(message=pending.question,
                                                            requested_schema=APPROVAL.schema))
    return InputRequiredResult(input_requests={CONFIRM_KEY: question}, request_state=_seal(tool, pending.token))


def _approved(answer: ElicitResult) -> bool:
    if answer.action != "accept":
        return False
    try:
        return handle_elicit_accept(APPROVAL, answer.content).data is True
    except ValueError:
        return False


def _to_mcp(result: CatalogResult) -> ToolResult:
    if result.ok:
        return ToolResult(content=json.dumps(result.data, ensure_ascii=False))
    return ToolResult(content=result.error or "failed", is_error=True)


def build_server(catalog: ToolCatalogInterface) -> FastMCP:
    server = FastMCP("procday", instructions=INSTRUCTIONS)
    for spec in catalog.specs():
        server.add_tool(CatalogTool.of(catalog, spec))
    return server


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="ProcDay MCP server (stdio)")
    parser.add_argument("--dev", action="store_true", help="use temporary SQLite storage and load sample data")
    parser.add_argument("--db", type=Path, help="SQLite database file (default: ~/.procday/procday.db)")
    args = parser.parse_args(argv)
    if args.dev and args.db is not None:
        parser.error("--db cannot be combined with --dev")

    setup_logging()  # Logs go to the file: stdout carries the MCP protocol.
    service = build_service(args.db, dev=args.dev, confirmations=True)
    if service.user() is None:
        parser.error("no ProcDay user yet; run `procday` once to set one up")
    logger.info("Starting ProcDay MCP server on stdio")
    build_server(ToolCatalog(service)).run()


if __name__ == "__main__":
    main()
