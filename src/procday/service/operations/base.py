"""Operation declarations: each (topic, action) the service accepts, with its input fields as a Pydantic model.

The model is the one definition of an operation's input. The request director reads which names it accepts
and requires; adapters such as the tool catalog read its JSON Schema and parse JSON with it. The fields
declare types and descriptions only; the request builder still checks every value and applies defaults.
"""

import inspect
from dataclasses import dataclass, field
from datetime import date, time
from typing import Annotated, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, PlainValidator, WithJsonSchema

from procday.domain.kinds import ALL_KINDS, ItemKind, Topic
from procday.domain.recurrence import RECURRENCE_FREQUENCIES, RecurrenceRule
from procday.service.vocabulary import Action


class Value(BaseModel):
    """A structured field value that becomes a domain object, such as a repeat rule."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    def to_domain(self) -> Any:
        raise NotImplementedError


class Fields(BaseModel):
    """The input of one operation. Unknown names are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    def values(self) -> dict[str, Any]:
        """Only the fields the caller set, as service values: on update a missing field is left unchanged
        and a null field is cleared."""
        return {name: _domain(getattr(self, name)) for name in self.model_fields_set}


class NoFields(Fields):
    """No input besides the item id."""


def _domain(value: Any) -> Any:
    return value.to_domain() if isinstance(value, Value) else value


_ITEM_ACTIONS = (Action.GET, Action.UPDATE, Action.DELETE)
_READ_ACTIONS = (Action.GET, Action.LIST, Action.REPORT)


@dataclass(frozen=True)
class Operation:
    """One operation: its public `name`, its (topic, action), its input, and a description for people and
    models. The description defaults to the docstring of `fields`."""

    name: str
    topic: Topic
    action: Action
    fields: type[Fields] = NoFields
    description: str = field(default="")

    def __post_init__(self) -> None:
        if not self.description:
            if self.fields.__doc__ is None:
                raise TypeError(f"operation {self.name} needs a description or a documented fields model")
            object.__setattr__(self, "description", inspect.cleandoc(self.fields.__doc__))

    @property
    def allowed(self) -> frozenset[str]:
        return frozenset(self.fields.model_fields)

    @property
    def required(self) -> frozenset[str]:
        return frozenset(name for name, info in self.fields.model_fields.items() if info.is_required())

    @property
    def needs_item(self) -> bool:
        """Whether the operation targets one stored item by id."""
        return isinstance(self.topic, ItemKind) and self.action in _ITEM_ACTIONS

    @property
    def read_only(self) -> bool:
        return self.action in _READ_ACTIONS


def item_operations(kind: ItemKind, *, find: type[Fields], create: type[Fields],
                    update: type[Fields]) -> tuple[Operation, ...]:
    """The five operations every item kind has; get and delete take only the id."""
    label = kind.label
    return (
        Operation(f"find_{label}s", kind, Action.LIST, find),
        Operation(f"get_{label}", kind, Action.GET, description=f"Get one {label} by id."),
        Operation(f"create_{label}", kind, Action.CREATE, create),
        Operation(f"update_{label}", kind, Action.UPDATE, update),
        Operation(f"delete_{label}", kind, Action.DELETE,
                  description=f"Delete a {label}; the user is asked to confirm."),
    )


# Field types shared by several operations.
Title = Annotated[str, Field(description="Short title.")]
Notes = Annotated[Optional[str], Field(description="Longer notes.")]
Tags = Annotated[Optional[list[str]], Field(description="Tags; on update the list replaces all current tags.")]
WindowStart = Annotated[date, Field(description="First day of the window.")]
WindowEnd = Annotated[date, Field(description="Last day of the window, inclusive.")]


def day(description: str) -> Any:
    return Annotated[Optional[date], Field(description=description)]


def clock(description: str) -> Any:
    return Annotated[Optional[time], Field(description=f"{description} (HH:MM, 24-hour).")]


def choice(choices: tuple[str, ...], description: str) -> Any:
    """One of a vocabulary tuple, such as TASK_STATUSES."""
    return Annotated[Optional[Literal[choices]], Field(description=description)]


def flag(description: str) -> Any:
    return Annotated[Optional[bool], Field(description=description)]


class Recurrence(Value):
    """Repeat rule. Needs the item's date, which becomes the first occurrence."""

    frequency: Literal[RECURRENCE_FREQUENCIES]
    interval: Optional[int] = Field(None, description="Every n periods; default 1.")
    end_date: Optional[date] = Field(None, description="Last possible day.")
    max_occurrences: Optional[int] = None

    def to_domain(self) -> RecurrenceRule:
        """The rule with only the parts given; RecurrenceRule supplies its own defaults."""
        return RecurrenceRule(**{name: getattr(self, name) for name in self.model_fields_set})


_KINDS_BY_LABEL = {kind.label: kind for kind in ALL_KINDS}


def _to_kind(value: Any) -> ItemKind:
    if isinstance(value, ItemKind):
        return value
    if value in _KINDS_BY_LABEL:
        return _KINDS_BY_LABEL[value]
    raise ValueError(f"must be one of: {', '.join(_KINDS_BY_LABEL)}")


# An item kind, written as its label in JSON.
KindName = Annotated[ItemKind, PlainValidator(_to_kind),
                     WithJsonSchema({"type": "string", "enum": list(_KINDS_BY_LABEL)})]
