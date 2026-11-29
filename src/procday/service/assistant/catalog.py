"""The tool catalog (Assistant 01, MCP 01): every service operation as a model tool, for the assistant and
the MCP server. Tools are derived from the operation declarations (procday.service.operations): a new
operation becomes a tool with no change here."""

import json
from dataclasses import fields, is_dataclass
from datetime import date, time
from decimal import Decimal
from typing import Any, Mapping, Optional, Sequence

from pydantic import ValidationError

from procday.domain.assistant import PendingConfirmation, ToolResult, ToolSpec
from procday.domain.errors import ConfirmationRequired, InvalidInputError, ProcdayError
from procday.domain.kinds import Topic
from procday.logging.logging import get_logger
from procday.service.assistant.interface import ToolCatalogInterface
from procday.service.interface import ServiceInterface
from procday.service.operations import OPERATIONS, Operation
from procday.service.timing import Timed, TimedService
from procday.service.topics import TAGS
from procday.service.vocabulary import Action

logger = get_logger(__name__)

TODAY = ToolSpec("today", "Today's date and weekday in the planner. Use it to resolve words like tomorrow or "
                          "next Friday.", {"type": "object", "properties": {}, "additionalProperties": False},
                 read_only=True)
_ID = {"type": "integer", "minimum": 1, "description": "The item's id."}


def tool_spec(op: Operation) -> ToolSpec:
    """An operation as a tool: its fields' JSON Schema, plus the item id when it targets one item."""
    schema = _inline(op.fields.model_json_schema())
    schema.pop("description", None)  # The tool's own description says it.
    schema.setdefault("properties", {})
    schema.setdefault("required", [])
    if op.needs_item:
        schema["properties"] = {"id": _ID, **schema["properties"]}
        schema["required"] = ["id", *schema["required"]]
    return ToolSpec(op.name, op.description, schema, op.read_only)


def _inline(schema: dict[str, Any]) -> dict[str, Any]:
    """The schema with `$defs` references replaced by their definitions and titles dropped: some model
    providers do not follow references, and titles only cost tokens."""
    definitions = schema.pop("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, list):
            return [resolve(entry) for entry in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return resolve(definitions[node["$ref"].rsplit("/", 1)[-1]])
        # Under "properties" the keys are field names (a field may be called "title"), not schema keywords.
        return {key: ({name: resolve(field) for name, field in value.items()} if key == "properties"
                      else resolve(value))
                for key, value in node.items() if key != "title"}

    return resolve(schema)


def read_arguments(op: Operation, arguments: Any) -> tuple[Optional[Any], dict[str, Any]]:
    """JSON arguments as the item id and the service values the caller set."""
    if not isinstance(arguments, Mapping):
        raise InvalidInputError("arguments must be a JSON object")
    given = dict(arguments)
    item_id = given.pop("id", None) if op.needs_item else None
    try:
        return item_id, op.fields.model_validate(given).values()
    except ValidationError as error:
        raise InvalidInputError(_problems(op, error)) from None


def _problems(op: Operation, error: ValidationError) -> str:
    """A validation error in the words the service uses for its own errors."""
    problems = []
    for problem in error.errors():
        where = ".".join(str(part) for part in problem["loc"])
        if problem["type"] == "extra_forbidden":
            problems.append(f"{op.name} does not accept: {where}")
        elif problem["type"] == "missing":
            problems.append(f"{op.name} needs: {where}")
        else:
            problems.append(f"{where}: {problem['msg']}")
    return "; ".join(problems)


def invoke(service: ServiceInterface, op: Operation, item_id: Optional[Any], values: dict[str, Any]) -> Any:
    """Run an operation through the service API."""
    match op.action:
        case Action.GET:
            return service.get(op.topic, item_id)
        case Action.LIST:
            return service.list(op.topic, **values)
        case Action.CREATE:
            return service.create(op.topic, **values)
        case Action.UPDATE if op.topic is TAGS:
            return service.rename_tag(values["old"], values["new"])
        case Action.UPDATE:
            return service.update(op.topic, item_id, **values)
        case Action.DELETE:
            return service.delete(op.topic, item_id)
        case Action.REPORT:
            return service.report(op.topic, **values)
    raise InvalidInputError(f"cannot run {op.name}")


_HIDDEN_FIELDS = frozenset({"user_id"})


def to_json(value: Any) -> Any:
    """A service result as JSON-ready data: items with their timing fields, dates and times as ISO text,
    and decimals as strings so no precision is lost."""
    if isinstance(value, Timed):
        return {"kind": value.item_kind.label, **to_json(value.item), "days_to_start": value.days_to_start,
                "days_to_end": value.days_to_end, "finished": value.finished, "overdue": value.overdue}
    if isinstance(value, Topic):
        return value.label
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_json(getattr(value, f.name)) for f in fields(value) if f.name not in _HIDDEN_FIELDS}
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, Mapping):
        return {str(key): to_json(entry) for key, entry in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(entry) for entry in value]
    return value


def to_json_text(result: ToolResult) -> str:
    """A tool result as the JSON text a model reads. A pending confirmation is never shown: its token
    belongs to the human's answer, not to the model."""
    body = {"ok": True, "data": result.data} if result.ok else {"ok": False, "error": result.error}
    return json.dumps(body, ensure_ascii=False)


class ToolCatalog(ToolCatalogInterface):
    """Wraps a service built with confirmations on; results carry day counts through TimedService."""

    def __init__(self, service: ServiceInterface, operations: Sequence[Operation] = OPERATIONS) -> None:
        self._service = TimedService(service)
        self._operations = {op.name: op for op in operations}
        self._specs = [TODAY, *(tool_spec(op) for op in operations)]

    def today(self) -> date:
        return self._service.today()

    def specs(self) -> Sequence[ToolSpec]:
        return self._specs

    def call(self, name: str, arguments: Mapping[str, Any]) -> ToolResult:
        item = arguments.get("id") if isinstance(arguments, Mapping) else None
        try:
            data = to_json(self._run(name, arguments))
        except ConfirmationRequired as pending:
            logger.info(f"ToolCatalog.call: {name} id={item!r} waits for confirmation")
            return ToolResult(ok=False, confirmation=PendingConfirmation(pending.token, pending.message))
        except ProcdayError as error:
            logger.warning(f"ToolCatalog.call: {name} id={item!r} rejected: {error}")
            return ToolResult(ok=False, error=str(error))
        logger.info(f"ToolCatalog.call: {name} id={item!r} ok")
        return ToolResult(ok=True, data=data)

    def confirm(self, token: str) -> ToolResult:
        try:
            data = to_json(self._service.confirm(token))
        except ProcdayError as error:
            logger.warning(f"ToolCatalog.confirm: rejected: {error}")
            return ToolResult(ok=False, error=str(error))
        logger.info("ToolCatalog.confirm: confirmed request ran")
        return ToolResult(ok=True, data=data)

    def _run(self, name: str, arguments: Any) -> Any:
        if name == TODAY.name:
            if arguments:
                raise InvalidInputError(f"{name} takes no arguments")
            today = self._service.today()
            return {"today": today.isoformat(), "weekday": today.strftime("%A")}
        op = self._operations.get(name)
        if op is None:
            raise InvalidInputError(f"unknown tool: {name}")
        item_id, values = read_arguments(op, arguments)
        return invoke(self._service, op, item_id, values)

