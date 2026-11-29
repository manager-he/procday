"""Single-value checks and normalization done by the request builder's set_* steps."""

from datetime import date, datetime, time
from decimal import Decimal

import pytest

from procday.domain.errors import InvalidInputError
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.service.requests import (
    Action,
    RequestBuilder,
    RequestDirector,
    normalize_tag,
    normalize_tags,
)
from procday.service.topics import AGENDA, MONTHLY_OVERVIEW, TAGS, WEEKLY_SUMMARY

USER_ID = 1


def builder(kind=TASK, action=Action.CREATE):
    return RequestBuilder(kind, action, USER_ID)


def test_title_rejects_blank_and_missing():
    assert builder().set_title("Write").build().values["title"] == "Write"
    for title in ("  ", None):
        with pytest.raises(InvalidInputError):
            builder().set_title(title)


def test_status_is_checked_against_the_kinds_statuses():
    update = lambda kind: builder(kind, Action.UPDATE).set_item(1)
    assert update(EVENT).set_status("missed").build().values["status"] == "missed"
    with pytest.raises(InvalidInputError):
        update(TASK).set_status("missed")
    with pytest.raises(InvalidInputError):
        update(REMINDER).set_status("in progress")


def test_value_accepts_finite_decimal_only():
    builder(RECORD).set_value(Decimal("1.5"))
    for value in (1.5, Decimal("NaN")):
        with pytest.raises(InvalidInputError):
            builder(RECORD).set_value(value)


def test_unit_is_required_and_trimmed():
    assert builder(RECORD).set_unit(" USD ")._values["unit"] == "USD"
    with pytest.raises(InvalidInputError):
        builder(RECORD).set_unit("  ")


def test_recurrence_rule_is_checked():
    builder().set_recurrence(RecurrenceRule("monthly", interval=2, max_occurrences=3))
    for rule in (
        {"frequency": "daily"},
        RecurrenceRule("hourly"),
        RecurrenceRule(interval=0),
        RecurrenceRule(max_occurrences=0),
    ):
        with pytest.raises(InvalidInputError):
            builder().set_recurrence(rule)


def test_list_choices_and_days_are_checked():
    listing = lambda kind=TASK: builder(kind, Action.LIST)
    listing().set_by("deadline").set_order("priority").set_days(0)
    listing(EVENT).set_match("spanning")
    for step in (
        lambda: listing().set_by("created"),
        lambda: listing().set_order("title"),
        lambda: listing().set_days(-1),
        lambda: listing(EVENT).set_match("nearby"),
    ):
        with pytest.raises(InvalidInputError):
            step()


def test_normalize_tag_strips_lowercases_and_limits_length():
    assert normalize_tag("  Food ") == "food"
    with pytest.raises(InvalidInputError):
        normalize_tag("a" * 31)


def test_normalize_tags_drops_blanks_and_duplicates():
    assert normalize_tags([" Food ", "food", "", "Work"]) == ["food", "work"]
    assert normalize_tags(None) == []


def test_record_class_defaults_when_blank():
    for blank in (None, "  "):
        assert builder(RECORD).set_record_class(blank)._values["record_class"] == "daily record"
    assert builder(RECORD).set_record_class("Work")._values["record_class"] == "work"


def test_reminder_time_requires_date_is_checked_on_the_whole_item(service):
    with pytest.raises(InvalidInputError):
        service.create(REMINDER, title="Wash", begin_time=time(18, 0))
    reminder = service.create(REMINDER, title="Wash", begin_date=date(2026, 3, 2), begin_time=time(18, 0))
    with pytest.raises(InvalidInputError):
        service.update(REMINDER, reminder.id, begin_date=None)


# Typed values: each set_* step rejects a value of the wrong type with InvalidInputError.

DAY = date(2026, 3, 2)
DATE_FIELDS = [
    (TASK, "target_date"), (TASK, "ddl_date"), (EVENT, "begin_date"), (EVENT, "end_date"),
    (REMINDER, "begin_date"), (RECORD, "record_date"),
]
TIME_FIELDS = [(TASK, "target_time"), (TASK, "ddl_time"), (EVENT, "begin_time"), (EVENT, "end_time"),
               (REMINDER, "begin_time")]


def step(kind, name, action=Action.CREATE):
    return getattr(builder(kind, action), f"set_{name}")


@pytest.mark.parametrize("kind, name", DATE_FIELDS)
def test_date_fields_accept_a_date_or_none(kind, name):
    assert step(kind, name)(DAY)._values[name] == DAY
    assert step(kind, name)(None)._values[name] is None


@pytest.mark.parametrize("kind, name", DATE_FIELDS)
@pytest.mark.parametrize("bad", ["2026-03-02", datetime(2026, 3, 2, 9, 0), 20260302, time(9, 0)])
def test_date_fields_reject_other_types(kind, name, bad):
    with pytest.raises(InvalidInputError, match=f"{name} must be a date"):
        step(kind, name)(bad)


@pytest.mark.parametrize("kind, name", TIME_FIELDS)
def test_time_fields_accept_a_time_or_none(kind, name):
    assert step(kind, name)(time(9, 30))._values[name] == time(9, 30)
    assert step(kind, name)(None)._values[name] is None


@pytest.mark.parametrize("kind, name", TIME_FIELDS)
@pytest.mark.parametrize("bad", ["09:30", 930, DAY, datetime(2026, 3, 2, 9, 30)])
def test_time_fields_reject_other_types(kind, name, bad):
    with pytest.raises(InvalidInputError, match=f"{name} must be a time"):
        step(kind, name)(bad)


@pytest.mark.parametrize("kind, name, text", [(TASK, "description", "x"), (EVENT, "location", "x"),
                                             (EVENT, "link", "https://x.example")])
def test_optional_text_fields_accept_text_or_none_only(kind, name, text):
    assert step(kind, name)(text)._values[name] == text
    assert step(kind, name)(None)._values[name] is None
    for bad in (1, ["x"], b"x"):
        with pytest.raises(InvalidInputError, match=f"{name} must be text"):
            step(kind, name)(bad)


def test_priority_is_a_whole_number_of_at_least_one():
    assert builder().set_priority(1)._values["priority"] == 1
    for bad in (0, -1, 1.5, "1", True, None):
        with pytest.raises(InvalidInputError, match="priority"):
            builder().set_priority(bad)


def test_days_rejects_bool_and_non_int():
    for bad in (True, 1.0, "3", None):
        with pytest.raises(InvalidInputError, match="days"):
            builder(TASK, Action.LIST).set_days(bad)


@pytest.mark.parametrize("name", ["include_undated", "include_finished"])
def test_flags_accept_bool_only(name):
    kind = TASK if name == "include_undated" else REMINDER
    assert step(kind, name, Action.LIST)(False)._values[name] is False
    for bad in (1, 0, "yes", None):
        with pytest.raises(InvalidInputError, match=f"{name} must be true or false"):
            step(kind, name, Action.LIST)(bad)


def test_tags_must_be_a_list_of_text():
    assert builder().set_tags(("Work",))._values["tags"] == ["work"]
    for bad in ("work", {"work"}, ["work", 3], [None]):
        with pytest.raises(InvalidInputError, match="tag"):
            builder().set_tags(bad)


def test_tag_filter_and_record_class_must_be_text():
    with pytest.raises(InvalidInputError, match="tag must be text"):
        builder(REMINDER, Action.LIST).set_tag(5)
    with pytest.raises(InvalidInputError, match="record_class must be text"):
        builder(RECORD).set_record_class(5)


def test_item_id_must_be_a_positive_whole_number():
    assert builder(TASK, Action.GET).set_item(3).build().item_id == 3
    for bad in (0, -1, "3", 3.0, True):
        with pytest.raises(InvalidInputError, match="id"):
            builder(TASK, Action.GET).set_item(bad)


def test_window_bounds_are_required_dates():
    for name in ("start", "end"):
        for bad in (None, "2026-03-02", datetime(2026, 3, 2)):
            with pytest.raises(InvalidInputError, match=f"{name} must be a date"):
                step(RECORD, name, Action.LIST)(bad)


@pytest.mark.parametrize("topic, action", [(TASK, Action.LIST), (EVENT, Action.LIST), (RECORD, Action.LIST),
                                           (AGENDA, Action.REPORT)])
def test_window_end_must_not_be_before_start(topic, action):
    build = lambda start, end: RequestDirector().build(topic, action, user_id=USER_ID,
                                                       values={"start": start, "end": end})
    assert build(DAY, DAY).values["end"] == DAY
    with pytest.raises(InvalidInputError, match="end must not be before start"):
        build(DAY, date(2026, 3, 1))


def test_monthly_overview_year_and_month_are_checked():
    report = lambda year, month: RequestDirector().build(
        MONTHLY_OVERVIEW, Action.REPORT, user_id=USER_ID, values={"year": year, "month": month})
    report(2026, 12)
    for year, month in ((2026, 0), (2026, 13), (2026, "3"), (0, 1), (10000, 1), ("2026", 3), (2026, True)):
        with pytest.raises(InvalidInputError):
            report(year, month)


def test_weekly_summary_reference_date_is_a_date_or_none():
    builder(WEEKLY_SUMMARY, Action.REPORT).set_reference_date(None)
    with pytest.raises(InvalidInputError, match="reference_date must be a date"):
        builder(WEEKLY_SUMMARY, Action.REPORT).set_reference_date("2026-03-02")


def test_tag_report_kind_is_an_item_kind():
    builder(TAGS, Action.REPORT).set_kind(RECORD)
    for bad in ("task", AGENDA):
        with pytest.raises(InvalidInputError, match="kind must be an item kind"):
            builder(TAGS, Action.REPORT).set_kind(bad)


def test_recurrence_end_date_and_counts_are_typed():
    for rule in (RecurrenceRule(end_date="2026-12-31"), RecurrenceRule(interval=True),
                 RecurrenceRule(interval=1.5), RecurrenceRule(max_occurrences="3")):
        with pytest.raises(InvalidInputError):
            builder().set_recurrence(rule)


def test_bad_values_through_the_service_raise_invalid_input_and_store_nothing(service):
    with pytest.raises(InvalidInputError):
        service.create(TASK, title="t", target_date="tomorrow")
    with pytest.raises(InvalidInputError):
        service.create(EVENT, title="e", begin_date=DAY, begin_time="09:00")
    assert service.list(TASK, include_undated=True, start=DAY, end=DAY) == []


# Rules across fields, checked on the whole item so updates are covered too.

def test_times_require_their_dates(service):
    for kind, fields in (
        (TASK, {"target_time": time(9, 0)}),
        (TASK, {"ddl_time": time(9, 0)}),
        (EVENT, {"begin_time": time(9, 0)}),
        (EVENT, {"end_time": time(9, 0)}),
    ):
        with pytest.raises(InvalidInputError, match="_time requires"):
            service.create(kind, title="x", **fields)


def test_clearing_a_date_with_a_time_left_is_rejected(service):
    task = service.create(TASK, title="t", ddl_date=DAY, ddl_time=time(17, 0))
    with pytest.raises(InvalidInputError, match="ddl_time requires ddl_date"):
        service.update(TASK, task.id, ddl_date=None)
    assert service.get(TASK, task.id).ddl_date == DAY


def test_event_end_must_not_be_before_begin(service):
    service.create(EVENT, title="same day", begin_date=DAY, begin_time=time(9, 0), end_date=DAY, end_time=time(9, 0))
    service.create(EVENT, title="next day", begin_date=DAY, begin_time=time(22, 0),
                   end_date=date(2026, 3, 3), end_time=time(1, 0))
    with pytest.raises(InvalidInputError, match="end must not be before begin"):
        service.create(EVENT, title="x", begin_date=DAY, end_date=date(2026, 3, 1))
    with pytest.raises(InvalidInputError, match="end must not be before begin"):
        service.create(EVENT, title="x", begin_date=DAY, begin_time=time(10, 0), end_date=DAY, end_time=time(9, 0))


def test_event_update_is_checked_against_stored_dates(service):
    event = service.create(EVENT, title="e", begin_date=DAY, end_date=date(2026, 3, 4))
    with pytest.raises(InvalidInputError, match="end must not be before begin"):
        service.update(EVENT, event.id, begin_date=date(2026, 3, 5))
    assert service.get(EVENT, event.id).begin_date == DAY


def test_task_deadline_must_not_be_before_target(service):
    service.create(TASK, title="ok", target_date=DAY, ddl_date=DAY)
    service.create(TASK, title="deadline only", ddl_date=DAY)
    with pytest.raises(InvalidInputError, match="deadline must not be before target date"):
        service.create(TASK, title="x", target_date=DAY, ddl_date=date(2026, 3, 1))
    with pytest.raises(InvalidInputError, match="deadline must not be before target date"):
        service.create(TASK, title="x", target_date=DAY, target_time=time(12, 0), ddl_date=DAY, ddl_time=time(11, 0))
