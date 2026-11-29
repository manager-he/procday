import threading
from datetime import date
from typing import Any, Dict, List, Mapping, Optional, cast

from procday.domain.errors import ConflictError
from procday.domain.kinds import EVENT, RECORD, TASK, ItemKind, Topic
from procday.domain.user import User
from procday.logging.logging import get_logger
from procday.persistence.interface import UnitOfWorkFactory
from procday.service.clock import Clock
from procday.service.confirmation import Confirmations
from procday.service.context import ServiceContext
from procday.service.handlers import (
    AgendaHandler,
    DailyAgendaHandler,
    EventHandler,
    Handler,
    MonthlyOverviewHandler,
    RecordHandler,
    ReminderHandler,
    Series,
    TagHandler,
    TaskHandler,
    UnitsHandler,
    WeeklySummaryHandler,
)
from procday.service.interface import ServiceInterface
from procday.service.requests import Action, RequestDirector
from procday.service.topics import TAGS, ReportKind
from procday.service.users import UserService

logger = get_logger(__name__)


class Service(ServiceInterface):
    """Public entry point: every call becomes a request the director builds and the topic's handler runs,
    inside one unit of work per call. Calls run one at a time, so concurrent callers (the web app's thread
    pool) cannot interleave, for example both storing the same recurring occurrence."""

    def __init__(self, repo_factory: UnitOfWorkFactory, from_db: bool = True, clock: Clock | None = None,
                 confirmations: bool = False) -> None:
        """With `confirmations`, sensitive requests raise ConfirmationRequired and wait for `confirm`."""
        self._ctx = ServiceContext(lambda: repo_factory.create_unit_of_work(from_db=from_db), clock)
        self._director = RequestDirector()
        self._users = UserService(self._ctx)
        self._handlers = _wire_handlers(self._ctx.clock)
        self._confirmations = Confirmations(self._ctx.clock, enabled=confirmations)
        self._lock = threading.Lock()
        logger.info(f"Initializing Service, from db: {from_db}, confirmations: {confirmations}")

    def user(self) -> Optional[User]:
        return self._users.current()

    def today(self) -> date:
        return self._ctx.today()

    def set_up_user(self, name: str, email: Optional[str] = None, address: Optional[str] = None) -> User:
        return self._users.set_up(name, email, address)

    def get[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        return cast(T, self._run(kind, Action.GET, item_id=item_id))

    def list[T](self, kind: ItemKind[T], /, **filters: Any) -> List[T]:
        return cast(List[T], self._run(kind, Action.LIST, values=filters))

    def create[T](self, kind: ItemKind[T], /, **fields: Any) -> T:
        return cast(T, self._run(kind, Action.CREATE, values=fields))

    def update[T](self, kind: ItemKind[T], item_id: int, /, **changes: Any) -> T:
        return cast(T, self._run(kind, Action.UPDATE, item_id=item_id, values=changes))

    def delete[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        return cast(T, self._run(kind, Action.DELETE, item_id=item_id))

    def report[T](self, topic: ReportKind[T], /, **params: Any) -> T:
        return cast(T, self._run(topic, Action.REPORT, values=params))

    def rename_tag(self, old_name: str, new_name: str) -> int:
        return cast(int, self._run(TAGS, Action.UPDATE, values={"old": old_name, "new": new_name}))

    def confirm(self, token: str) -> Any:
        """Runs the held request only if it would still ask the same question: if the item or series changed
        since (renamed, deleted, its id reused), the user never approved what would run now."""
        with self._lock:
            held = self._confirmations.take(token)
            with self._ctx.unit_of_work() as uow:
                handler = self._handlers[held.request.topic.name]
                if handler.confirmation(held.request, uow) != held.question:
                    logger.warning(f"Service.confirm: {held.request.topic.label} {held.request.item_id} changed "
                                   "since the question; not run")
                    raise ConflictError("this changed since you were asked; nothing was done")
                return handler.handle(held.request, uow)

    def _run(self, topic: Topic, action: Action, *, item_id: Optional[int] = None,
             values: Optional[Mapping[str, Any]] = None) -> Any:
        request = self._director.build(topic, action, user_id=self._ctx.user_id(), item_id=item_id, values=values)
        with self._lock, self._ctx.unit_of_work() as uow:
            handler = self._handlers[topic.name]
            self._confirmations.check(handler, request, uow)
            return handler.handle(request, uow)


def _wire_handlers(clock: Clock) -> Dict[str, Handler]:
    """One handler per topic. Composite reports get the item handlers they are built from."""
    series = Series()
    items: List[Handler] = [
        TaskHandler(clock, series),
        EventHandler(clock, series),
        ReminderHandler(),
        RecordHandler(clock),
    ]
    by_topic = {handler.topic.name: handler for handler in items}
    reports: List[Handler] = [
        AgendaHandler(children={TASK.name: by_topic[TASK.name], EVENT.name: by_topic[EVENT.name]}),
        DailyAgendaHandler(children={TASK.name: by_topic[TASK.name], EVENT.name: by_topic[EVENT.name]}),
        MonthlyOverviewHandler(children={RECORD.name: by_topic[RECORD.name]}),
        WeeklySummaryHandler(clock),
        TagHandler(),
        UnitsHandler(),
    ]
    return {**by_topic, **{handler.topic.name: handler for handler in reports}}
