from dataclasses import dataclass
from datetime import datetime, time
from decimal import Decimal
from functools import wraps
from typing import Any, Callable, List, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session, selectinload

from procday.database.dbmodel import (
    Event as DBEvent,
)
from procday.database.dbmodel import (
    Item as DBItem,
)
from procday.database.dbmodel import (
    ItemTag as DBItemTag,
)
from procday.database.dbmodel import (
    Recorder as DBRecorder,
)
from procday.database.dbmodel import (
    Recurrence as DBRecurrence,
)
from procday.database.dbmodel import (
    Reminder as DBReminder,
)
from procday.database.dbmodel import (
    Tag as DBTag,
)
from procday.database.dbmodel import (
    Task as DBTask,
)
from procday.database.dbmodel import (
    User as DBUser,
)
from procday.domain.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    ProcdayError,
)
from procday.domain.item import CANCELLED, Event, Recorder, Reminder, Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK, ItemKind, kind_of
from procday.domain.recurrence import Recurrence, RecurrenceRule
from procday.domain.user import User

from .interface import (
    AnyItem,
    ItemQuery,
    ItemRepository,
    RecurrenceRepository,
    TagRepository,
    UserRepository,
)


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
        except (TypeError, ValueError, OverflowError) as error:
            raise InvalidInputError(str(error)) from error

    return wrapped


class DBUserRepository(UserRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    @_translates_db_errors
    def create(self, user: User) -> User:
        if user.id is not None and self.get(user.id) is not None:
            raise ConflictError(f"user {user.id} already exists")
        db_user = DBUser(id=user.id, name=user.name, email=user.email, address=user.address)
        self.session.add(db_user)
        self.session.flush()
        return self._to_domain_user(db_user)

    def get(self, user_id: int) -> Optional[User]:
        db_user = self.session.get(DBUser, user_id)
        return self._to_domain_user(db_user) if db_user is not None else None

    def first(self) -> Optional[User]:
        db_user = self.session.scalars(select(DBUser).order_by(DBUser.id).limit(1)).one_or_none()
        return self._to_domain_user(db_user) if db_user is not None else None

    @staticmethod
    def _to_domain_user(db_user: DBUser) -> User:
        return User(db_user.id, db_user.name, db_user.email, db_user.address)


@dataclass(frozen=True)
class _ItemMapper:
    """How one item kind maps onto the shared item table and its subtype table."""

    db_model: type[DBItem]
    to_columns: Callable[[Any], dict]
    to_domain: Callable[[Any, dict], Any]


def _task_columns(task: Task) -> dict:
    return {
        "status": task.status,
        "recurrence_id": task.recurrence_id,
        "begin_date": task.target_date,
        "begin_time": task.target_time,
        "end_date": task.ddl_date,
        "end_time": task.ddl_time,
        "priority": task.priority,
        "completed_at": task.completed_at,
    }


def _task_from(db_item: DBTask, common: dict) -> Task:
    return Task(
        **common,
        status=db_item.status,
        recurrence_id=db_item.recurrence_id,
        priority=db_item.priority,
        completed_at=db_item.completed_at,
        target_date=db_item.begin_date,
        target_time=db_item.begin_time,
        ddl_date=db_item.end_date,
        ddl_time=db_item.end_time,
    )


def _event_columns(event: Event) -> dict:
    return {
        "status": event.status,
        "recurrence_id": event.recurrence_id,
        "begin_date": event.begin_date,
        "begin_time": event.begin_time,
        "end_date": event.end_date,
        "end_time": event.end_time,
        "location": event.location,
        "event_url": event.link,
    }


def _event_from(db_item: DBEvent, common: dict) -> Event:
    return Event(
        **common,
        status=db_item.status,
        recurrence_id=db_item.recurrence_id,
        begin_date=db_item.begin_date,
        begin_time=db_item.begin_time,
        end_date=db_item.end_date,
        end_time=db_item.end_time,
        location=db_item.location,
        link=db_item.event_url,
    )


def _reminder_columns(reminder: Reminder) -> dict:
    return {"status": reminder.status, "begin_date": reminder.begin_date, "begin_time": reminder.begin_time}


def _reminder_from(db_item: DBReminder, common: dict) -> Reminder:
    return Reminder(**common, status=db_item.status, begin_date=db_item.begin_date, begin_time=db_item.begin_time)


def _record_columns(record: Recorder) -> dict:
    return {
        "begin_date": record.begin_date,
        "value": record.value,
        "unit": record.unit,
        "record_class": record.record_class,
    }


def _record_from(db_item: DBRecorder, common: dict) -> Recorder:
    return Recorder(
        **common,
        value=Decimal(str(db_item.value)),
        unit=db_item.unit,
        begin_date=db_item.begin_date,
        record_class=db_item.record_class,
    )


# Adding an item kind means adding one entry here (plus its ORM model and domain class).
_MAPPERS: dict[str, _ItemMapper] = {
    TASK.name: _ItemMapper(DBTask, _task_columns, _task_from),
    EVENT.name: _ItemMapper(DBEvent, _event_columns, _event_from),
    REMINDER.name: _ItemMapper(DBReminder, _reminder_columns, _reminder_from),
    RECORD.name: _ItemMapper(DBRecorder, _record_columns, _record_from),
}


class DBItemRepository(ItemRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    @_translates_db_errors
    def get[T](self, item_id: int, kind: ItemKind[T]) -> Optional[T]:
        db_item = self._get_db_item(item_id, kind)
        return self._to_domain_item(db_item) if db_item is not None else None

    def find[T](self, query: ItemQuery[T]) -> List[T]:
        model = _MAPPERS[query.kind.name].db_model
        stmt = select(model).where(*self._to_sql(model, query)).order_by(model.id).options(selectinload(model.tags))
        return [self._to_domain_item(db_item) for db_item in self.session.scalars(stmt)]

    @_translates_db_errors
    def create[T: AnyItem](self, item: T) -> T:
        kind = kind_of(item)
        if item.user_id is None:
            raise InvalidInputError("item needs a user id")
        if item.id is not None and self.session.get(DBItem, item.id) is not None:
            raise ConflictError(f"item {item.id} already exists")
        db_item = _MAPPERS[kind.name].db_model(
            id=item.id,
            user_id=item.user_id,
            title=item.title,
            description=item.description,
            **_MAPPERS[kind.name].to_columns(item),
        )
        db_item.tags = self._get_or_create_tags(item.user_id, item.tags)
        self.session.add(db_item)
        self.session.flush()
        return self._to_domain_item(db_item)

    @_translates_db_errors
    def update[T: AnyItem](self, item: T) -> T:
        kind = kind_of(item)
        if item.id is None:
            raise InvalidInputError("item needs an id to be updated")
        db_item = self._require_db_item(item.id, kind)
        user_id = item.user_id if item.user_id is not None else db_item.user_id
        columns = {
            "user_id": user_id,
            "title": item.title,
            "description": item.description,
            **_MAPPERS[kind.name].to_columns(item),
        }
        for name, value in columns.items():
            setattr(db_item, name, value)
        db_item.tags = self._get_or_create_tags(user_id, item.tags)
        self.session.flush()
        return self._to_domain_item(db_item)

    @_translates_db_errors
    def delete[T](self, item_id: int, kind: ItemKind[T]) -> T:
        db_item = self._require_db_item(item_id, kind)
        item = self._to_domain_item(db_item)
        self.session.delete(db_item)
        self.session.flush()
        return item

    @staticmethod
    def _to_sql(model: type[DBItem], query: ItemQuery) -> list:
        """Translate the query's conditions into SQL criteria on the kind's model."""
        criteria = [model.user_id == query.user_id]
        on_column = model.begin_date if query.on == "begin" else model.end_date
        if query.start is not None:
            if query.match == "within":
                criteria.append(on_column.between(query.start, query.end))
            else:
                criteria.append(model.begin_date <= query.end)
                criteria.append(func.coalesce(model.end_date, model.begin_date) >= query.start)
        if query.dated is not None:
            criteria.append(on_column.is_not(None) if query.dated else on_column.is_(None))
        if query.recurrence_id is not None:
            criteria.append(model.recurrence_id == query.recurrence_id)
        if query.recurring is not None:
            criteria.append(model.recurrence_id.is_not(None) if query.recurring else model.recurrence_id.is_(None))
        if query.statuses is not None:
            criteria.append(model.status.in_(query.statuses))
        if not query.include_cancelled:
            criteria.append(model.status != CANCELLED)
        if query.tag is not None:
            criteria.append(model.tags.any(DBTag.name == query.tag))
        if query.completed_between is not None:
            first, last = query.completed_between
            criteria.append(DBTask.completed_at.between(datetime.combine(first, time.min), datetime.combine(last, time.max)))
        return criteria

    def _get_db_item(self, item_id: int, kind: ItemKind) -> Optional[DBItem]:
        model = _MAPPERS[kind.name].db_model
        return self.session.scalars(select(model).where(model.id == item_id)).one_or_none()

    def _require_db_item(self, item_id: int, kind: ItemKind) -> DBItem:
        db_item = self._get_db_item(item_id, kind)
        if db_item is None:
            raise NotFoundError(f"{kind.label} {item_id} not found")
        return db_item

    def _get_or_create_tags(self, user_id: int, names: Optional[list[str]]) -> list[DBTag]:
        tags = []
        for name in names or []:
            stmt = select(DBTag).where(DBTag.user_id == user_id, DBTag.name == name)
            tag = self.session.scalars(stmt).one_or_none()
            tags.append(tag if tag is not None else DBTag(name=name, user_id=user_id))
        return tags

    @staticmethod
    def _to_domain_item(db_item: DBItem):
        common = {
            "id": db_item.id,
            "user_id": db_item.user_id,
            "title": db_item.title,
            "description": db_item.description,
            "tags": [tag.name for tag in db_item.tags],
        }
        return _MAPPERS[db_item.item_type].to_domain(db_item, common)


class DBTagRepository(TagRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    def counts(self, user_id: int, kind: Optional[ItemKind] = None) -> List[tuple[str, int]]:
        uses = func.count(DBItemTag.item_id)
        stmt = (
            select(DBTag.name, uses)
            .join(DBItemTag, DBItemTag.tag_id == DBTag.id)
            .join(DBItem, DBItem.id == DBItemTag.item_id)
            .where(DBTag.user_id == user_id, DBItem.status != CANCELLED)
            .group_by(DBTag.name)
            .order_by(uses.desc(), DBTag.name)
        )
        if kind is not None:
            stmt = stmt.where(DBItem.item_type == kind.name)
        return [(name, count) for name, count in self.session.execute(stmt)]

    @_translates_db_errors
    def rename(self, user_id: int, old: str, new: str) -> int:
        old_tag = self._find(user_id, old)
        if old_tag is None or old == new:
            return 0
        item_ids = set(self.session.scalars(select(DBItemTag.item_id).where(DBItemTag.tag_id == old_tag.id)))
        new_tag = self._find(user_id, new)
        if new_tag is None:
            old_tag.name = new
        else:
            already_tagged = set(self.session.scalars(select(DBItemTag.item_id).where(DBItemTag.tag_id == new_tag.id)))
            self.session.add_all(DBItemTag(item_id=item_id, tag_id=new_tag.id) for item_id in item_ids - already_tagged)
            self.session.execute(delete(DBItemTag).where(DBItemTag.tag_id == old_tag.id))
            self.session.delete(old_tag)
        self.session.flush()
        # Loaded items still hold their old tag lists; reload them on next access.
        self.session.expire_all()
        return len(item_ids)

    def _find(self, user_id: int, name: str) -> Optional[DBTag]:
        return self.session.scalars(select(DBTag).where(DBTag.user_id == user_id, DBTag.name == name)).one_or_none()


class DBRecurrenceRepository(RecurrenceRepository):
    def __init__(self, session: Session) -> None:
        self.session = session

    @_translates_db_errors
    def create(self, recurrence: Recurrence) -> Recurrence:
        rule = recurrence.rule
        db_recurrence = DBRecurrence(
            id=recurrence.id,
            user_id=recurrence.user_id,
            frequency=rule.frequency,
            interval=rule.interval,
            end_date=rule.end_date,
            max_occurrences=rule.max_occurrences,
            anchor_date=recurrence.anchor,
        )
        self.session.add(db_recurrence)
        self.session.flush()
        return self._to_domain_recurrence(db_recurrence)

    def get(self, recurrence_id: int) -> Optional[Recurrence]:
        db_recurrence = self.session.get(DBRecurrence, recurrence_id)
        return self._to_domain_recurrence(db_recurrence) if db_recurrence is not None else None

    @staticmethod
    def _to_domain_recurrence(db_recurrence: DBRecurrence) -> Recurrence:
        rule = RecurrenceRule(
            db_recurrence.frequency, db_recurrence.interval, db_recurrence.end_date, db_recurrence.max_occurrences
        )
        return Recurrence(user_id=db_recurrence.user_id, rule=rule, anchor=db_recurrence.anchor_date, id=db_recurrence.id)
