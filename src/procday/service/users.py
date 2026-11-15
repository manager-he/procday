"""User use cases: create users and look up their display names."""

from typing import List, Optional

from procday.domain.user import User
from procday.logging.logging import get_logger
from procday.service.context import ServiceContext

logger = get_logger(__name__)


class UserService:
    def __init__(self, ctx: ServiceContext) -> None:
        self._ctx = ctx

    def create_user(self, name: str, uid: int = -1, email: Optional[str] = None, address: Optional[str] = None) -> User:
        logger.info(f"Service: creating user {name} with uid {uid}")
        with self._ctx.users() as repo:
            user = User(id=uid, name=name, email=email, address=address)
            repo.create(user)
            return user

    def get_user_names(self, user_ids: List[int]) -> List[str]:
        logger.info(f"Service: getting user names for {user_ids}")
        with self._ctx.users() as repo:
            users = [repo.get(user_id) for user_id in user_ids]
            return [f"{user.id}-{user.name}" for user in users if user is not None]
