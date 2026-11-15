"""Repository access and result filtering shared by the service modules."""

from typing import Iterable

from procday.persistence.factory import PersistenceFactory


class ServiceContext:
    """Opens repositories through the factory; the only place that wires persistence for services."""

    def __init__(self, repo_factory: PersistenceFactory, from_db: bool = True) -> None:
        self.repo_factory = repo_factory
        self.from_db = from_db

    def items(self):
        return self.repo_factory.create_item_repo(from_db=self.from_db)

    def recurrences(self):
        return self.repo_factory.create_recurrence_repo(from_db=self.from_db)

    def users(self):
        return self.repo_factory.create_user_repo(from_db=self.from_db)


def of_kind(items: Iterable, kinds) -> list:
    return [item for item in items if isinstance(item, kinds)]


def as_kind(item, kind):
    return item if isinstance(item, kind) else None
