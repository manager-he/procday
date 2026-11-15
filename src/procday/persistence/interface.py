from abc import ABC, abstractmethod
from datetime import date, datetime
from procday.domain.user import User
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.recurrence import Recurrence
from typing import Literal, Optional, List

# Write methods return the stored object or raise a ProcdayError; they never return None.
ItemType = Literal["task", "event", "reminder", "recorder"]
AnyItem = Task | Event | Reminder | Recorder


class UserRepository(ABC):
    @abstractmethod
    def create(self, user: User) -> User:
        raise NotImplementedError
    
    @abstractmethod
    def update(self, user: User) -> User:
        raise NotImplementedError

    @abstractmethod
    def delete(self, user_id: int) -> User:
        raise NotImplementedError
    
    @abstractmethod
    def get(self, user_id: int) -> Optional[User]:
        raise NotImplementedError

    @abstractmethod
    def list_all_ids(self) -> List[int]:
        raise NotImplementedError



class ItemRepository(ABC):
    @abstractmethod
    def create(self, item: AnyItem) -> AnyItem:
        raise NotImplementedError
    
    @abstractmethod
    def update(self, item: AnyItem) -> AnyItem:
        raise NotImplementedError

    @abstractmethod
    def delete(self, item_id: int) -> AnyItem:
        raise NotImplementedError
    
    @abstractmethod
    def get(self, item_id: int) -> Optional[AnyItem]:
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
    ) -> List[AnyItem]:
        raise NotImplementedError

    # Items whose begin date falls within the inclusive date range.
    @abstractmethod
    def list_starting_between(self, user_id: int, start: date, end: date, item_types: tuple[ItemType, ...]) -> List[AnyItem]:
        raise NotImplementedError

    # Items whose begin-to-end span (end defaults to begin) overlaps the inclusive date range.
    @abstractmethod
    def list_spanning(self, user_id: int, start: date, end: date, item_types: tuple[ItemType, ...]) -> List[AnyItem]:
        raise NotImplementedError

    @abstractmethod
    def list_undated(self, user_id: int, item_type: ItemType) -> List[AnyItem]:
        raise NotImplementedError

    @abstractmethod
    def list_recurring(self, user_id: int) -> List[Task | Event]:
        raise NotImplementedError

    @abstractmethod
    def list_by_recurrence(self, recurrence_id: int) -> List[Task | Event]:
        raise NotImplementedError

    @abstractmethod
    def list_by_type(self, user_id: int, item_type: ItemType) -> List[AnyItem]:
        raise NotImplementedError

    @abstractmethod
    def list_by_user(self, user_id: int) -> List[AnyItem]:
        raise NotImplementedError

    @abstractmethod
    def get_recurrence_id(self, item_id: int) -> Optional[int]:
        raise NotImplementedError


class RecurrenceRepository(ABC):
    @abstractmethod
    def create(self, recurrence: Recurrence) -> Recurrence:
        raise NotImplementedError

    @abstractmethod
    def update(self, recurrence: Recurrence) -> Recurrence:
        raise NotImplementedError

    @abstractmethod
    def delete(self, recurrence_id: int) -> Recurrence:
        raise NotImplementedError

    @abstractmethod
    def get(self, recurrence_id: int) -> Optional[Recurrence]:
        raise NotImplementedError

    @abstractmethod
    def get_item_ids(self, recurrence_id: int) -> List[int]:
        raise NotImplementedError