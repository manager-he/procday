from datetime import date, datetime, time
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from procday.domain.item import (
    LINK_MAX_LENGTH,
    LOCATION_MAX_LENGTH,
    RECORD_CLASS_DEFAULT,
    RECORD_VALUE_DIGITS,
    RECORD_VALUE_PLACES,
    TAG_MAX_LENGTH,
    TITLE_MAX_LENGTH,
    UNIT_MAX_LENGTH,
)
from procday.domain.user import USER_NAME_MAX_LENGTH


class Base(DeclarativeBase):
    pass

# Base.metadata

class User(Base):
    __tablename__ = "user_profile"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(USER_NAME_MAX_LENGTH))
    email: Mapped[Optional[str]] = mapped_column(String(100), unique=True)
    address: Mapped[Optional[str]] = mapped_column(String(254))

class Tag(Base):
    __tablename__ = "tag"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_profile.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(TAG_MAX_LENGTH))
    __table_args__ = (UniqueConstraint("user_id", "name"),)

class ItemTag(Base):
    __tablename__ = "item_tag"
    item_id: Mapped[int] = mapped_column(ForeignKey("item.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True)


class Recurrence(Base):
    __tablename__ = "recurrence"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_profile.id"))
    frequency: Mapped[str] = mapped_column(
        Enum("daily", "weekly", "monthly", "yearly", name="recurrence_frequency", validate_strings=True),
        default="weekly",
        nullable=False
    )
    interval: Mapped[int] = mapped_column(default=1, nullable=False)
    end_date: Mapped[Optional[date]]
    max_occurrences: Mapped[Optional[int]]
    anchor_date: Mapped[Optional[date]]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    modified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )
    items: Mapped[List["Item"]] = relationship(
        back_populates="recurrence",
        cascade="all, delete-orphan"
    )

class Item(Base):
    __tablename__ = "item"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_profile.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    modified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    description: Mapped[Optional[str]] = mapped_column(Text)
    item_type: Mapped[str] = mapped_column(
        Enum("task", "event", "reminder", "recorder", name="item_type", validate_strings=True)
    )
    begin_date: Mapped[Optional[date]]
    begin_time: Mapped[Optional[time]]
    end_date: Mapped[Optional[date]]
    end_time: Mapped[Optional[time]]
    status: Mapped[str] = mapped_column(
        Enum("todo", "missed", "in progress", "completed", "cancelled", name="item_status", validate_strings=True),
        default="todo"
    )
    recurrence_id: Mapped[Optional[int]] = mapped_column(ForeignKey("recurrence.id"))
    recurrence: Mapped[Optional["Recurrence"]] = relationship(
        back_populates="items"
    )
    tags: Mapped[List["Tag"]] = relationship(secondary="item_tag")
    __table_args__ = (
        Index("ix_item_user_begin", "user_id", "begin_date"),
        Index("ix_item_user_type", "user_id", "item_type"),
        Index("ix_item_recurrence", "recurrence_id"),
        # Never reuse the id of a deleted item: a held confirmation names its item by id.
        {"sqlite_autoincrement": True},
    )
    __mapper_args__ = {"polymorphic_on": item_type}


class Task(Item):
    __tablename__ = "task"
    id: Mapped[int] = mapped_column(
        ForeignKey("item.id", ondelete="CASCADE"),
        primary_key=True
    )
    priority: Mapped[int] = mapped_column(default=4)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    __mapper_args__ = {"polymorphic_identity": "task"}

class Event(Item):
    __tablename__ = "event"
    id: Mapped[int] = mapped_column(
        ForeignKey("item.id", ondelete="CASCADE"),
        primary_key=True
    )
    location: Mapped[Optional[str]] = mapped_column(String(LOCATION_MAX_LENGTH))
    event_url: Mapped[Optional[str]] = mapped_column(String(LINK_MAX_LENGTH))
    __mapper_args__ = {"polymorphic_identity": "event"}


class Reminder(Item):
    __tablename__ = "reminder"
    id: Mapped[int] = mapped_column(
        ForeignKey("item.id", ondelete="CASCADE"),
        primary_key=True
    )
    __mapper_args__ = {"polymorphic_identity": "reminder"}


# Record date is stored in Item.begin_date.
class Recorder(Item):
    __tablename__ = "recorder"
    id: Mapped[int] = mapped_column(
        ForeignKey("item.id", ondelete="CASCADE"),
        primary_key=True
    )
    value: Mapped[Decimal] = mapped_column(Numeric(RECORD_VALUE_DIGITS, RECORD_VALUE_PLACES), nullable=False)
    unit: Mapped[str] = mapped_column(String(UNIT_MAX_LENGTH), nullable=False)
    record_class: Mapped[str] = mapped_column(String(TAG_MAX_LENGTH), default=RECORD_CLASS_DEFAULT, nullable=False)
    __mapper_args__ = {"polymorphic_identity": "recorder"}


if __name__ == '__main__':
    print("--- Registered Tables and Columns ---")
    for table_name, table_obj in Base.metadata.tables.items():
        print(f"Table: {table_name}")
        
        # Access columns via the .c (or .columns) collection
        for column in table_obj.c:
            print(f"  - Column: {column.name} ({column.type})")
