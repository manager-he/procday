from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Dict, List

from procday.domain.item import Task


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
