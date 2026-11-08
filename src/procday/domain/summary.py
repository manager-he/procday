from dataclasses import dataclass, field
from datetime import date
from typing import List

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
