"""Report and tag operations (Statistics 01-02, Recorder 02)."""

from typing import Annotated, Optional

from pydantic import Field

from procday.service.operations.base import (
    Fields,
    KindName,
    Operation,
    WindowEnd,
    WindowStart,
    day,
)
from procday.service.topics import (
    AGENDA,
    DAILY_AGENDA,
    MONTHLY_OVERVIEW,
    TAGS,
    UNITS,
    WEEKLY_SUMMARY,
)
from procday.service.vocabulary import Action


class Agenda(Fields):
    """Tasks and events dated between two days, in time order."""

    start: WindowStart
    end: WindowEnd


class DailyAgenda(Agenda):
    """A day-by-day agenda between two days; events appear on every day they run."""


class WeeklySummary(Fields):
    """Tasks completed and tasks still open in one week, Monday to Sunday."""

    reference_date: day("Any day of the week to summarize; default today.") = None


class MonthlyOverview(Fields):
    """Record totals for one month: count, total per unit, and totals per tag."""

    year: int
    month: Annotated[int, Field(description="Month, 1 to 12.")]


class TagCounts(Fields):
    """Tags in use as [tag, count] pairs, most used first; optionally for one item kind."""

    kind: Optional[KindName] = None


class UnitCounts(Fields):
    """Record units in use as [unit, count] pairs, most used first."""


class RenameTag(Fields):
    """Rename a tag on every item; returns how many items carried it. Renaming into an existing tag merges
    the two, and the user is asked to confirm a merge."""

    old: Annotated[str, Field(description="Current tag name.")]
    new: Annotated[str, Field(description="New tag name.")]


OPERATIONS = (
    Operation(AGENDA.name, AGENDA, Action.REPORT, Agenda),
    Operation(DAILY_AGENDA.name, DAILY_AGENDA, Action.REPORT, DailyAgenda),
    Operation(WEEKLY_SUMMARY.name, WEEKLY_SUMMARY, Action.REPORT, WeeklySummary),
    Operation(MONTHLY_OVERVIEW.name, MONTHLY_OVERVIEW, Action.REPORT, MonthlyOverview),
    Operation(TAGS.name, TAGS, Action.REPORT, TagCounts),
    Operation(UNITS.name, UNITS, Action.REPORT, UnitCounts),
    Operation("rename_tag", TAGS, Action.UPDATE, RenameTag),
)
