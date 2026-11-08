from abc import ABC, abstractmethod
from datetime import datetime
from procday.domain.user import User
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.recurrence import Recurrence
from typing import Literal, Optional, List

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

    @abstractmethod
    def list_all_ids(self) -> List[int]:
        raise NotImplementedError



class ItemRepository(ABC):
    @abstractmethod
    def create(self, item: Task | Event | Reminder | Recorder) -> Optional[Task | Event | Reminder | Recorder]:
        raise NotImplementedError
    
    @abstractmethod
    def update(self, item: Task | Event | Reminder | Recorder) -> Optional[Task | Event | Reminder | Recorder]:
        raise NotImplementedError

    @abstractmethod
    def delete(self, item_id: int) -> Optional[Task | Event | Reminder | Recorder]:
        raise NotImplementedError
    
    @abstractmethod
    def get(self, item_id: int) -> Optional[Task | Event | Reminder | Recorder]:
        raise NotImplementedError

    # Items whose begin or deadline (end) date and time fall within the range.
    @abstractmethod
    def search(
        self,
        user_id: int,
        *,
        start_datetime: datetime,
        end_datetime: datetime,
        date_field: Literal["begin", "deadline"] = "begin",
    ) -> List[Task | Event]:
        raise NotImplementedError

    @abstractmethod
    def list_by_type(self, user_id: int, item_type: Literal["reminder", "recorder"]) -> List[Reminder | Recorder]:
        raise NotImplementedError

    @abstractmethod
    def list_by_user(self, user_id: int) -> List[Task | Event | Reminder | Recorder]:
        raise NotImplementedError

    @abstractmethod
    def get_recurrence_id(self, item_id: int) -> Optional[int]:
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

    @abstractmethod
    def get_item_ids(self, recurrence_id: int) -> List[int]:
        raise NotImplementedError