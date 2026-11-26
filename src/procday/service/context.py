"""Shared service plumbing: unit-of-work access, the clock, and the app's single user."""

from datetime import date, datetime
from typing import Callable, Optional

from procday.domain.errors import NotFoundError
from procday.persistence.interface import UnitOfWork
from procday.service.clock import Clock


class ServiceContext:
    """Opens units of work through the injected factory, reads the time through the injected clock,
    and knows which user every request belongs to.

    The app has one user; storage still keeps a user id on every row so it can hold more later.
    """

    def __init__(self, uow_factory: Callable[[], UnitOfWork], clock: Clock | None = None) -> None:
        self._uow_factory = uow_factory
        self.clock = clock or Clock()
        self._user_id: Optional[int] = None

    def unit_of_work(self) -> UnitOfWork:
        return self._uow_factory()

    def now(self) -> datetime:
        return self.clock.now()

    def today(self) -> date:
        return self.clock.today()

    def user_id(self) -> int:
        """The id of the app's user; looked up once, then remembered."""
        if self._user_id is None:
            with self.unit_of_work() as uow:
                user = uow.users.first()
            if user is None:
                raise NotFoundError("no user yet; set one up first")
            self._user_id = user.id
        return self._user_id

    def remember_user(self, user_id: int) -> None:
        self._user_id = user_id
