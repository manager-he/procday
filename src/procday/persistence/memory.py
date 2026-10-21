from procday.domain.user import User
from typing import Optional
from .interface import UserRepository

class InMemoryUserRepository(UserRepository):
    def __init__(self) -> None:
        super().__init__()
        self._users = {}

    def create(self, user: User) -> bool:
        if self.get(user_id=user.id) is None:
            self._users[user.id] = user
            return True
        return False

    def update(self, user: User) -> bool:
        if self.get(user_id=user.id):
            self._users[user.id] = user
            return True
        return False

    def delete(self, user_id: int) -> bool:
        if self.get(user_id=user_id):
            del self._users[user_id]
            return True
        return False

    def get(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id, None)