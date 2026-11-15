"""Summaries: weekly task review and monthly recorder totals."""

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, List, Tuple

from procday.domain.item import Recorder, Task
from procday.domain.summary import RecorderOverview, TagTotal, WeeklySummary
from procday.service.context import ServiceContext, of_kind
from procday.service.records import RecordService


def build_weekly_summary(tasks: List[Task], reference_date: date) -> WeeklySummary:
    """Completed and unfinished tasks for the Monday-to-Sunday week containing the reference date."""
    week_start = reference_date - timedelta(days=reference_date.weekday())
    week_end = week_start + timedelta(days=6)
    completed = [
        task
        for task in tasks
        if task.status == "completed"
        and task.completed_at is not None
        and week_start <= task.completed_at.date() <= week_end
    ]
    unfinished = [
        task
        for task in tasks
        if task.status != "completed"
        and any(d is not None and week_start <= d <= week_end for d in (task.target_date, task.ddl_date))
    ]
    return WeeklySummary(week_start, week_end, completed, unfinished)


def build_recorder_overview(records: List[Recorder], month_start: date) -> RecorderOverview:
    """Record count, totals per unit, and per-tag totals for the given records."""
    totals_by_unit: Dict[str, Decimal] = {}
    by_tag: Dict[Tuple[str, str], Tuple[Decimal, int]] = {}
    for record in records:
        totals_by_unit[record.unit] = totals_by_unit.get(record.unit, Decimal("0")) + record.value
        for tag in record.tags or [""]:
            total, count = by_tag.get((tag, record.unit), (Decimal("0"), 0))
            by_tag[(tag, record.unit)] = (total + record.value, count + 1)
    tag_totals = [TagTotal(tag, unit, total, count) for (tag, unit), (total, count) in by_tag.items()]
    tag_totals.sort(key=lambda item: (-item.total, item.tag, item.unit))
    return RecorderOverview(month_start, len(records), totals_by_unit, tag_totals)


class SummaryService:
    def __init__(self, ctx: ServiceContext, records: RecordService) -> None:
        self._ctx = ctx
        self._records = records

    def weekly_summary(self, user_id: int, reference_date: date) -> WeeklySummary:
        with self._ctx.unit_of_work() as uow:
            tasks = of_kind(uow.items.list_by_user(user_id), Task)
        return build_weekly_summary(tasks, reference_date)

    def monthly_recorder_overview(self, user_id: int, year: int, month: int) -> RecorderOverview:
        """Record count, totals per unit, and per-tag totals for one calendar month."""
        month_start = date(year, month, 1)
        month_end = date(year, month, monthrange(year, month)[1])
        records = self._records.list_records(user_id, month_start, month_end)
        return build_recorder_overview(records, month_start)
