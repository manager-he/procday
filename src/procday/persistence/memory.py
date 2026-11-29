from typing import Dict, Optional

from procday.domain.errors import ConflictError
from procday.domain.user import User

from .interface import UserRepository


class InMemoryUserRepository(UserRepository):
    def __init__(self, users: Dict[int, User]) -> None:
        self._users = users

    def create(self, user: User) -> User:
        if user.id is None:
            user = User(max(self._users, default=0) + 1, user.name, user.email, user.address)
        if user.id in self._users:
            raise ConflictError(f"user {user.id} already exists")
        self._users[user.id] = user
        return user

    def get(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id)

    def first(self) -> Optional[User]:
        return self._users[min(self._users)] if self._users else None
