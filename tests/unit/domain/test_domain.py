"""Domain data: typed kind keys, error types, summary arithmetic, and dataclass defaults."""

from datetime import date

import pytest

from procday.database.dbmodel import Item as DBItem
from procday.domain.errors import ConfirmationRequired, InvalidInputError, ProcdayError
from procday.domain.item import (
    CANCELLED,
    EVENT_STATUSES,
    FINISHED_STATUSES,
    UNFINISHED_STATUSES,
    Event,
    Recorder,
    Reminder,
    Task,
)
from procday.domain.kinds import (
    ALL_KINDS,
    EVENT,
    RECORD,
    REMINDER,
    TASK,
    ItemKind,
    kind_of,
)
from procday.domain.summary import DayAgenda, WeeklySummary
from procday.service.topics import ALL_REPORTS
from tests.known_issues import known_issue


@pytest.mark.parametrize("item, kind", [
    (Task("t"), TASK), (Event("e"), EVENT), (Reminder("r"), REMINDER), (Recorder("r", 1, "u"), RECORD),
])
def test_kind_of_names_each_item_kind(item, kind):
    assert kind_of(item) is kind


@pytest.mark.parametrize("value", [object(), "task", None, {"title": "x"}])
def test_kind_of_rejects_anything_that_is_not_an_item(value):
    with pytest.raises(TypeError, match="Unsupported item type"):
        kind_of(value)


def test_kind_of_does_not_accept_subclasses():
    """Kinds are keyed by exact type, so a look-alike class cannot pose as a stored kind."""
    class FakeTask(Task):
        pass

    with pytest.raises(TypeError):
        kind_of(FakeTask("x"))


def test_kinds_are_compared_by_identity_not_by_name():
    impostor = ItemKind("task", "task", Task)
    assert impostor != TASK
    assert "task" in repr(TASK)


@known_issue("Topics are handled as plain dataclasses")
def test_topics_print_as_their_label():
    assert repr(TASK) == "ItemKind(task)"


def test_kind_and_report_names_are_unique_and_match_the_stored_item_types():
    names = [topic.name for topic in (*ALL_KINDS, *ALL_REPORTS)]
    assert len(names) == len(set(names))
    assert {kind.name for kind in ALL_KINDS} == set(DBItem.__table__.c.item_type.type.enums)


def test_status_vocabulary_is_consistent():
    assert set(FINISHED_STATUSES) | set(UNFINISHED_STATUSES) == set(EVENT_STATUSES)
    assert not set(FINISHED_STATUSES) & set(UNFINISHED_STATUSES)
    assert CANCELLED not in EVENT_STATUSES


def test_errors_carry_their_meaning():
    pending = ConfirmationRequired("token", "Delete?")
    assert isinstance(pending, ProcdayError) and (pending.token, pending.message, str(pending)) == ("token", "Delete?", "Delete?")
    assert issubclass(InvalidInputError, ValueError)


def test_weekly_summary_counts_and_rate():
    week = WeeklySummary(date(2026, 3, 2), date(2026, 3, 8), [Task("a"), Task("b"), Task("c")], [Task("d")])
    assert (week.completed_count, week.unfinished_count, week.completion_rate) == (3, 1, 0.75)


def test_an_empty_week_has_a_zero_completion_rate():
    assert WeeklySummary(date(2026, 3, 2), date(2026, 3, 8)).completion_rate == 0.0


def test_mutable_defaults_are_not_shared_between_instances():
    first, second = Task("a"), Task("b")
    first.tags.append("x")
    assert second.tags == []
    day_one, day_two = DayAgenda(date(2026, 3, 2)), DayAgenda(date(2026, 3, 3))
    day_one.entries.append(first)
    assert day_two.entries == []
