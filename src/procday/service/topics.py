"""Report topics: typed keys for `Service.report`, next to the item kinds in procday.domain.kinds."""

from dataclasses import dataclass
from typing import List, Tuple

from procday.domain.item import Event, Task
from procday.domain.kinds import Topic
from procday.domain.summary import DayAgenda, RecorderOverview, WeeklySummary


@dataclass(frozen=True, eq=False, repr=False)
class ReportKind[T](Topic[T]):
    """A read-only view across items; T is what `report` returns for it."""


AGENDA: ReportKind[List[Task | Event]] = ReportKind("agenda", "agenda")
DAILY_AGENDA: ReportKind[List[DayAgenda]] = ReportKind("daily_agenda", "daily agenda")
WEEKLY_SUMMARY: ReportKind[WeeklySummary] = ReportKind("weekly_summary", "weekly summary")
MONTHLY_OVERVIEW: ReportKind[RecorderOverview] = ReportKind("monthly_overview", "monthly overview")
TAGS: ReportKind[List[Tuple[str, int]]] = ReportKind("tags", "tags")
UNITS: ReportKind[List[Tuple[str, int]]] = ReportKind("units", "units")

ALL_REPORTS: tuple[ReportKind, ...] = (AGENDA, DAILY_AGENDA, WEEKLY_SUMMARY, MONTHLY_OVERVIEW, TAGS, UNITS)
