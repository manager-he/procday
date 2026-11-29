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

from procday.domain.assistant import AgentReply
from procday.domain.item import (
    DEFAULT_PRIORITY,
    EVENT_STATUSES,
    RECORD_CLASS_DEFAULT,
    REMINDER_STATUSES,
    TASK_STATUSES,
)
from procday.domain.recurrence import RECURRENCE_FREQUENCIES, RecurrenceRule

# Record values are exact decimals in the service and plain JSON numbers on the wire.
Number = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

# Choices come from the domain, so the contract cannot drift from it.
TaskStatus = Literal[*TASK_STATUSES]
EventStatus = Literal[*EVENT_STATUSES]
ReminderStatus = Literal[*REMINDER_STATUSES]
Frequency = Literal[*RECURRENCE_FREQUENCIES]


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


# Timing, read from items decorated by procday.service.timing.Timed. Days are counted from today:
# negative is past, 0 is today.
class StartDays(Out):
    days_to_start: Optional[int]


class EndDays(Out):
    days_to_end: Optional[int]


class Progress(Out):
    finished: bool  # completed or missed
    overdue: bool  # unfinished, and its end date (or else start date) is before today


# The service's today: frontends measure every "today" from it, never from the browser's clock.
class TodayOut(BaseModel):
    today: date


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
    frequency: Frequency = RecurrenceRule.frequency
    interval: int = RecurrenceRule.interval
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
    priority: Optional[int] = Field(default=DEFAULT_PRIORITY, description=f"1 is highest. Defaults to {DEFAULT_PRIORITY}.")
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


class TaskOut(StartDays, EndDays, Progress):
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


class EventOut(StartDays, EndDays, Progress):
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


class ReminderOut(StartDays, Progress):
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
    record_date: Optional[date] = Field(None, description="Defaults to the service's today.")
    record_class: Optional[str] = Field(default=RECORD_CLASS_DEFAULT)
    tags: Optional[List[str]] = None


class RecordUpdate(In):
    title: Optional[str] = None
    value: Optional[Decimal] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    record_date: Optional[date] = None
    record_class: Optional[str] = None
    tags: Optional[List[str]] = None


class RecordOut(StartDays):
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


# Any item, told apart by `kind`.
ItemOut = Annotated[Union[TaskOut, EventOut, ReminderOut, RecordOut], Field(discriminator="kind")]


# Reports and tags.
AgendaEntry = Annotated[Union[TaskOut, EventOut], Field(discriminator="kind")]


class DayAgendaOut(Out):
    day: date
    entries: List[AgendaEntry]


class WeeklySummaryOut(Out):
    week_start: date
    week_end: date
    completed_count: int
    unfinished_count: int
    completion_rate: float  # 0 to 1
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


class UnitCount(BaseModel):
    name: str
    count: int


class TagRename(In):
    new_name: str


class TagRenameOut(BaseModel):
    renamed: int


# Confirmation (Confirm 01). A sensitive call answers 428 with a question instead of running; the frontend
# asks the user and, on yes, posts the token to /api/confirmations. On no it does nothing.
class PendingConfirmationOut(Out):
    token: str
    question: str


class ConfirmationRequiredOut(BaseModel):
    detail: str  # the question, so a generic error display still reads well
    confirmation: PendingConfirmationOut


class ConfirmIn(In):
    token: str


# What the confirmed call returns: the item it updated or deleted, or a tag rename's count.
ConfirmedOut = Union[ItemOut, TagRenameOut]


# Assistant (Assistant 01-04).
class AssistantStatusOut(BaseModel):
    available: bool  # false when the server was started without a model


class AssistantMessageIn(In):
    message: str
    conversation_id: Optional[str] = Field(None, description="Leave out to start a new conversation.")


class AssistantAnswerIn(In):
    conversation_id: str
    token: str
    approve: bool


class AssistantActionOut(BaseModel):
    tool: str
    ok: bool
    error: Optional[str] = None


class AgentReplyOut(BaseModel):
    """The assistant's reply. When `pending` is set, nothing sensitive has run yet: ask the user its question
    and send the answer to /api/assistant/confirmations."""

    conversation_id: str
    text: str
    actions: List[AssistantActionOut]
    pending: Optional[PendingConfirmationOut]

    @classmethod
    def of(cls, reply: AgentReply) -> "AgentReplyOut":
        actions = [AssistantActionOut(tool=action.call.name, ok=action.result.ok, error=action.result.error)
                   for action in reply.actions]
        pending = PendingConfirmationOut.model_validate(reply.pending) if reply.pending else None
        return cls(conversation_id=reply.conversation_id, text=reply.text, actions=actions, pending=pending)
