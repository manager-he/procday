
from sqlalchemy import create_engine

from .unit_of_work import DBUnitOfWork, InMemoryUnitOfWork, UnitOfWork
from procday.domain.user import User
from procday.logging.logging import get_logger

logger = get_logger(__name__)


class PersistenceFactory:
    def __init__(self) -> None:
        # Owned by the factory (not a module global) so each factory starts with an empty store.
        self._memory_users: dict[int, User] = {}

    def config_db(self, url, clean_mode = False, echo=False):
        logger.info(f"Persistence Factory configuring with database {url}")
        self.engine = create_engine(url, echo=echo)
        from procday.database.dbmodel import Base
        if clean_mode:
            Base.metadata.drop_all(self.engine)
            Base.metadata.create_all(self.engine)
        if url == "sqlite://":
            Base.metadata.create_all(self.engine)

    def create_unit_of_work(self, from_db=True) -> UnitOfWork:
        if from_db:
            return DBUnitOfWork(self.engine)
        return InMemoryUnitOfWork(self._memory_users)
