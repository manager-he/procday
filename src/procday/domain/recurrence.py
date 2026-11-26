"""Recurrence data: a repetition rule and the stored series that uses it."""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

RECURRENCE_FREQUENCIES = ("daily", "weekly", "monthly", "yearly")


@dataclass(frozen=True)
class RecurrenceRule:
    """How often a series repeats: every `interval` periods of `frequency`, until `end_date` or
    `max_occurrences`. The service layer checks rules and computes their dates."""

    frequency: str = "weekly"
    interval: int = 1
    end_date: Optional[date] = None
    max_occurrences: Optional[int] = None


@dataclass
class Recurrence:
    """A stored series rule owned by a user; tasks and events link to it by id."""

    user_id: int
    rule: RecurrenceRule = field(default_factory=RecurrenceRule)
    # The date the series counts from: the first item's date, fixed when the series is created so
    # cancelling or moving an occurrence does not shift the others.
    anchor: Optional[date] = None
    id: Optional[int] = None
