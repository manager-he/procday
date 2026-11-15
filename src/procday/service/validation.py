"""Input rules, constants, and normalization shared by the service modules."""

from datetime import date, time
from decimal import Decimal
from typing import Iterable, List, Optional

from procday.domain.errors import InvalidInputError

DEFAULT_PRIORITY = 4  # Lower number means higher priority.
TASK_STATUSES = ("todo", "completed")
EVENT_STATUSES = ("todo", "in progress", "completed", "missed")
RECURRENCE_FREQUENCIES = ("daily", "weekly", "monthly", "yearly")
TAG_MAX_LENGTH = 30
RECORD_CLASS_DEFAULT = "daily record"
REMINDER_EDITABLE_FIELDS = ("title", "description", "begin_date", "begin_time", "tags")
RECORD_EDITABLE_FIELDS = ("title", "value", "unit", "record_date", "description", "record_class", "tags")


def require_title(title: Optional[str]) -> None:
    if not title or not title.strip():
        raise InvalidInputError("title must not be empty")


def require_choice(name: str, value: str, choices: tuple) -> None:
    if value not in choices:
        raise InvalidInputError(f"{name} must be one of: {', '.join(choices)}")


def require_rule(frequency: str, interval: int) -> None:
    require_choice("frequency", frequency, RECURRENCE_FREQUENCIES)
    if interval < 1:
        raise InvalidInputError("interval must be at least 1")


def require_text(name: str, value: Optional[str]) -> None:
    if not value or not value.strip():
        raise InvalidInputError(f"{name} must not be empty")


def require_value(value: object) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvalidInputError("value must be a finite number")


def require_time_has_date(begin_date: Optional[date], begin_time: Optional[time]) -> None:
    if begin_time is not None and begin_date is None:
        raise InvalidInputError("begin_time requires begin_date")


def require_fields(fields: dict, allowed: tuple) -> None:
    unknown = set(fields) - set(allowed)
    if unknown:
        raise InvalidInputError(f"cannot update: {', '.join(sorted(unknown))}")


def normalize_tag(tag: str) -> str:
    name = tag.strip().lower()
    if len(name) > TAG_MAX_LENGTH:
        raise InvalidInputError(f"tag must be at most {TAG_MAX_LENGTH} characters")
    return name


def normalize_tags(tags: Optional[Iterable[str]]) -> List[str]:
    normalized: List[str] = []
    for tag in tags or []:
        name = normalize_tag(tag)
        if name and name not in normalized:
            normalized.append(name)
    return normalized


def normalize_record_class(record_class: Optional[str]) -> str:
    return normalize_tag(record_class or "") or RECORD_CLASS_DEFAULT
