from datetime import date, timedelta
from decimal import Decimal

import pytest

from procday.domain.errors import InvalidInputError
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.kinds import ALL_KINDS, EVENT, RECORD, REMINDER, TASK
from procday.service.operations import OPERATIONS
from procday.service.requests import Action, RequestBuilder, RequestDirector
from procday.service.topics import AGENDA, MONTHLY_OVERVIEW, TAGS, WEEKLY_SUMMARY

USER_ID = 1
TODAY = date.today()


# Director and builder.

def test_every_accepted_name_has_a_builder_step():
    for operation in OPERATIONS:
        for name in operation.allowed:
            assert callable(getattr(RequestBuilder, f"set_{name}", None)), name


def test_director_rejects_names_the_topic_does_not_accept():
    director = RequestDirector()
    with pytest.raises(InvalidInputError, match="does not accept: priority"):
        director.build(EVENT, Action.CREATE, user_id=USER_ID, values={"title": "x", "priority": 1})
    with pytest.raises(InvalidInputError, match="does not accept: recurrence"):
        director.build(TASK, Action.UPDATE, user_id=USER_ID, item_id=1, values={"recurrence": None})
    with pytest.raises(InvalidInputError, match="does not accept: title"):
        director.build(TASK, Action.GET, user_id=USER_ID, item_id=1, values={"title": "x"})
    with pytest.raises(InvalidInputError, match="does not accept: days"):
        director.build(AGENDA, Action.REPORT, user_id=USER_ID, values={"days": 3})


def test_director_rejects_actions_a_topic_does_not_support():
    with pytest.raises(InvalidInputError, match="cannot report task"):
        RequestDirector().build(TASK, Action.REPORT, user_id=USER_ID)
    with pytest.raises(InvalidInputError, match="cannot delete agenda"):
        RequestDirector().build(AGENDA, Action.DELETE, user_id=USER_ID, item_id=1)


@pytest.mark.parametrize("field", ["id", "user_id", "recurrence_id", "completed_at"])
def test_update_rejects_identity_and_derived_fields(service, field):
    task = service.create(TASK, title="Mine")
    with pytest.raises(InvalidInputError):
        service.update(TASK, task.id, **{field: 99})


def test_update_cannot_overwrite_another_item(service):
    task = service.create(TASK, title="Task")
    event = service.create(EVENT, title="Event")
    with pytest.raises(InvalidInputError):
        service.update(TASK, task.id, id=event.id, title="Hijacked")
    assert service.get(EVENT, event.id).title == "Event"


def test_builder_requires_item_id_and_required_values():
    with pytest.raises(InvalidInputError, match="needs an id"):
        RequestBuilder(TASK, Action.UPDATE, USER_ID).build()
    with pytest.raises(InvalidInputError, match="does not take an id"):
        RequestBuilder(TASK, Action.LIST, USER_ID).set_item(3).build()
    with pytest.raises(InvalidInputError, match="needs: title"):
        RequestBuilder(TASK, Action.CREATE, USER_ID).build()
    with pytest.raises(InvalidInputError, match="needs: unit, value"):
        RequestBuilder(RECORD, Action.CREATE, USER_ID).set_title("x").build()
    with pytest.raises(InvalidInputError, match="needs: month, year"):
        RequestBuilder(MONTHLY_OVERVIEW, Action.REPORT, USER_ID).build()


def test_built_request_keeps_only_passed_names_and_is_read_only():
    request = RequestDirector().build(
        TASK, Action.UPDATE, user_id=USER_ID, item_id=3, values={"description": None, "tags": [" Work ", "work"]}
    )
    assert request.user_id == USER_ID
    assert dict(request.values) == {"description": None, "tags": ["work"]}
    with pytest.raises(TypeError):
        request.values["title"] = "x"


def test_builder_steps_normalize_values():
    request = RequestDirector().build(TAGS, Action.UPDATE, user_id=USER_ID, values={"old": " Food ", "new": "Meal"})
    assert dict(request.values) == {"old": "food", "new": "meal"}


# Typed results and update semantics through the service.

def test_each_kind_returns_its_own_type(service):
    created = {
        TASK: service.create(TASK, title="t"),
        EVENT: service.create(EVENT, title="e"),
        REMINDER: service.create(REMINDER, title="r"),
        RECORD: service.create(RECORD, title="c", value=Decimal("1"), unit="u"),
    }
    expected = {TASK: Task, EVENT: Event, REMINDER: Reminder, RECORD: Recorder}
    for kind in ALL_KINDS:
        assert type(service.get(kind, created[kind].id)) is expected[kind]


def test_update_keeps_omitted_fields_and_clears_fields_passed_as_none(service):
    task = service.create(TASK, title="t", description="keep", ddl_date=TODAY)
    updated = service.update(TASK, task.id, ddl_date=None)
    assert updated.description == "keep"
    assert updated.ddl_date is None


def test_tags_are_normalized_for_every_kind(service):
    task = service.create(TASK, title="t", tags=["Work", " work "])
    event = service.create(EVENT, title="e", tags=["Fun"])
    assert task.tags == ["work"]
    assert event.tags == ["fun"]


def test_list_tasks_rejects_days_with_a_window_and_unknown_choices(service):
    with pytest.raises(InvalidInputError):
        service.list(TASK, days=3, start=TODAY, end=TODAY)
    with pytest.raises(InvalidInputError):
        service.list(TASK, by="created")
    with pytest.raises(InvalidInputError):
        service.list(EVENT, match="nearby")


def test_list_tasks_by_start_window(service):
    inside = service.create(TASK, title="inside", target_date=TODAY + timedelta(days=3))
    service.create(TASK, title="outside", target_date=TODAY + timedelta(days=9))
    found = service.list(TASK, start=TODAY, end=TODAY + timedelta(days=5))
    assert [task.id for task in found] == [inside.id]


def test_report_rejects_item_kinds_and_bad_months(service):
    with pytest.raises(InvalidInputError):
        service.report(TASK)
    with pytest.raises(InvalidInputError, match="month must be a whole number from 1 to 12"):
        service.report(MONTHLY_OVERVIEW, year=2026, month=13)


def test_weekly_summary_defaults_to_this_week(service):
    done = service.create(TASK, title="done")
    service.update(TASK, done.id, status="completed")
    assert [task.id for task in service.report(WEEKLY_SUMMARY).completed_tasks] == [done.id]


def test_rename_tag_applies_to_every_kind(service):
    task = service.create(TASK, title="t", tags=["home"])
    record = service.create(RECORD, title="r", value=Decimal("1"), unit="u", tags=["home"])
    assert service.rename_tag("Home", "House") == 2
    assert service.get(TASK, task.id).tags == ["house"]
    assert service.get(RECORD, record.id).tags == ["house"]
    assert service.report(TAGS) == [("house", 2)]
    assert service.report(TAGS, kind=RECORD) == [("house", 1)]
    with pytest.raises(InvalidInputError):
        service.rename_tag(" ", "x")
