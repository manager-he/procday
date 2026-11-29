
from sqlalchemy import create_engine, event, make_url
from sqlalchemy.pool import StaticPool

from procday.domain.user import User
from procday.logging.logging import get_logger

from .interface import UnitOfWork
from .unit_of_work import DBUnitOfWork, InMemoryUnitOfWork

logger = get_logger(__name__)


def _enforce_foreign_keys(connection, _record) -> None:
    """SQLite checks foreign keys only when each connection asks for it."""
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class PersistenceFactory:
    def __init__(self) -> None:
        # Owned by the factory (not a module global) so each factory starts with an empty store.
        self._memory_users: dict[int, User] = {}

    def config_db(self, url, clean_mode = False, echo=False):
        logger.info(f"Persistence Factory configuring with database {make_url(url).render_as_string(hide_password=True)}")
        options = {}
        if str(url) in ("sqlite://", "sqlite:///:memory:"):
            # One shared connection, so every thread (e.g. a web server's workers) sees the same
            # in-memory database instead of each getting its own empty one.
            options = {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
        self.engine = create_engine(url, echo=echo, **options)
        if self.engine.dialect.name == "sqlite":
            event.listen(self.engine, "connect", _enforce_foreign_keys)
        from procday.database.dbmodel import Base
        if clean_mode:
            Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)

    def create_unit_of_work(self, from_db=True) -> UnitOfWork:
        if from_db:
            return DBUnitOfWork(self.engine)
        return InMemoryUnitOfWork(self._memory_users)
