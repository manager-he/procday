from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import Engine, select

from .interface import UserRepository
from procday.database.dbmodel import User as DBUser
from procday.domain.user import User
from procday.logging.logging import get_logger

logger = get_logger(__name__)


class DBUserRepository(UserRepository):
    def __init__(self, session: Session) -> None:
        super().__init__()
        self.session = session

    def create(self, user: User) -> bool:
        if self.get(user_id=user.id) is None:
            db_user = DBUser(name=user.name, email=user.email, address=user.address)
            self.session.add(db_user)
            return True
        logger.debug(f"User DB can't create existing user {user.id}")
        return False

    def update(self, user: User) -> bool:
        db_user = self._get_db_user(user.id)
        if db_user:
            db_user.name = user.name
            db_user.email = user.email
            db_user.address = user.address
            self.session.flush()
            return True
        logger.debug(f"User DB can't update not existing user {user.id}")
        return False

    def delete(self, user_id: int) -> bool:
        db_user = self._get_db_user(user_id)
        if db_user:
            self.session.delete(db_user)
            self.session.flush()
            return True
        logger.debug(f"User DB can't delete not existing user {user_id}")
        return False

    def _get_db_user(self, user_id: int) -> Optional[DBUser]:
        stmt = select(DBUser).where(DBUser.id == user_id)
        return self.session.scalars(stmt).one_or_none()


    def get(self, user_id: int) -> Optional[User]:
        db_user = self._get_db_user(user_id)
        if db_user:
            return User(db_user.id, db_user.name, db_user.email, db_user.address)
        logger.debug(f"User DB can't get not existing user {user_id}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.session.commit()
        self.session.close()