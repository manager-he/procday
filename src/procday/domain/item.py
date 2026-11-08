
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional, List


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
    priority: int = 4
    target_date: Optional[date] = None
    target_time: Optional[time] = None
    ddl_date: Optional[date] = None
    ddl_time: Optional[time] = None
    completed_at: Optional[datetime] = None
    recurrence_id: Optional[int] = None
    id: Optional[int] = None

