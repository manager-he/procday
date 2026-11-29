"""Units of work: one transaction per service call, shared by the repositories it hands out.

Both classes satisfy the UnitOfWork protocol in persistence.interface.
"""

from typing import Dict

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from procday.domain.user import User
from procday.persistence.db import (
    DBItemRepository,
    DBRecurrenceRepository,
    DBTagRepository,
    DBUserRepository,
)
from procday.persistence.memory import InMemoryUserRepository


class DBUnitOfWork:
    """Commits every write together on success and rolls them all back on error."""

    def __init__(self, engine: Engine) -> None:
        self.session = Session(engine)
        self.users = DBUserRepository(self.session)
        self.items = DBItemRepository(self.session)
        self.tags = DBTagRepository(self.session)
        self.recurrences = DBRecurrenceRepository(self.session)

    def __enter__(self) -> "DBUnitOfWork":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if exc_type is None:
                self.session.commit()
            else:
                self.session.rollback()
        finally:
            self.session.close()


class InMemoryUnitOfWork:
    """Users only; items, tags, and recurrences exist only in the database."""

    def __init__(self, users: Dict[int, User]) -> None:
        self.users = InMemoryUserRepository(users)

    @property
    def items(self):
        raise NotImplementedError("items are only stored in the database")

    @property
    def tags(self):
        raise NotImplementedError("tags are only stored in the database")

    @property
    def recurrences(self):
        raise NotImplementedError("recurrences are only stored in the database")

    def __enter__(self) -> "InMemoryUnitOfWork":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None
