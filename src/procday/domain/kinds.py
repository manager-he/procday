"""Typed keys: the key a caller passes decides the type it gets back."""

from dataclasses import dataclass

from procday.domain.item import Event, Recorder, Reminder, Task


@dataclass(frozen=True, eq=False)
class Topic[T]:
    """Something a request can be about; `name` identifies it, `label` is the word used in messages."""

    name: str
    label: str

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.label})"


@dataclass(frozen=True, eq=False, repr=False)
class ItemKind[T](Topic[T]):
    """One kind of stored item; `name` is also the stored item type."""

    model: type[T]


TASK: ItemKind[Task] = ItemKind("task", "task", Task)
EVENT: ItemKind[Event] = ItemKind("event", "event", Event)
REMINDER: ItemKind[Reminder] = ItemKind("reminder", "reminder", Reminder)
RECORD: ItemKind[Recorder] = ItemKind("recorder", "record", Recorder)

ALL_KINDS: tuple[ItemKind, ...] = (TASK, EVENT, REMINDER, RECORD)
_KIND_BY_MODEL = {kind.model: kind for kind in ALL_KINDS}


def kind_of[T](item: T) -> ItemKind[T]:
    """The kind of a domain item; raises TypeError for anything that is not an item."""
    try:
        return _KIND_BY_MODEL[type(item)]
    except KeyError:
        raise TypeError(f"Unsupported item type: {type(item).__name__}") from None
