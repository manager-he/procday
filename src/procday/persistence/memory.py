from typing import Dict, List, Optional

from procday.domain.errors import ConflictError, NotFoundError
from procday.domain.user import User
from .interface import UserRepository


class InMemoryUserRepository(UserRepository):
    def __init__(self, users: Dict[int, User]) -> None:
        self._users = users

    def create(self, user: User) -> User:
        if user.id in self._users:
            raise ConflictError(f"user {user.id} already exists")
        self._users[user.id] = user
        return user

    def update(self, user: User) -> User:
        self._require(user.id)
        self._users[user.id] = user
        return user

    def delete(self, user_id: int) -> User:
        self._require(user_id)
        return self._users.pop(user_id)

    def get(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    def list_all_ids(self) -> List[int]:
        return list(self._users)

    def _require(self, user_id: int) -> None:
        if user_id not in self._users:
            raise NotFoundError(f"user {user_id} not found")