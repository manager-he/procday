
"""The item kinds a user keeps, and the vocabulary (statuses, defaults) that goes with them."""

from decimal import Decimal
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional, List

TASK_STATUSES = ("todo", "completed")
EVENT_STATUSES = ("todo", "in progress", "completed", "missed")
REMINDER_STATUSES = ("todo", "completed")
# Finished items need nothing more: done, or (events) missed. Every other status is unfinished.
FINISHED_STATUSES = ("completed", "missed")
UNFINISHED_STATUSES = ("todo", "in progress")
# A deleted occurrence of a recurring series is kept with this status so the series does not recreate it.
# It is not a status callers can set, and cancelled items are hidden from gets, lists, and reports.
CANCELLED = "cancelled"
DEFAULT_PRIORITY = 4  # Lower number means higher priority.
RECORD_CLASS_DEFAULT = "daily record"

@dataclass
class Event:
    title: str
    user_id: Optional[int] = None
    description: Optional[str] = ""
    status: str = "todo"
    tags: List = field(default_factory=list)
    begin_date: Optional[date] = None
    begin_time: Optional[time] = None
    end_date: Optional[date] = None
    end_time: Optional[time] = None
    location: Optional[str] = None
    link: Optional[str] = None
    recurrence_id: Optional[int] = None
    id: Optional[int] = None


@dataclass
class Task:
    title: str
    user_id: Optional[int] = None
    description: Optional[str] = ""
    status: str = "todo"
    tags: List = field(default_factory=list)
    priority: int = DEFAULT_PRIORITY
    target_date: Optional[date] = None
    target_time: Optional[time] = None
    ddl_date: Optional[date] = None
    ddl_time: Optional[time] = None
    completed_at: Optional[datetime] = None
    recurrence_id: Optional[int] = None
    id: Optional[int] = None


@dataclass
class Reminder:
    title: str
    user_id: Optional[int] = None
    description: Optional[str] = ""
    status: str = "todo"
    tags: List = field(default_factory=list)
    begin_date: Optional[date] = None
    begin_time: Optional[time] = None
    id: Optional[int] = None

@dataclass
class Recorder:
    title: str
    value: Decimal
    unit: str
    user_id: Optional[int] = None
    description: Optional[str] = ""
    begin_date: Optional[date] = None
    record_class: str = RECORD_CLASS_DEFAULT
    tags: List = field(default_factory=list)
    id: Optional[int] = None

