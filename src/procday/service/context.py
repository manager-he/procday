"""Shared service plumbing: unit-of-work access, the clock, and item kind checks."""

from datetime import date, datetime
from typing import Iterable

from procday.domain.errors import NotFoundError
from procday.persistence.factory import PersistenceFactory
from procday.persistence.unit_of_work import UnitOfWork
from procday.service.clock import Clock


class ServiceContext:
    """Opens units of work through the factory and reads the time through the injected clock."""

    def __init__(self, repo_factory: PersistenceFactory, from_db: bool = True, clock: Clock | None = None) -> None:
        self.repo_factory = repo_factory
        self.from_db = from_db
        self.clock = clock or Clock()

    def unit_of_work(self) -> UnitOfWork:
        return self.repo_factory.create_unit_of_work(from_db=self.from_db)

    def now(self) -> datetime:
        return self.clock.now()

    def today(self) -> date:
        return self.clock.today()


def of_kind(items: Iterable, kinds) -> list:
    return [item for item in items if isinstance(item, kinds)]


def find_kind(item, kind, label: str):
    """Return the item when it is of the expected kind; otherwise raise NotFoundError naming the label."""
    if not isinstance(item, kind):
        raise NotFoundError(f"{label} not found")
    return item
