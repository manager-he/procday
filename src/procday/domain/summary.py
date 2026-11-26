from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List

from procday.domain.item import Event, Task


@dataclass
class WeeklySummary:
    week_start: date
    week_end: date
    completed_tasks: List[Task] = field(default_factory=list)
    unfinished_tasks: List[Task] = field(default_factory=list)

    @property
    def completed_count(self) -> int:
        return len(self.completed_tasks)

    @property
    def unfinished_count(self) -> int:
        return len(self.unfinished_tasks)

    @property
    def completion_rate(self) -> float:
        """Completed share of the week's tasks, from 0 to 1 (0 for an empty week)."""
        total = self.completed_count + self.unfinished_count
        return self.completed_count / total if total else 0.0


@dataclass
class DayAgenda:
    """One day of a daily agenda: its tasks and the events running on it, by time."""

    day: date
    entries: List[Task | Event] = field(default_factory=list)


@dataclass
class TagTotal:
    tag: str
    unit: str
    total: Decimal
    count: int


@dataclass
class RecorderOverview:
    month_start: date
    record_count: int
    totals_by_unit: Dict[str, Decimal] = field(default_factory=dict)
    tag_totals: List[TagTotal] = field(default_factory=list)
