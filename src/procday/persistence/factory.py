
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import StaticPool

from .interface import UnitOfWork
from .unit_of_work import DBUnitOfWork, InMemoryUnitOfWork
from procday.domain.user import User
from procday.logging.logging import get_logger

logger = get_logger(__name__)


class PersistenceFactory:
    def __init__(self) -> None:
        # Owned by the factory (not a module global) so each factory starts with an empty store.
        self._memory_users: dict[int, User] = {}

    def config_db(self, url, clean_mode = False, echo=False):
        logger.info(f"Persistence Factory configuring with database {url}")
        options = {}
        if str(url) in ("sqlite://", "sqlite:///:memory:"):
            # One shared connection, so every thread (e.g. a web server's workers) sees the same
            # in-memory database instead of each getting its own empty one.
            options = {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
        self.engine = create_engine(url, echo=echo, **options)
        from procday.database.dbmodel import Base
        if clean_mode:
            Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        self._upgrade_schema()

    def _upgrade_schema(self) -> None:
        """Add columns introduced after a database was first created; create_all never alters tables."""
        columns = {column["name"] for column in inspect(self.engine).get_columns("recurrence")}
        if "anchor_date" not in columns:
            logger.info("Persistence Factory adding recurrence.anchor_date")
            with self.engine.begin() as connection:
                connection.execute(text("ALTER TABLE recurrence ADD COLUMN anchor_date DATE"))

    def create_unit_of_work(self, from_db=True) -> UnitOfWork:
        if from_db:
            return DBUnitOfWork(self.engine)
        return InMemoryUnitOfWork(self._memory_users)
