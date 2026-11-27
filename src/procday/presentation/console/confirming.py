"""Console side of confirmation: the service decides what needs a yes, the console only asks."""

from datetime import date
from typing import Any, Callable, List, Optional

from procday.domain.errors import ConfirmationRequired
from procday.domain.kinds import ItemKind
from procday.domain.user import User
from procday.presentation.console.prompts import CancelFlow, Prompter
from procday.service.interface import ServiceInterface
from procday.service.topics import ReportKind


class ConfirmingService(ServiceInterface):
    """Decorates a service: when a call needs confirmation, put the service's question to the user,
    run the call on yes, and cancel the flow on no (nothing has changed then)."""

    def __init__(self, inner: ServiceInterface, prompter: Prompter) -> None:
        self._inner = inner
        self._prompter = prompter

    def user(self) -> Optional[User]:
        return self._inner.user()

    def today(self) -> date:
        return self._inner.today()

    def set_up_user(self, name: str, email: Optional[str] = None, address: Optional[str] = None) -> User:
        return self._inner.set_up_user(name, email, address)

    def get[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        return self._ask(lambda: self._inner.get(kind, item_id))

    def list[T](self, kind: ItemKind[T], /, **filters: Any) -> List[T]:
        return self._ask(lambda: self._inner.list(kind, **filters))

    def create[T](self, kind: ItemKind[T], /, **fields: Any) -> T:
        return self._ask(lambda: self._inner.create(kind, **fields))

    def update[T](self, kind: ItemKind[T], item_id: int, /, **changes: Any) -> T:
        return self._ask(lambda: self._inner.update(kind, item_id, **changes))

    def delete[T](self, kind: ItemKind[T], item_id: int, /) -> T:
        return self._ask(lambda: self._inner.delete(kind, item_id))

    def report[T](self, topic: ReportKind[T], /, **params: Any) -> T:
        return self._ask(lambda: self._inner.report(topic, **params))

    def rename_tag(self, old_name: str, new_name: str) -> int:
        return self._ask(lambda: self._inner.rename_tag(old_name, new_name))

    def confirm(self, token: str) -> Any:
        return self._inner.confirm(token)

    def _ask(self, call: Callable[[], Any]) -> Any:
        try:
            return call()
        except ConfirmationRequired as pending:
            if not self._prompter.yes_no(pending.message, False):
                raise CancelFlow from None
            return self._inner.confirm(pending.token)
