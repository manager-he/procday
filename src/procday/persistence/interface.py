"""Persistence contracts the service layer depends on: repositories, the query object, and the unit of work.

Write methods return the stored object or raise a ProcdayError; they never return None.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from types import TracebackType
from typing import List, Literal, Optional, Protocol, Self

from procday.domain.errors import InvalidInputError
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.kinds import EVENT, TASK, ItemKind
from procday.domain.recurrence import Recurrence
from procday.domain.user import User

AnyItem = Task | Event | Reminder | Recorder


@dataclass(frozen=True)
class ItemQuery[T]:
    """Conditions on one kind of item for one user; every condition given must hold (AND).

    - start/end: inclusive date window, tested against the `on` date (begin, or end = a task's deadline).
    - match: "within" keeps items whose `on` date is in the window; "overlaps" keeps items whose
      begin-to-end span (end defaults to begin) overlaps the window.
    - dated: True for items that have the `on` date, False for items that do not.
    - recurrence_id / recurring: series lookups (tasks and events only).
    - statuses: keep items whose status is one of these.
    - tag: keep items carrying this tag.
    - completed_between: tasks completed within the inclusive date range.
    - include_cancelled: also keep cancelled series occurrences (hidden by default).
    """

    kind: ItemKind[T]
    user_id: int
    start: Optional[date] = None
    end: Optional[date] = None
    on: Literal["begin", "end"] = "begin"
    match: Literal["within", "overlaps"] = "within"
    dated: Optional[bool] = None
    recurrence_id: Optional[int] = None
    recurring: Optional[bool] = None
    statuses: Optional[tuple[str, ...]] = None
    tag: Optional[str] = None
    completed_between: Optional[tuple[date, date]] = None
    include_cancelled: bool = False

    def __post_init__(self) -> None:
        if (self.start is None) != (self.end is None):
            raise InvalidInputError("start and end must be given together")
        if self.start is not None and self.end < self.start:
            raise InvalidInputError("end_date must not be before start_date")
        if self.on not in ("begin", "end"):
            raise InvalidInputError("on must be 'begin' or 'end'")
        if self.match not in ("within", "overlaps"):
            raise InvalidInputError("match must be 'within' or 'overlaps'")
        if self.match == "overlaps" and (self.start is None or self.on != "begin"):
            raise InvalidInputError("overlaps needs a date window on the begin date")
        if (self.recurrence_id is not None or self.recurring is not None) and self.kind not in (TASK, EVENT):
            raise InvalidInputError(f"{self.kind.label}s do not recur")
        if self.completed_between is not None:
            if self.kind is not TASK:
                raise InvalidInputError("only tasks have a completion time")
            first, last = self.completed_between
            if last < first:
                raise InvalidInputError("end_date must not be before start_date")


class UserRepository(ABC):
    @abstractmethod
    def create(self, user: User) -> User:
        """Store a user; a user without an id is given one."""
        raise NotImplementedError

    @abstractmethod
    def get(self, user_id: int) -> Optional[User]:
        raise NotImplementedError

    @abstractmethod
    def first(self) -> Optional[User]:
        """The earliest stored user: the profile of a single-user install."""
        raise NotImplementedError


class ItemRepository(ABC):
    @abstractmethod
    def get[T](self, item_id: int, kind: ItemKind[T]) -> Optional[T]:
        """The item with this id when it is of this kind; otherwise None."""
        raise NotImplementedError

    @abstractmethod
    def find[T](self, query: ItemQuery[T]) -> List[T]:
        """Items matching every condition of the query, ordered by id."""
        raise NotImplementedError

    @abstractmethod
    def create[T: AnyItem](self, item: T) -> T:
        raise NotImplementedError

    @abstractmethod
    def update[T: AnyItem](self, item: T) -> T:
        raise NotImplementedError

    @abstractmethod
    def delete[T](self, item_id: int, kind: ItemKind[T]) -> T:
        raise NotImplementedError


class TagRepository(ABC):
    @abstractmethod
    def counts(self, user_id: int, kind: Optional[ItemKind] = None) -> List[tuple[str, int]]:
        """Tags in use with how many items carry them (optionally of one kind), most used first."""
        raise NotImplementedError

    @abstractmethod
    def rename(self, user_id: int, old: str, new: str) -> int:
        """Rename the user's tag on every item of every kind; merges into `new` when it exists.

        Returns the number of items that carried the old tag.
        """
        raise NotImplementedError


class RecurrenceRepository(ABC):
    @abstractmethod
    def create(self, recurrence: Recurrence) -> Recurrence:
        raise NotImplementedError

    @abstractmethod
    def get(self, recurrence_id: int) -> Optional[Recurrence]:
        raise NotImplementedError


class UnitOfWork(Protocol):
    """One transaction: every repository it hands out commits or rolls back together."""

    @property
    def users(self) -> UserRepository: ...

    @property
    def items(self) -> ItemRepository: ...

    @property
    def tags(self) -> TagRepository: ...

    @property
    def recurrences(self) -> RecurrenceRepository: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: Optional[type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None: ...


class UnitOfWorkFactory(Protocol):
    def create_unit_of_work(self, from_db: bool = True) -> UnitOfWork: ...
