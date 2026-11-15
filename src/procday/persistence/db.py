from datetime import date, datetime, time
from decimal import Decimal
from functools import wraps
from typing import List, Literal, Optional
from sqlalchemy.orm import Session, selectin_polymorphic, selectinload
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, StatementError

from .interface import AnyItem, ItemType, UserRepository, ItemRepository, RecurrenceRepository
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
from procday.domain.errors import ConflictError, InvalidInputError, NotFoundError, ProcdayError
from procday.domain.user import User
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.recurrence import Recurrence


def _translates_db_errors(method):
    """Turn database rejections into domain errors; the unit of work rolls back the transaction."""
    @wraps(method)
    def wrapped(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except ProcdayError:
            raise
        except IntegrityError as error:
            raise ConflictError(str(error.orig)) from error
        except StatementError as error:
            raise InvalidInputError(str(error.orig)) from error
        except (TypeError, ValueError) as error:
            raise InvalidInputError(str(error)) from error

    return wrapped


class DBUserRepository(UserRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    @_translates_db_errors
    def create(self, user: User) -> User:
        if self.get(user.id) is not None:
            raise ConflictError(f"user {user.id} already exists")
        db_user = DBUser(name=user.name, email=user.email, address=user.address)
        self.session.add(db_user)
        self.session.flush()
        return self._to_domain_user(db_user)

    @_translates_db_errors
    def update(self, user: User) -> User:
        db_user = self._require_db_user(user.id)
        db_user.name = user.name
        db_user.email = user.email
        db_user.address = user.address
        self.session.flush()
        return self._to_domain_user(db_user)

    @_translates_db_errors
    def delete(self, user_id: int) -> User:
        db_user = self._require_db_user(user_id)
        deleted = self._to_domain_user(db_user)
        self.session.delete(db_user)
        self.session.flush()
        return deleted

    def get(self, user_id: int) -> Optional[User]:
        db_user = self._get_db_user(user_id)
        return self._to_domain_user(db_user) if db_user is not None else None

    def list_all_ids(self) -> List[int]:
        return list(self.session.scalars(select(DBUser.id)))

    def _get_db_user(self, user_id: int) -> Optional[DBUser]:
        stmt = select(DBUser).where(DBUser.id == user_id)
        return self.session.scalars(stmt).one_or_none()

    def _require_db_user(self, user_id: int) -> DBUser:
        db_user = self._get_db_user(user_id)
        if db_user is None:
            raise NotFoundError(f"user {user_id} not found")
        return db_user

    @staticmethod
    def _to_domain_user(db_user: DBUser) -> User:
        return User(db_user.id, db_user.name, db_user.email, db_user.address)


class DBItemRepository(ItemRepository):
    _ITEM_SUBTYPES = (DBTask, DBEvent, DBReminder, DBRecorder)

    def __init__(self, session: Session) -> None:
        self.session = session

    def _with_item_details(self, stmt):
        # Batch-load tags and subtype columns; otherwise each row costs extra queries.
        return stmt.options(selectinload(DBItem.tags), selectin_polymorphic(DBItem, self._ITEM_SUBTYPES))

    @_translates_db_errors
    def create(self, item: AnyItem) -> AnyItem:
        if item.user_id is None:
            raise InvalidInputError("item needs a user id")
        if item.id is not None and self._get_db_item(item.id) is not None:
            raise ConflictError(f"item {item.id} already exists")
        db_item = self._to_db_item(item)
        self.session.add(db_item)
        self.session.flush()
        return self._to_domain_item(db_item)

    @_translates_db_errors
    def update(self, item: AnyItem) -> AnyItem:
        if item.id is None:
            raise InvalidInputError("item needs an id to be updated")
        db_item = self._require_db_item(item.id)
        if not self._update_db_item(db_item, item):
            raise InvalidInputError(f"item {item.id} cannot change its type")
        self.session.flush()
        return self._to_domain_item(db_item)

    @_translates_db_errors
    def delete(self, item_id: int) -> AnyItem:
        db_item = self._require_db_item(item_id)
        item = self._to_domain_item(db_item)
        self.session.delete(db_item)
        self.session.flush()
        return item

    def get(self, item_id: int) -> Optional[AnyItem]:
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
        stmt = self._with_item_details(
            select(DBItem).where(
                DBItem.user_id == user_id,
                date_column.between(start_datetime.date(), end_datetime.date()),
            )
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

    def list_starting_between(self, user_id: int, start: date, end: date, item_types: tuple[ItemType, ...]) -> List[AnyItem]:
        return self._query_items(
            DBItem.user_id == user_id,
            DBItem.item_type.in_(item_types),
            DBItem.begin_date.between(start, end),
        )

    def list_spanning(self, user_id: int, start: date, end: date, item_types: tuple[ItemType, ...]) -> List[AnyItem]:
        last_day = func.coalesce(DBItem.end_date, DBItem.begin_date)
        return self._query_items(
            DBItem.user_id == user_id,
            DBItem.item_type.in_(item_types),
            DBItem.begin_date <= end,
            last_day >= start,
        )

    def list_undated(self, user_id: int, item_type: ItemType) -> List[AnyItem]:
        return self._query_items(
            DBItem.user_id == user_id,
            DBItem.item_type == item_type,
            DBItem.begin_date.is_(None),
        )

    def list_recurring(self, user_id: int) -> List[Task | Event]:
        return self._query_items(DBItem.user_id == user_id, DBItem.recurrence_id.is_not(None))

    def list_by_recurrence(self, recurrence_id: int) -> List[Task | Event]:
        return self._query_items(DBItem.recurrence_id == recurrence_id)

    def list_by_type(self, user_id: int, item_type: ItemType) -> List[AnyItem]:
        return self._query_items(DBItem.user_id == user_id, DBItem.item_type == item_type)

    def list_by_user(self, user_id: int) -> List[AnyItem]:
        return self._query_items(DBItem.user_id == user_id)

    def get_recurrence_id(self, item_id: int) -> Optional[int]:
        db_item = self._get_db_item(item_id)
        return db_item.recurrence_id if db_item is not None else None

    def _query_items(self, *criteria) -> List[AnyItem]:
        stmt = self._with_item_details(select(DBItem).where(*criteria))
        return [self._to_domain_item(db_item) for db_item in self.session.scalars(stmt)]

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

    def _require_db_item(self, item_id: int) -> DBItem:
        db_item = self._get_db_item(item_id)
        if db_item is None:
            raise NotFoundError(f"item {item_id} not found")
        return db_item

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


class DBRecurrenceRepository(RecurrenceRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    @_translates_db_errors
    def create(self, recurrence: Recurrence) -> Recurrence:
        db_recurrence = DBRecurrence(
            id=recurrence.id,
            user_id=recurrence.user_id,
            frequency=recurrence.frequency,
            interval=recurrence.interval,
            end_date=recurrence.end_date,
            max_occurrences=recurrence.max_occurrences,
        )
        self.session.add(db_recurrence)
        self.session.flush()
        return self._to_domain_recurrence(db_recurrence)

    @_translates_db_errors
    def update(self, recurrence: Recurrence) -> Recurrence:
        db_recurrence = self._require_db_recurrence(recurrence.id)
        db_recurrence.user_id = recurrence.user_id
        db_recurrence.frequency = recurrence.frequency
        db_recurrence.interval = recurrence.interval
        db_recurrence.end_date = recurrence.end_date
        db_recurrence.max_occurrences = recurrence.max_occurrences
        self.session.flush()
        return self._to_domain_recurrence(db_recurrence)

    @_translates_db_errors
    def delete(self, recurrence_id: int) -> Recurrence:
        db_recurrence = self._require_db_recurrence(recurrence_id)
        recurrence = self._to_domain_recurrence(db_recurrence)
        self.session.delete(db_recurrence)
        self.session.flush()
        return recurrence

    def _require_db_recurrence(self, recurrence_id: int) -> DBRecurrence:
        db_recurrence = self._get_db_recurrence(recurrence_id)
        if db_recurrence is None:
            raise NotFoundError(f"recurrence {recurrence_id} not found")
        return db_recurrence

    def get(self, recurrence_id: int) -> Optional[Recurrence]:
        db_recurrence = self._get_db_recurrence(recurrence_id)
        return self._to_domain_recurrence(db_recurrence) if db_recurrence is not None else None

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
