"""Requests: what a caller asks the service to do, built step by step and checked before any handler runs.

RequestDirector  turns a call's keyword arguments into builder steps and rejects names the
                 (topic, action) pair does not accept.
RequestBuilder   holds one `set_*` step per name; each step normalizes and checks its own value, and
                 `build()` checks that the required parts are present.
Request          the finished, read-only request a handler receives.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping, Optional

from procday.domain.errors import InvalidInputError
from procday.domain.item import EVENT_STATUSES, RECORD_CLASS_DEFAULT, REMINDER_STATUSES, TASK_STATUSES
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK, ItemKind, Topic
from procday.domain.recurrence import RECURRENCE_FREQUENCIES, RecurrenceRule
from procday.service.topics import AGENDA, DAILY_AGENDA, MONTHLY_OVERVIEW, TAGS, UNITS, WEEKLY_SUMMARY

TAG_MAX_LENGTH = 30
# Longest date window for task, event, and agenda lists: listing creates the recurring occurrences in
# the window, so an unbounded window could write an unbounded number of rows.
MAX_WINDOW_DAYS = 366
_STATUSES = {TASK.name: TASK_STATUSES, EVENT.name: EVENT_STATUSES, REMINDER.name: REMINDER_STATUSES}

# List choices. Task order: by date and time, by priority, or most recently completed first.
TASK_LIST_BY = ("begin", "deadline")
TASK_ORDERS = ("date", "priority", "completion")
RECORD_ORDERS = ("date", "newest")
EVENT_MATCHES = ("starting", "spanning")
_ORDERS = {TASK.name: TASK_ORDERS, RECORD.name: RECORD_ORDERS}


class Action(Enum):
    GET = "get"
    LIST = "list"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    REPORT = "report"


@dataclass(frozen=True)
class RequestSpec:
    """The names one (topic, action) pair accepts, which it requires, and whether it targets one item."""

    allowed: frozenset[str] = frozenset()
    required: frozenset[str] = frozenset()
    needs_item: bool = False


def _spec(allowed: str = "", required: str = "", *, needs_item: bool = False) -> RequestSpec:
    needed = frozenset(required.split())
    return RequestSpec(frozenset(allowed.split()) | needed, needed, needs_item)


_TASK_FIELDS = "description target_date target_time ddl_date ddl_time tags priority"
_EVENT_FIELDS = "description begin_date begin_time end_date end_time tags location link"
_REMINDER_FIELDS = "description begin_date begin_time tags"
_RECORD_FIELDS = "description record_date record_class tags"


def _item_specs(kind: ItemKind, create: RequestSpec, update: str, list_filters: RequestSpec) -> dict:
    return {
        (kind.name, Action.GET): _spec(needs_item=True),
        (kind.name, Action.DELETE): _spec(needs_item=True),
        (kind.name, Action.CREATE): create,
        (kind.name, Action.UPDATE): _spec(update, needs_item=True),
        (kind.name, Action.LIST): list_filters,
    }


SPECS: dict[tuple[str, Action], RequestSpec] = {
    **_item_specs(
        TASK,
        _spec(f"{_TASK_FIELDS} recurrence", "title"),
        f"title status {_TASK_FIELDS}",
        _spec("start end days by include_undated include_past_unfinished order status"),
    ),
    **_item_specs(
        EVENT,
        _spec(f"{_EVENT_FIELDS} recurrence", "title"),
        f"title status {_EVENT_FIELDS}",
        _spec("start end match"),
    ),
    **_item_specs(REMINDER, _spec(_REMINDER_FIELDS, "title"), f"title status {_REMINDER_FIELDS}",
                  _spec("include_finished tag")),
    **_item_specs(RECORD, _spec(_RECORD_FIELDS, "title value unit"), f"title value unit {_RECORD_FIELDS}",
                  _spec("tag order", "start end")),
    (AGENDA.name, Action.REPORT): _spec(required="start end"),
    (DAILY_AGENDA.name, Action.REPORT): _spec(required="start end"),
    (WEEKLY_SUMMARY.name, Action.REPORT): _spec("reference_date"),
    (MONTHLY_OVERVIEW.name, Action.REPORT): _spec(required="year month"),
    (TAGS.name, Action.REPORT): _spec("kind"),
    (UNITS.name, Action.REPORT): _spec(),
    (TAGS.name, Action.UPDATE): _spec(required="old new"),
}


# Topics whose lists create recurring occurrences, so their date window is limited.
_MATERIALIZING = (TASK, EVENT, AGENDA, DAILY_AGENDA)


def spec_for(topic: Topic, action: Action) -> RequestSpec:
    try:
        return SPECS[(topic.name, action)]
    except KeyError:
        raise InvalidInputError(f"cannot {action.value} {topic.label}") from None


@dataclass(frozen=True)
class Request[T]:
    topic: Topic[T]
    action: Action
    user_id: int
    item_id: Optional[int] = None
    # Only the names the caller passed: on update a missing field is left unchanged, a None field is cleared.
    values: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    @property
    def target(self) -> int:
        """The item id; `build()` guarantees it for requests that target one item."""
        if self.item_id is None:
            raise InvalidInputError(f"{self.action.value} {self.topic.label} needs an id")
        return self.item_id


def _text(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidInputError(f"{name} must not be empty")
    return value


def _optional_text(name: str, value: Any) -> Optional[str]:
    if value is not None and not isinstance(value, str):
        raise InvalidInputError(f"{name} must be text")
    return value


def _date(name: str, value: Any, *, optional: bool = True) -> Optional[date]:
    """A calendar date; a datetime is rejected so a time of day cannot slip into a date field."""
    if value is None and optional:
        return None
    if not isinstance(value, date) or isinstance(value, datetime):
        raise InvalidInputError(f"{name} must be a date")
    return value


def _time(name: str, value: Any) -> Optional[time]:
    if value is not None and not isinstance(value, time):
        raise InvalidInputError(f"{name} must be a time")
    return value


def _whole(name: str, value: Any, minimum: int, maximum: Optional[int] = None) -> int:
    """A whole number in range; bool is rejected even though it is an int subclass."""
    if (not isinstance(value, int) or isinstance(value, bool) or value < minimum
            or (maximum is not None and value > maximum)):
        bounds = f"from {minimum} to {maximum}" if maximum is not None else f"of at least {minimum}"
        raise InvalidInputError(f"{name} must be a whole number {bounds}")
    return value


def _flag(name: str, value: Any) -> bool:
    if not isinstance(value, bool):
        raise InvalidInputError(f"{name} must be true or false")
    return value


def _choice(name: str, value: Any, choices: tuple) -> Any:
    if value not in choices:
        raise InvalidInputError(f"{name} must be one of: {', '.join(choices)}")
    return value


def normalize_tag(tag: str) -> str:
    """Trimmed and lowercased; tags longer than TAG_MAX_LENGTH are rejected."""
    if not isinstance(tag, str):
        raise InvalidInputError("tag must be text")
    name = tag.strip().lower()
    if len(name) > TAG_MAX_LENGTH:
        raise InvalidInputError(f"tag must be at most {TAG_MAX_LENGTH} characters")
    return name


def normalize_tags(tags: Optional[list[str]]) -> list[str]:
    """Normalized tags with blanks and duplicates dropped, in their original order."""
    if tags is not None and not isinstance(tags, (list, tuple)):
        raise InvalidInputError("tags must be a list of text")
    normalized: list[str] = []
    for tag in tags or []:
        name = normalize_tag(tag)
        if name and name not in normalized:
            normalized.append(name)
    return normalized


class RequestBuilder[T]:
    """Collects one request's parts; each `set_*` step records one value."""

    def __init__(self, topic: Topic[T], action: Action, user_id: int) -> None:
        self._topic = topic
        self._action = action
        self._user_id = user_id
        self._item_id: Optional[int] = None
        self._values: dict[str, Any] = {}

    def set_item(self, item_id: Optional[int]) -> "RequestBuilder[T]":
        if item_id is not None:
            _whole("id", item_id, 1)
        self._item_id = item_id
        return self

    # Item fields shared by several kinds.
    def set_title(self, title: str) -> "RequestBuilder[T]":
        return self._put("title", _text("title", title).strip())

    def set_description(self, description: Optional[str]) -> "RequestBuilder[T]":
        return self._put("description", _optional_text("description", description))

    def set_status(self, status: str) -> "RequestBuilder[T]":
        return self._put("status", _choice("status", status, _STATUSES.get(self._topic.name, ())))

    def set_tags(self, tags: Optional[list[str]]) -> "RequestBuilder[T]":
        return self._put("tags", normalize_tags(tags))

    def set_begin_date(self, begin_date: Optional[date]) -> "RequestBuilder[T]":
        return self._put("begin_date", _date("begin_date", begin_date))

    def set_begin_time(self, begin_time: Optional[time]) -> "RequestBuilder[T]":
        return self._put("begin_time", _time("begin_time", begin_time))

    def set_end_date(self, end_date: Optional[date]) -> "RequestBuilder[T]":
        return self._put("end_date", _date("end_date", end_date))

    def set_end_time(self, end_time: Optional[time]) -> "RequestBuilder[T]":
        return self._put("end_time", _time("end_time", end_time))

    def set_recurrence(self, rule: Optional[RecurrenceRule]) -> "RequestBuilder[T]":
        if rule is not None:
            if not isinstance(rule, RecurrenceRule):
                raise InvalidInputError("recurrence must be a RecurrenceRule")
            _choice("frequency", rule.frequency, RECURRENCE_FREQUENCIES)
            _whole("interval", rule.interval, 1)
            if rule.max_occurrences is not None:
                _whole("max_occurrences", rule.max_occurrences, 1)
            _date("end_date", rule.end_date)
        return self._put("recurrence", rule)

    # Task fields.
    def set_target_date(self, target_date: Optional[date]) -> "RequestBuilder[T]":
        return self._put("target_date", _date("target_date", target_date))

    def set_target_time(self, target_time: Optional[time]) -> "RequestBuilder[T]":
        return self._put("target_time", _time("target_time", target_time))

    def set_ddl_date(self, ddl_date: Optional[date]) -> "RequestBuilder[T]":
        return self._put("ddl_date", _date("ddl_date", ddl_date))

    def set_ddl_time(self, ddl_time: Optional[time]) -> "RequestBuilder[T]":
        return self._put("ddl_time", _time("ddl_time", ddl_time))

    def set_priority(self, priority: int) -> "RequestBuilder[T]":
        return self._put("priority", _whole("priority", priority, 1))

    # Event fields.
    def set_location(self, location: Optional[str]) -> "RequestBuilder[T]":
        return self._put("location", _optional_text("location", location))

    def set_link(self, link: Optional[str]) -> "RequestBuilder[T]":
        return self._put("link", _optional_text("link", link))

    # Record fields.
    def set_value(self, value: Decimal) -> "RequestBuilder[T]":
        if isinstance(value, int) and not isinstance(value, bool):
            value = Decimal(value)
        if not isinstance(value, Decimal) or not value.is_finite():
            raise InvalidInputError("value must be a finite number")
        return self._put("value", value)

    def set_unit(self, unit: str) -> "RequestBuilder[T]":
        return self._put("unit", _text("unit", unit).strip())

    def set_record_date(self, record_date: Optional[date]) -> "RequestBuilder[T]":
        return self._put("record_date", _date("record_date", record_date))

    def set_record_class(self, record_class: Optional[str]) -> "RequestBuilder[T]":
        _optional_text("record_class", record_class)
        return self._put("record_class", normalize_tag(record_class or "") or RECORD_CLASS_DEFAULT)

    # List filters and report parameters.
    def set_start(self, start: date) -> "RequestBuilder[T]":
        return self._put("start", _date("start", start, optional=False))

    def set_end(self, end: date) -> "RequestBuilder[T]":
        return self._put("end", _date("end", end, optional=False))

    def set_days(self, days: int) -> "RequestBuilder[T]":
        return self._put("days", _whole("days", days, 0, MAX_WINDOW_DAYS - 1))

    def set_by(self, by: str) -> "RequestBuilder[T]":
        return self._put("by", _choice("by", by, TASK_LIST_BY))

    def set_include_undated(self, include: bool) -> "RequestBuilder[T]":
        return self._put("include_undated", _flag("include_undated", include))

    def set_include_past_unfinished(self, include: bool) -> "RequestBuilder[T]":
        return self._put("include_past_unfinished", _flag("include_past_unfinished", include))

    def set_order(self, order: str) -> "RequestBuilder[T]":
        return self._put("order", _choice("order", order, _ORDERS.get(self._topic.name, ())))

    def set_match(self, match: str) -> "RequestBuilder[T]":
        return self._put("match", _choice("match", match, EVENT_MATCHES))

    def set_include_finished(self, include: bool) -> "RequestBuilder[T]":
        return self._put("include_finished", _flag("include_finished", include))

    def set_tag(self, tag: Optional[str]) -> "RequestBuilder[T]":
        _optional_text("tag", tag)
        return self._put("tag", (normalize_tag(tag) or None) if tag else None)

    def set_reference_date(self, reference_date: date) -> "RequestBuilder[T]":
        return self._put("reference_date", _date("reference_date", reference_date))

    def set_year(self, year: int) -> "RequestBuilder[T]":
        return self._put("year", _whole("year", year, 1, 9999))

    def set_month(self, month: int) -> "RequestBuilder[T]":
        return self._put("month", _whole("month", month, 1, 12))

    def set_kind(self, kind: Optional[ItemKind]) -> "RequestBuilder[T]":
        if kind is not None and not isinstance(kind, ItemKind):
            raise InvalidInputError("kind must be an item kind")
        return self._put("kind", kind)

    # Tag rename.
    def set_old(self, name: str) -> "RequestBuilder[T]":
        return self._put("old", normalize_tag(_text("tag name", name)))

    def set_new(self, name: str) -> "RequestBuilder[T]":
        return self._put("new", normalize_tag(_text("tag name", name)))

    def build(self) -> Request[T]:
        """Check that the request has every part its (topic, action) needs, then freeze it."""
        spec = spec_for(self._topic, self._action)
        what = f"{self._action.value} {self._topic.label}"
        if spec.needs_item and self._item_id is None:
            raise InvalidInputError(f"{what} needs an id")
        if not spec.needs_item and self._item_id is not None:
            raise InvalidInputError(f"{what} does not take an id")
        missing = spec.required - self._values.keys()
        if missing:
            raise InvalidInputError(f"{what} needs: {', '.join(sorted(missing))}")
        start, end = self._values.get("start"), self._values.get("end")
        if start is not None and end is not None and end < start:
            raise InvalidInputError("end must not be before start")
        if (start is not None and end is not None and self._topic in _MATERIALIZING
                and (end - start).days + 1 > MAX_WINDOW_DAYS):
            raise InvalidInputError(f"the date window must be at most {MAX_WINDOW_DAYS} days")
        return Request(self._topic, self._action, self._user_id, self._item_id, MappingProxyType(dict(self._values)))

    def _put(self, name: str, value: Any) -> "RequestBuilder[T]":
        self._values[name] = value
        return self


class RequestDirector:
    """Runs the builder steps for a call, accepting only the names its (topic, action) pair allows."""

    def build[T](
        self,
        topic: Topic[T],
        action: Action,
        *,
        user_id: int,
        item_id: Optional[int] = None,
        values: Optional[Mapping[str, Any]] = None,
    ) -> Request[T]:
        values = values or {}
        unknown = values.keys() - spec_for(topic, action).allowed
        if unknown:
            raise InvalidInputError(f"{action.value} {topic.label} does not accept: {', '.join(sorted(unknown))}")
        builder = RequestBuilder(topic, action, user_id).set_item(item_id)
        for name, value in values.items():
            getattr(builder, f"set_{name}")(value)
        return builder.build()
