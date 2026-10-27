from abc import ABC, abstractmethod
from procday.domain.user import User
from procday.domain.item import Event, Task
from procday.domain.recurrence import Recurrence
from typing import Optional

class UserRepository(ABC):
    @abstractmethod
    def create(self, user: User) -> Optional[User]:
        raise NotImplementedError
    
    @abstractmethod
    def update(self, user: User) -> Optional[User]:
        raise NotImplementedError

    @abstractmethod
    def delete(self, user_id: int) -> Optional[User]:
        raise NotImplementedError
    
    @abstractmethod
    def get(self, user_id: int) -> Optional[User]:
        raise NotImplementedError



class ItemRepository(ABC):
    @abstractmethod
    def create(self, item: Task | Event) -> Optional[Task | Event]:
        raise NotImplementedError
    
    @abstractmethod
    def update(self, item: Task | Event) -> Optional[Task | Event]:
        raise NotImplementedError

    @abstractmethod
    def delete(self, item_id: int) -> Optional[Task | Event]:
        raise NotImplementedError
    
    @abstractmethod
    def get(self, item_id: int) -> Optional[Task | Event]:
        raise NotImplementedError


class RecurrenceRepository(ABC):
    @abstractmethod
    def create(self, recurrence: Recurrence) -> Optional[Recurrence]:
        raise NotImplementedError

    @abstractmethod
    def update(self, recurrence: Recurrence) -> Optional[Recurrence]:
        raise NotImplementedError

    @abstractmethod
    def delete(self, recurrence_id: int) -> Optional[Recurrence]:
        raise NotImplementedError

    @abstractmethod
    def get(self, recurrence_id: int) -> Optional[Recurrence]:
        raise NotImplementedError