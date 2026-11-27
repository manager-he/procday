"""Every operation the service accepts. A new kind of service adds its module here; the request director,
the tool catalog, and the MCP server pick its operations up from this list."""

from procday.domain.errors import InvalidInputError
from procday.domain.kinds import Topic
from procday.service.operations import events, records, reminders, reports, tasks
from procday.service.operations.base import Fields, Operation
from procday.service.vocabulary import Action

OPERATIONS: tuple[Operation, ...] = (
    *tasks.OPERATIONS, *events.OPERATIONS, *reminders.OPERATIONS, *records.OPERATIONS, *reports.OPERATIONS,
)

_BY_REQUEST = {(op.topic.name, op.action): op for op in OPERATIONS}
_BY_NAME = {op.name: op for op in OPERATIONS}
if len(_BY_REQUEST) != len(OPERATIONS) or len(_BY_NAME) != len(OPERATIONS):
    raise RuntimeError("two operations share a name or a (topic, action) pair")


def operation_for(topic: Topic, action: Action) -> Operation:
    """The operation for a request; InvalidInputError when the topic does not support the action."""
    try:
        return _BY_REQUEST[(topic.name, action)]
    except KeyError:
        raise InvalidInputError(f"cannot {action.value} {topic.label}") from None


__all__ = ["OPERATIONS", "Fields", "Operation", "operation_for"]
