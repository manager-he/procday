"""The HTTP contract: JSON shapes in and out. No rules live here; the service checks every value.

Input models only convert JSON into Python types (dates, times, decimals, recurrence rules).
`to_service()` keeps just the fields the client sent, so on update a missing field is left alone and a
null field is cleared, matching the service's update rule.
Output models are read from the domain objects the service returns.
"""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Any, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

from procday.domain.recurrence import RecurrenceRule

# Record values are exact decimals in the service and plain JSON numbers on the wire.
Number = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

TaskStatus = Literal["todo", "completed"]
EventStatus = Literal["todo", "in progress", "completed", "missed"]
ReminderStatus = Literal["todo", "completed"]


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def to_service(self) -> dict[str, Any]:
        """The fields the client sent, as service keyword arguments."""
        fields = {name: getattr(self, name) for name in self.model_fields_set}
        if isinstance(fields.get("recurrence"), Recurrence):
            fields["recurrence"] = fields["recurrence"].to_rule()
        return fields


class Out(BaseModel):
    # Every output field is always present, so the schema marks fields with defaults (like `kind`) required.
    model_config = ConfigDict(from_attributes=True, json_schema_serialization_defaults_required=True)


# Users.
class UserIn(In):
    name: str
    email: Optional[str] = None
    address: Optional[str] = None


class UserOut(Out):
    id: int
    name: str
    email: Optional[str] = None
    address: Optional[str] = None


# Recurrence (create only, tasks and events).
class Recurrence(In):
    frequency: Literal["daily", "weekly", "monthly", "yearly"] = "weekly"
    interval: int = 1
    end_date: Optional[date] = None
    max_occurrences: Optional[int] = None

    def to_rule(self) -> RecurrenceRule:
        return RecurrenceRule(self.frequency, self.interval, self.end_date, self.max_occurrences)


# Tasks.
class TaskCreate(In):
    title: str
    description: Optional[str] = None
    target_date: Optional[date] = None
    target_time: Optional[time] = None
    ddl_date: Optional[date] = None
    ddl_time: Optional[time] = None
    tags: Optional[List[str]] = None
    priority: Optional[int] = None
    recurrence: Optional[Recurrence] = None


class TaskUpdate(In):
    title: Optional[str] = None
    status: Optional[TaskStatus] = None
    description: Optional[str] = None
    target_date: Optional[date] = None
    target_time: Optional[time] = None
    ddl_date: Optional[date] = None
    ddl_time: Optional[time] = None
    tags: Optional[List[str]] = None
    priority: Optional[int] = None


class TaskOut(Out):
    kind: Literal["task"] = "task"
    id: int
    title: str
    description: Optional[str]
    status: str
    tags: List[str]
    priority: int
    target_date: Optional[date]
    target_time: Optional[time]
    ddl_date: Optional[date]
    ddl_time: Optional[time]
    completed_at: Optional[datetime]
    recurrence_id: Optional[int]


# Events.
class EventCreate(In):
    title: str
    description: Optional[str] = None
    begin_date: Optional[date] = None
    begin_time: Optional[time] = None
    end_date: Optional[date] = None
    end_time: Optional[time] = None
    tags: Optional[List[str]] = None
    location: Optional[str] = None
    link: Optional[str] = None
    recurrence: Optional[Recurrence] = None


class EventUpdate(In):
    title: Optional[str] = None
    status: Optional[EventStatus] = None
    description: Optional[str] = None
    begin_date: Optional[date] = None
    begin_time: Optional[time] = None
    end_date: Optional[date] = None
    end_time: Optional[time] = None
    tags: Optional[List[str]] = None
    location: Optional[str] = None
    link: Optional[str] = None


class EventOut(Out):
    kind: Literal["event"] = "event"
    id: int
    title: str
    description: Optional[str]
    status: str
    tags: List[str]
    begin_date: Optional[date]
    begin_time: Optional[time]
    end_date: Optional[date]
    end_time: Optional[time]
    location: Optional[str]
    link: Optional[str]
    recurrence_id: Optional[int]


# Reminders.
class ReminderCreate(In):
    title: str
    description: Optional[str] = None
    begin_date: Optional[date] = None
    begin_time: Optional[time] = None
    tags: Optional[List[str]] = None


class ReminderUpdate(In):
    title: Optional[str] = None
    status: Optional[ReminderStatus] = None
    description: Optional[str] = None
    begin_date: Optional[date] = None
    begin_time: Optional[time] = None
    tags: Optional[List[str]] = None


class ReminderOut(Out):
    kind: Literal["reminder"] = "reminder"
    id: int
    title: str
    description: Optional[str]
    status: str
    tags: List[str]
    begin_date: Optional[date]
    begin_time: Optional[time]


# Records.
class RecordCreate(In):
    title: str
    value: Decimal
    unit: str
    description: Optional[str] = None
    record_date: Optional[date] = None
    record_class: Optional[str] = None
    tags: Optional[List[str]] = None


class RecordUpdate(In):
    title: Optional[str] = None
    value: Optional[Decimal] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    record_date: Optional[date] = None
    record_class: Optional[str] = None
    tags: Optional[List[str]] = None


class RecordOut(Out):
    kind: Literal["record"] = "record"
    id: int
    title: str
    value: Number
    unit: str
    description: Optional[str]
    # Stored as the item's begin_date; the service and the API call it record_date.
    record_date: Optional[date] = Field(validation_alias="begin_date")
    record_class: str
    tags: List[str]


# Reports and tags.
AgendaEntry = Annotated[Union[TaskOut, EventOut], Field(discriminator="kind")]


class WeeklySummaryOut(Out):
    week_start: date
    week_end: date
    completed_count: int
    unfinished_count: int
    completed_tasks: List[TaskOut]
    unfinished_tasks: List[TaskOut]


class TagTotalOut(Out):
    tag: str
    unit: str
    total: Number
    count: int


class MonthlyOverviewOut(Out):
    month_start: date
    record_count: int
    totals_by_unit: dict[str, Number]
    tag_totals: List[TagTotalOut]


class TagCount(BaseModel):
    name: str
    count: int


class TagRename(In):
    new_name: str


class TagRenameOut(BaseModel):
    renamed: int
