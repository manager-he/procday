from procday.domain.user import User
from typing import List, Optional
from .interface import UserRepository

cache_for_memory_repo = {}

class InMemoryUserRepository(UserRepository):
    def __init__(self) -> None:
        super().__init__()

    def __enter__(self):
        if 'user' not in cache_for_memory_repo:
            cache_for_memory_repo['user'] = {}
        self._users = cache_for_memory_repo['user']
        return self

    def __exit__(self, exc_type, exc, tb):
        pass

    def create(self, user: User) -> Optional[User]:
        if self.get(user_id=user.id) is None:
            self._users[user.id] = user
            return user

    def update(self, user: User) -> Optional[User]:
        if self.get(user_id=user.id):
            self._users[user.id] = user
            return user

    def delete(self, user_id: int) -> Optional[User]:
        if self.get(user_id=user_id):
            del self._users[user_id]
            return self._users[user_id]

    def get(self, user_id: int) -> Optional[User]:
        return self._users.get(user_id, None)

    def list_all_ids(self) -> List[int]:
        return list(self._users.keys())