from datetime import datetime, time
from decimal import Decimal
from functools import wraps
from typing import List, Literal, Optional
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .interface import UserRepository, ItemRepository, RecurrenceRepository
from procday.database.dbmodel import (
    Event as DBEvent,
    Item as DBItem,
    Recorder as DBRecorder,
    Recurrence as DBRecurrence,
    Reminder as DBReminder,
    Tag as DBTag,
    Task as DBTask,
    User as DBUser,
)
from procday.domain.user import User
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.recurrence import Recurrence
from procday.logging.logging import get_logger

logger = get_logger(__name__)


def _handles_bad_request(method):
    @wraps(method)
    def wrapped(repository, *args, **kwargs):
        try:
            return method(repository, *args, **kwargs)
        except (SQLAlchemyError, LookupError, TypeError, ValueError) as error:
            repository.session.rollback()
            logger.info("Rejected invalid repository request: %s", error)
            return None

    return wrapped


def _finish_session(session: Session, exc_type) -> None:
    try:
        if exc_type is None:
            session.commit()
        else:
            session.rollback()
    except (SQLAlchemyError, LookupError, TypeError, ValueError) as error:
        session.rollback()
        logger.info("Rejected invalid database transaction: %s", error)
    finally:
        session.close()


class DBUserRepository(UserRepository):
    def __init__(self, session: Session) -> None:
        super().__init__()
        self.session = session

    @_handles_bad_request
    def create(self, user: User) -> Optional[User]:
        if self.get(user_id=user.id) is None:
            db_user = DBUser(name=user.name, email=user.email, address=user.address)
            self.session.add(db_user)
            self.session.commit()
            return self.get(db_user.id)
        logger.debug(f"User DB can't create existing user {user.id}")

    @_handles_bad_request
    def update(self, user: User) -> Optional[User]:
        db_user = self._get_db_user(user.id)
        if db_user:
            db_user.name = user.name
            db_user.email = user.email
            db_user.address = user.address
            return user
        logger.debug(f"User DB can't update not existing user {user.id}")

    @_handles_bad_request
    def delete(self, user_id: int) -> Optional[User]:
        delete_db_user = self._get_db_user(user_id)
        if delete_db_user:
            delete_user = self.get(user_id)
            self.session.delete(delete_db_user)
            return delete_user
        logger.debug(f"User DB can't delete not existing user {user_id}")

    def _get_db_user(self, user_id: int) -> Optional[DBUser]:
        stmt = select(DBUser).where(DBUser.id == user_id)
        return self.session.scalars(stmt).one_or_none()

    def list_all_ids(self) -> List[int]:
        return list(self.session.scalars(select(DBUser.id)))


    @_handles_bad_request
    def get(self, user_id: int) -> Optional[User]:
        db_user = self._get_db_user(user_id)
        if db_user:
            return User(db_user.id, db_user.name, db_user.email, db_user.address)
        logger.debug(f"User DB can't get not existing user {user_id}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        _finish_session(self.session, exc_type)


class DBItemRepository(ItemRepository):
    def __init__(self, session: Session) -> None:
        super().__init__()
        self.session = session

    @_handles_bad_request
    def create(self, item: Task | Event | Reminder | Recorder) -> Optional[Task | Event | Reminder | Recorder]:
        if item.user_id is None:
            logger.debug("Item DB can't create item without a user id")
            return None
        if item.id is not None and self._get_db_item(item.id) is not None:
            logger.debug(f"Item DB can't create existing item {item.id}")
            return None

        db_item = self._to_db_item(item)
        self.session.add(db_item)
        self.session.commit()
        return self.get(db_item.id)

    @_handles_bad_request
    def update(self, item: Task | Event | Reminder | Recorder) -> Optional[Task | Event | Reminder | Recorder]:
        if item.id is None:
            logger.debug("Item DB can't update item without an id")
            return None
        db_item = self._get_db_item(item.id)
        if db_item is None:
            logger.debug(f"Item DB can't update not existing item {item.id}")
            return None
        if not self._update_db_item(db_item, item):
            logger.debug(f"Item DB can't change item type for item {item.id}")
            return None
        return self._to_domain_item(db_item)

    @_handles_bad_request
    def delete(self, item_id: int) -> Optional[Task | Event | Reminder | Recorder]:
        db_item = self._get_db_item(item_id)
        if db_item is None:
            logger.debug(f"Item DB can't delete not existing item {item_id}")
            return None
        item = self._to_domain_item(db_item)
        self.session.delete(db_item)
        return item

    @_handles_bad_request
    def get(self, item_id: int) -> Optional[Task | Event | Reminder | Recorder]:
        db_item = self._get_db_item(item_id)
        return self._to_domain_item(db_item) if db_item is not None else None

    def search(
        self,
        user_id: int,
        *,
        start_datetime: datetime,
        end_datetime: datetime,
        date_field: Literal["begin", "deadline"] = "begin",
    ) -> List[Task | Event | Reminder | Recorder]:
        is_deadline = date_field == "deadline"
        date_column = DBItem.end_date if is_deadline else DBItem.begin_date
        stmt = select(DBItem).where(
            DBItem.user_id == user_id,
            date_column.between(start_datetime.date(), end_datetime.date()),
        )
        found = []
        for db_item in self.session.scalars(stmt):
            if is_deadline and db_item.end_time is None:
                found.append(self._to_domain_item(db_item))
                continue
            if is_deadline:
                anchor = datetime.combine(db_item.end_date, db_item.end_time)
            else:
                anchor = datetime.combine(db_item.begin_date, db_item.begin_time or time.min)
            if start_datetime <= anchor <= end_datetime:
                found.append(self._to_domain_item(db_item))
        return found

    def list_by_type(self, user_id: int, item_type: Literal["reminder", "recorder"]) -> List[Reminder | Recorder]:
        stmt = select(DBItem).where(DBItem.user_id == user_id, DBItem.item_type == item_type)
        return [self._to_domain_item(db_item) for db_item in self.session.scalars(stmt)]

    def list_by_user(self, user_id: int) -> List[Task | Event | Reminder | Recorder]:
        stmt = select(DBItem).where(DBItem.user_id == user_id)
        return [self._to_domain_item(db_item) for db_item in self.session.scalars(stmt)]

    @_handles_bad_request
    def get_recurrence_id(self, item_id: int) -> Optional[int]:
        db_item = self._get_db_item(item_id)
        return db_item.recurrence_id if db_item is not None else None

    def _to_db_item(self, item: Task | Event | Reminder | Recorder) -> DBItem:
        model = self._db_model_for(item)
        db_item = model(
            id=item.id,
            user_id=item.user_id,
            title=item.title,
            description=item.description,
            **self._type_fields(item),
        )
        db_item.tags = self._get_or_create_tags(item.user_id, item.tags)
        return db_item

    def _update_db_item(self, db_item: DBItem, item: Task | Event | Reminder | Recorder) -> bool:
        if not isinstance(db_item, self._db_model_for(item)):
            return False

        user_id = item.user_id if item.user_id is not None else db_item.user_id
        fields = {
            "user_id": user_id,
            "title": item.title,
            "description": item.description,
            **self._type_fields(item),
        }
        for name, value in fields.items():
            setattr(db_item, name, value)
        db_item.tags = self._get_or_create_tags(user_id, item.tags)
        return True

    @staticmethod
    def _db_model_for(item: Task | Event | Reminder | Recorder) -> type[DBItem]:
        if isinstance(item, Task):
            return DBTask
        if isinstance(item, Event):
            return DBEvent
        if isinstance(item, Reminder):
            return DBReminder
        if isinstance(item, Recorder):
            return DBRecorder
        raise TypeError(f"Unsupported item type: {type(item).__name__}")

    @staticmethod
    def _type_fields(item: Task | Event | Reminder | Recorder) -> dict:
        if isinstance(item, Task):
            return {
                "status": item.status,
                "recurrence_id": item.recurrence_id,
                "begin_date": item.target_date,
                "begin_time": item.target_time,
                "end_date": item.ddl_date,
                "end_time": item.ddl_time,
                "priority": item.priority,
                "completed_at": item.completed_at,
            }
        if isinstance(item, Event):
            return {
                "status": item.status,
                "recurrence_id": item.recurrence_id,
                "begin_date": item.begin_date,
                "begin_time": item.begin_time,
                "end_date": item.end_date,
                "end_time": item.end_time,
                "location": item.location,
                "event_url": item.link,
            }
        if isinstance(item, Reminder):
            return {
                "status": item.status,
                "begin_date": item.begin_date,
                "begin_time": item.begin_time,
            }
        if isinstance(item, Recorder):
            return {
                "begin_date": item.begin_date,
                "value": item.value,
                "unit": item.unit,
                "record_class": item.record_class,
            }
        raise TypeError(f"Unsupported item type: {type(item).__name__}")

    def _get_db_item(self, item_id: int) -> Optional[DBItem]:
        stmt = select(DBItem).where(DBItem.id == item_id)
        return self.session.scalars(stmt).one_or_none()

    def _get_or_create_tags(self, user_id: int, names: Optional[list[str]]) -> list[DBTag]:
        tags = []
        for name in names or []:
            stmt = select(DBTag).where(DBTag.user_id == user_id, DBTag.name == name)
            tag = self.session.scalars(stmt).one_or_none()
            tags.append(tag if tag is not None else DBTag(name=name, user_id=user_id))
        return tags

    @staticmethod
    def _to_domain_item(db_item: DBItem) -> Task | Event | Reminder | Recorder:
        common_fields = {
            "id": db_item.id,
            "user_id": db_item.user_id,
            "title": db_item.title,
            "description": db_item.description,
            "tags": [tag.name for tag in db_item.tags],
        }
        if isinstance(db_item, DBReminder):
            return Reminder(
                **common_fields,
                status=db_item.status,
                begin_date=db_item.begin_date,
                begin_time=db_item.begin_time,
            )
        if isinstance(db_item, DBRecorder):
            return Recorder(
                **common_fields,
                value=Decimal(str(db_item.value)),
                unit=db_item.unit,
                begin_date=db_item.begin_date,
                record_class=db_item.record_class,
            )
        if isinstance(db_item, DBTask):
            return Task(
                **common_fields,
                status=db_item.status,
                recurrence_id=db_item.recurrence_id,
                priority=db_item.priority,
                completed_at=db_item.completed_at,
                target_date=db_item.begin_date,
                target_time=db_item.begin_time,
                ddl_date=db_item.end_date,
                ddl_time=db_item.end_time,
            )
        if isinstance(db_item, DBEvent):
            return Event(
                **common_fields,
                status=db_item.status,
                recurrence_id=db_item.recurrence_id,
                begin_date=db_item.begin_date,
                begin_time=db_item.begin_time,
                end_date=db_item.end_date,
                end_time=db_item.end_time,
                location=db_item.location,
                link=db_item.event_url,
            )
        raise TypeError(f"Unsupported database item type: {type(db_item).__name__}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        _finish_session(self.session, exc_type)


class DBRecurrenceRepository(RecurrenceRepository):
    def __init__(self, session: Session) -> None:
        super().__init__()
        self.session = session

    @_handles_bad_request
    def create(self, recurrence: Recurrence) -> Optional[Recurrence]:
        db_recurrence = DBRecurrence(
            id=recurrence.id,
            user_id=recurrence.user_id,
            frequency=recurrence.frequency,
            interval=recurrence.interval,
            end_date=recurrence.end_date,
            max_occurrences=recurrence.max_occurrences,
        )
        self.session.add(db_recurrence)
        self.session.commit()
        return self.get(db_recurrence.id)

    @_handles_bad_request
    def update(self, recurrence: Recurrence) -> Optional[Recurrence]:
        if recurrence.id is None:
            return None
        db_recurrence = self._get_db_recurrence(recurrence.id)
        if db_recurrence is None:
            return None
        db_recurrence.user_id = recurrence.user_id
        db_recurrence.frequency = recurrence.frequency
        db_recurrence.interval = recurrence.interval
        db_recurrence.end_date = recurrence.end_date
        db_recurrence.max_occurrences = recurrence.max_occurrences
        return self._to_domain_recurrence(db_recurrence)

    @_handles_bad_request
    def delete(self, recurrence_id: int) -> Optional[Recurrence]:
        db_recurrence = self._get_db_recurrence(recurrence_id)
        if db_recurrence is None:
            return None
        recurrence = self._to_domain_recurrence(db_recurrence)
        self.session.delete(db_recurrence)
        return recurrence

    @_handles_bad_request
    def get(self, recurrence_id: int) -> Optional[Recurrence]:
        db_recurrence = self._get_db_recurrence(recurrence_id)
        return (
            self._to_domain_recurrence(db_recurrence)
            if db_recurrence is not None
            else None
        )

    def _get_db_recurrence(self, recurrence_id: int) -> Optional[DBRecurrence]:
        stmt = select(DBRecurrence).where(DBRecurrence.id == recurrence_id)
        return self.session.scalars(stmt).one_or_none()

    def get_item_ids(self, recurrence_id: int) -> List[int]:
        stmt = select(DBItem.id).where(DBItem.recurrence_id == recurrence_id)
        return list(self.session.scalars(stmt))

    @staticmethod
    def _to_domain_recurrence(db_recurrence: DBRecurrence) -> Recurrence:
        return Recurrence(
            id=db_recurrence.id,
            user_id=db_recurrence.user_id,
            frequency=db_recurrence.frequency,
            interval=db_recurrence.interval,
            end_date=db_recurrence.end_date,
            max_occurrences=db_recurrence.max_occurrences,
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        _finish_session(self.session, exc_type)

    
