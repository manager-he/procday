"""Timing: how far an item's dates are from today, added without changing the items or the service.

Two decorators:
    Timed          wraps one item. Every item attribute reads through unchanged, and it adds
                   days_to_start, days_to_end, overdue, finished, and item_kind.
    TimedService   wraps a service. Same calls; every item in a result (also inside reports) comes back
                   as Timed, measured from the service's own today.

A front end that wants day counts uses TimedService(service); everything else keeps the plain service.
"""

from dataclasses import fields, is_dataclass, replace
from datetime import date
from typing import Any, List, Optional

from procday.domain.item import FINISHED_STATUSES, Event, Recorder, Reminder, Task
from procday.domain.kinds import ItemKind, kind_of
from procday.domain.user import User
from procday.service.interface import ServiceInterface
from procday.service.topics import ReportKind

# Each kind's start and end date fields (None: the kind has no end date).
_DATES: dict[type, tuple[str, Optional[str]]] = {
    Task: ("target_date", "ddl_date"),
    Event: ("begin_date", "end_date"),
    Reminder: ("begin_date", None),
    Recorder: ("begin_date", None),
}


class Timed[T]:
    """An item plus its distance from `today` in days (negative: in the past, 0: today)."""

    def __init__(self, item: T, today: date) -> None:
        self.item = item
        self.today = today

    def __getattr__(self, name: str) -> Any:
        # Called only for names Timed does not define: read them from the item.
        if name == "item":
            raise AttributeError(name)
        return getattr(self.item, name)

    def __repr__(self) -> str:
        return f"Timed({self.item!r}, today={self.today})"

    @property
    def item_kind(self) -> ItemKind[T]:
        return kind_of(self.item)

    @property
    def days_to_start(self) -> Optional[int]:
        """Days until the start: a task's target date, an event's or reminder's begin date, a record's date."""
        return self._days(_DATES[type(self.item)][0])

    @property
    def days_to_end(self) -> Optional[int]:
        """Days until the end: a task's deadline or an event's end date; None if there is none."""
        return self._days(_DATES[type(self.item)][1])

    @property
    def finished(self) -> bool:
        """Completed or missed. Records have no status; they log what already happened, so they count as finished."""
        return getattr(self.item, "status", FINISHED_STATUSES[0]) in FINISHED_STATUSES

    @property
    def overdue(self) -> bool:
        """Unfinished, and its due date (the end date, or else the start date) is before today."""
        due = self.days_to_end if self.days_to_end is not None else self.days_to_start
        return not self.finished and due is not None and due < 0

    def _days(self, name: Optional[str]) -> Optional[int]:
        day = getattr(self.item, name) if name else None
        return None if day is None else (day - self.today).days


def timed(result: Any, today: date) -> Any:
    """`result` with every item in it wrapped as Timed: an item, a list, or a report dataclass holding items."""
    if type(result) in _DATES:
        return Timed(result, today)
    if isinstance(result, list):
        return [timed(entry, today) for entry in result]
    if is_dataclass(result) and not isinstance(result, type):
        return replace(result, **{f.name: timed(getattr(result, f.name), today) for f in fields(result) if f.init})
    return result


class TimedService(ServiceInterface):
    """Service decorator: every call goes to the wrapped service; items in the results come back Timed.
    A Timed item reads like the item, so callers written for the plain service keep working."""

    def __init__(self, inner: ServiceInterface) -> None:
        self._inner = inner

    def user(self) -> Optional[User]:
        return self._inner.user()

    def today(self) -> date:
        return self._inner.today()

    def set_up_user(self, name: str, email: Optional[str] = None, address: Optional[str] = None) -> User:
        return self._inner.set_up_user(name, email, address)

    def get[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        return self._timed(self._inner.get(kind, item_id))

    def list[T](self, kind: ItemKind[T], /, **filters: Any) -> List[T]:
        return self._timed(self._inner.list(kind, **filters))

    def create[T](self, kind: ItemKind[T], /, **fields: Any) -> T:
        return self._timed(self._inner.create(kind, **fields))

    def update[T](self, kind: ItemKind[T], item_id: int, /, **changes: Any) -> T:
        return self._timed(self._inner.update(kind, item_id, **changes))

    def delete[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        return self._timed(self._inner.delete(kind, item_id))

    def report[T](self, topic: ReportKind[T], /, **params: Any) -> T:
        return self._timed(self._inner.report(topic, **params))

    def rename_tag(self, old_name: str, new_name: str) -> int:
        return self._inner.rename_tag(old_name, new_name)

    def confirm(self, token: str) -> Any:
        return self._timed(self._inner.confirm(token))

    def _timed(self, result: Any) -> Any:
        return timed(result, self._inner.today())
