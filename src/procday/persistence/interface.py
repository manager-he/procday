from abc import ABC, abstractmethod
from procday.domain.user import User

class UserRepository(ABC):
    @abstractmethod
    def create(self, user: User):
        raise NotImplementedError
    
    @abstractmethod
    def update(self, user: User):
        raise NotImplementedError

    @abstractmethod
    def delete(self, user_id: int):
        raise NotImplementedError
    
    @abstractmethod
    def get(self, user_id: int) -> User:
        raise NotImplementedError