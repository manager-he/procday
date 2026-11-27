"""Handler base classes. Each concrete handler carries out the requests for one topic.

Every handler works inside the unit of work it is given: `Service` opens one per call, so a call and
everything it triggers (series updates, child requests of a composite) commit or roll back together.
"""

from abc import ABC, abstractmethod
from dataclasses import replace
from datetime import date, time
from typing import Any, Callable, List, Mapping, Optional, Sequence

from procday.domain.errors import InvalidInputError, NotFoundError
from procday.domain.item import CANCELLED
from procday.domain.kinds import ItemKind, Topic
from procday.logging.logging import get_logger
from procday.persistence.interface import UnitOfWork
from procday.service.requests import Action, Request

logger = get_logger(__name__)


def check_time_has_date(name: str, day: Optional[date], at: Optional[time]) -> None:
    """A time of day means nothing without its date."""
    if at is not None and day is None:
        raise InvalidInputError(f"{name}_time requires {name}_date")


def check_not_before(later: str, earlier: str, first: tuple[Optional[date], Optional[time]],
                     second: tuple[Optional[date], Optional[time]]) -> None:
    """`second` must not come before `first`; times are compared only when both are given on the same day."""
    (first_date, first_time), (second_date, second_time) = first, second
    if first_date is None or second_date is None:
        return
    if second_date < first_date or (
        second_date == first_date and first_time is not None and second_time is not None and second_time < first_time
    ):
        raise InvalidInputError(f"{later} must not be before {earlier}")


class Handler[T](ABC):
    """Carries out requests about one topic."""

    topic: Topic[T]

    @abstractmethod
    def handle(self, request: Request[T], uow: UnitOfWork) -> Any:
        raise NotImplementedError

    def confirmation(self, request: Request[T], uow: UnitOfWork) -> Optional[str]:
        """The question to ask the user before running a sensitive request, or None to run it directly.
        Only reads: it runs before `handle`, in the same unit of work."""
        return None


class ItemHandler[T](Handler[T]):
    """Template for one item kind: `handle` runs the action's fixed steps and calls the hooks a kind overrides.

    Create:  build the item -> check item -> store it
    Update:  load -> apply changes -> check item -> store hook -> after-update hook
    Get / delete: load the user's item of this kind or raise NotFoundError (cancelled items count as gone).
    Delete:  load -> remove hook (tasks and events cancel a series occurrence instead of deleting it)
    List:    left to each kind, since every kind filters differently.

    Single values arrive already checked by the request builder; handlers enforce the rules that span
    several fields or need stored data.
    """

    topic: ItemKind[T]

    def handle(self, request: Request[T], uow: UnitOfWork) -> T | List[T]:
        steps: dict[Action, Callable[[Request[T], UnitOfWork], Any]] = {
            Action.GET: self._load,
            Action.LIST: self._list,
            Action.CREATE: self._create,
            Action.UPDATE: self._update,
            Action.DELETE: self._delete,
        }
        return steps[request.action](request, uow)

    def confirmation(self, request: Request[T], uow: UnitOfWork) -> Optional[str]:
        """Deleting cannot be undone, so it always asks; an update asks when its kind says so."""
        if request.action is Action.DELETE:
            item = self._load(request, uow)
            return f"Delete {self.topic.label} {request.target} '{item.title}'?"
        if request.action is Action.UPDATE:
            return self._update_question(uow, self._load(request, uow), request.values)
        return None

    def _update_question(self, uow: UnitOfWork, item: T, changes: Mapping[str, Any]) -> Optional[str]:
        """The question an update of `item` needs; tasks and events ask before a series-wide edit."""
        return None

    def _create(self, request: Request[T], uow: UnitOfWork) -> T:
        logger.info(f"Service: creating {self.topic.label} for user {request.user_id}")
        item = self._build(uow, request.user_id, request.values)
        self._check_item(item)
        return uow.items.create(item)

    def _update(self, request: Request[T], uow: UnitOfWork) -> T:
        before = self._load(request, uow)
        after = self._apply(before, request.values)
        self._check_item(after)
        saved = self._store_update(uow, before, after)
        self._after_update(uow, before, saved, request.values)
        return saved

    def _delete(self, request: Request[T], uow: UnitOfWork) -> T:
        return self._remove(request, uow, self._load(request, uow))

    def _remove(self, request: Request[T], uow: UnitOfWork, item: T) -> T:
        return uow.items.delete(request.target, self.topic)

    def _load(self, request: Request[T], uow: UnitOfWork) -> T:
        """The request's item when it is of this kind and belongs to the request's user."""
        item = uow.items.get(request.target, self.topic)
        if item is None or item.user_id != request.user_id or getattr(item, "status", None) == CANCELLED:
            raise NotFoundError(f"{self.topic.label} {request.target} not found")
        return item

    @abstractmethod
    def _list(self, request: Request[T], uow: UnitOfWork) -> List[T]:
        raise NotImplementedError

    @abstractmethod
    def _build(self, uow: UnitOfWork, user_id: int, fields: Mapping[str, Any]) -> T:
        """A new, unsaved item from the create fields."""
        raise NotImplementedError

    def _check_item(self, item: T) -> None:
        """Rules that need the whole item, such as a time that requires a date."""

    def _apply(self, item: T, fields: Mapping[str, Any]) -> T:
        return replace(item, **fields)

    def _store_update(self, uow: UnitOfWork, before: T, after: T) -> T:
        """Save the edited item; tasks and events move a series occurrence to a new item instead."""
        return uow.items.update(after)

    def _after_update(self, uow: UnitOfWork, before: T, after: T, changes: Mapping[str, Any]) -> None:
        pass


class ReportHandler[T](Handler[T]):
    """Template for a read-only report: one REPORT action computed from the request's parameters."""

    def handle(self, request: Request[T], uow: UnitOfWork) -> T:
        if request.action is not Action.REPORT:
            raise InvalidInputError(f"cannot {request.action.value} {self.topic.label}")
        return self._report(request, uow)

    @abstractmethod
    def _report(self, request: Request[T], uow: UnitOfWork) -> T:
        raise NotImplementedError


class CompositeHandler[T](ReportHandler[T]):
    """A report made of other requests: split the request into child requests, run each with its
    child handler in the same unit of work, then combine the child results.

    Children are handlers, not the Service, so nothing re-enters the facade, re-checks the user,
    or opens a second transaction.
    """

    def __init__(self, children: Mapping[str, Handler]) -> None:
        self._children = children

    def _report(self, request: Request[T], uow: UnitOfWork) -> T:
        results = [self._children[child.topic.name].handle(child, uow) for child in self._split(request)]
        return self._combine(request, results)

    @abstractmethod
    def _split(self, request: Request[T]) -> Sequence[Request]:
        """The child requests; each is run by the child handler for its topic."""
        raise NotImplementedError

    @abstractmethod
    def _combine(self, request: Request[T], results: List[Any]) -> T:
        raise NotImplementedError
