"""The app's single user: looked up on start, created on first launch."""

from typing import Optional

from procday.domain.errors import ConflictError
from procday.domain.user import USER_NAME_MAX_LENGTH, User
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext
from procday.service.requests import required_text

logger = get_logger(__name__)


class UserService:
    def __init__(self, ctx: ServiceContext) -> None:
        self._ctx = ctx

    def current(self) -> Optional[User]:
        """The app's user, or None before first-launch setup."""
        with self._ctx.unit_of_work() as uow:
            user = uow.users.first()
        if user is not None:
            self._ctx.remember_user(user.id)
        return user

    def set_up(self, name: str, email: Optional[str] = None, address: Optional[str] = None) -> User:
        """Create the app's user; the storage assigns the id. Raises ConflictError if one exists."""
        name = required_text("name", name, USER_NAME_MAX_LENGTH)
        with self._ctx.unit_of_work() as uow:
            if uow.users.first() is not None:
                raise ConflictError("the user is already set up")
            user = uow.users.create(User(id=None, name=name, email=email, address=address))
        logger.info(f"Service: set up user {user.id}")
        self._ctx.remember_user(user.id)
        return user
