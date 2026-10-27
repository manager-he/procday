
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .db import DBUserRepository, DBItemRepository, DBRecurrenceRepository
from .memory import InMemoryUserRepository
from procday.logging.logging import get_logger

logger = get_logger(__name__)

class PersistenceFactory:
    def __init__(self) -> None:
        pass

    def config_db(self, url, clean_mode = False, echo=False):
        logger.info(f"Persistence Factory configuring with database {url}")
        self.engine = create_engine(url, echo=echo)
        from procday.database.dbmodel import Base
        if clean_mode:
            Base.metadata.drop_all(self.engine)
            Base.metadata.create_all(self.engine)
        if url == "sqlite://":
            Base.metadata.create_all(self.engine)

    def create_user_repo(self, from_db=True):
        if from_db:
            return DBUserRepository(Session(self.engine))
        else:
            return InMemoryUserRepository()

    def create_item_repo(self, from_db=True):
        if from_db:
            return DBItemRepository(Session(self.engine))
        logger.error(f"db url is not set up for creating item repository")

    def create_recurrence_repo(self, from_db=True):
        if from_db:
            return DBRecurrenceRepository(Session(self.engine))
        logger.error("db url is not set up for creating recurrence repository")
