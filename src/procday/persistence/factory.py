
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .db import DBUserRepository
from .memory import InMemoryUserRepository
from procday.logging.logging import get_logger

logger = get_logger(__name__)

class PersistenceFactory:
    def __init__(self) -> None:
        pass

    def config_db(self, url, echo=False):
        logger.info(f"Persistence Factory configuring with database {url}")
        self.engine = create_engine(url, echo=echo)
        if url == "sqlite://":
            from procday.database.dbmodel import Base
            Base.metadata.create_all(self.engine)

    def create_user_repo(self, from_db=True):
        if from_db:
            return DBUserRepository(Session(self.engine))
        else:
            return InMemoryUserRepository()
