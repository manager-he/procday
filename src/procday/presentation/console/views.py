from collections.abc import Iterable

from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.summary import RecorderOverview, WeeklySummary


def _table(headers: tuple[str, ...], rows: Iterable[tuple[object, ...]]) -> list[str]:
    values = [[str(value) for value in row] for row in rows]
    widths = [max(len(headers[index]), *(len(row[index]) for row in values)) for index in range(len(headers))]
    render = lambda row: "  ".join(value.ljust(widths[index]) for index, value in enumerate(row)).rstrip()
    return [render(headers), render(tuple("-" * width for width in widths)), *(render(row) for row in values)]


def tasks(items: list[Task]) -> list[str]:
    if not items:
        return ["No tasks found."]
    return _table(("ID", "State", "Pri", "Start", "Due", "Title", "Tags"), (
        (item.id, item.status, item.priority, _when(item.target_date, item.target_time),
         _when(item.ddl_date, item.ddl_time), item.title, ", ".join(item.tags)) for item in items
    ))


def events(items: list[Event]) -> list[str]:
    if not items:
        return ["No events found."]
    return _table(("ID", "Date", "Time", "State", "Title", "Location"), (
        (item.id, item.begin_date or "-", item.begin_time or "-", item.status, item.title, item.location or "-")
        for item in items
    ))


def reminders(items: list[Reminder]) -> list[str]:
    if not items:
        return ["No reminders found."]
    return _table(("ID", "State", "When", "Title", "Tags"), (
        (item.id, item.status, _when(item.begin_date, item.begin_time), item.title, ", ".join(item.tags))
        for item in items
    ))


def records(items: list[Recorder]) -> list[str]:
    if not items:
        return ["No records found."]
    return _table(("ID", "Date", "Value", "Unit", "Title", "Tags"), (
        (item.id, item.begin_date or "-", item.value, item.unit, item.title, ", ".join(item.tags))
        for item in items
    ))


def weekly_summary(summary: WeeklySummary) -> list[str]:
    return [f"Week: {summary.week_start} through {summary.week_end}",
            f"Completed ({summary.completed_count})", *tasks(summary.completed_tasks),
            f"Unfinished ({summary.unfinished_count})", *tasks(summary.unfinished_tasks)]


def recorder_overview(overview: RecorderOverview) -> list[str]:
    lines = [f"{overview.month_start:%Y-%m}: {overview.record_count} record(s)"]
    lines.extend(f"Total {unit}: {total}" for unit, total in sorted(overview.totals_by_unit.items()))
    if overview.tag_totals:
        lines.extend(["By tag:", *_table(("Tag", "Unit", "Total", "Count"),
                    ((item.tag or "(untagged)", item.unit, item.total, item.count) for item in overview.tag_totals))])
    return lines


def tag_list(tags: list[tuple[str, int]]) -> list[str]:
    return [f"{name}: {count}" for name, count in tags] or ["No tags found."]


def _when(day, at) -> str:
    if day is None:
        return "-"
    return f"{day} {at:%H:%M}" if at else str(day)
