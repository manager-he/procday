"""Hostile input at the service API: callers cannot set fields the service owns, reach items of another
kind or user, smuggle in values of the wrong type, or store unbounded or dangerous text."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from procday.domain.errors import InvalidInputError, NotFoundError
from procday.domain.item import Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.domain.user import User
from procday.service.topics import AGENDA, TAGS
from tests.known_issues import known_issue

REQUIRED = {TASK: {"title": "t"}, EVENT: {"title": "e"}, REMINDER: {"title": "r"},
            RECORD: {"title": "r", "value": Decimal("1"), "unit": "USD"}}
KINDS = list(REQUIRED)
# Fields the service owns: identity, ownership, series links, derived values, and the stored type.
OWNED_FIELDS = {"id": 99, "user_id": 2, "recurrence_id": 1, "completed_at": datetime(2026, 1, 1),
                "item_type": "task", "begin_date": date(2026, 1, 1)}


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("field", sorted(OWNED_FIELDS))
def test_create_rejects_fields_the_service_owns(service, kind, field):
    if field == "begin_date" and kind in (EVENT, REMINDER):
        pytest.skip("begin_date is a real field for events and reminders")
    with pytest.raises(InvalidInputError, match="does not accept"):
        service.create(kind, **REQUIRED[kind], **{field: OWNED_FIELDS[field]})


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("field", ["id", "user_id", "recurrence_id", "completed_at", "recurrence"])
def test_update_rejects_fields_the_service_owns(service, kind, field):
    item = service.create(kind, **REQUIRED[kind])
    with pytest.raises(InvalidInputError, match="does not accept"):
        service.update(kind, item.id, **{field: OWNED_FIELDS.get(field, RecurrenceRule())})
    assert service.get(kind, item.id) == item


@pytest.mark.parametrize("kind", [TASK, EVENT])
def test_status_cannot_be_set_on_create(service, kind):
    with pytest.raises(InvalidInputError):
        service.create(kind, **REQUIRED[kind], status="completed")


@pytest.mark.parametrize("kind, wrong", [(TASK, EVENT), (EVENT, REMINDER), (REMINDER, RECORD), (RECORD, TASK)])
def test_an_id_of_another_kind_is_not_found_for_every_action(service, kind, wrong):
    other = service.create(wrong, **REQUIRED[wrong])
    for call in (lambda: service.get(kind, other.id), lambda: service.delete(kind, other.id),
                 lambda: service.update(kind, other.id, title="hijacked")):
        with pytest.raises(NotFoundError):
            call()
    assert service.get(wrong, other.id) == other


@pytest.mark.parametrize("kind", KINDS)
def test_items_of_another_user_are_not_found_for_every_action(service, factory, kind):
    with factory.create_unit_of_work() as uow:
        stranger = uow.users.create(User(None, "stranger"))
        fields = dict(REQUIRED[kind])
        theirs = uow.items.create(kind.model(user_id=stranger.id, **fields))
    for call in (lambda: service.get(kind, theirs.id), lambda: service.delete(kind, theirs.id),
                 lambda: service.update(kind, theirs.id, title="hijacked")):
        with pytest.raises(NotFoundError):
            call()
    with factory.create_unit_of_work() as uow:
        assert uow.items.get(theirs.id, kind).title == fields["title"]


def test_another_users_tags_are_not_renamed_or_counted(service, factory):
    with factory.create_unit_of_work() as uow:
        stranger = uow.users.create(User(None, "stranger"))
        theirs = uow.items.create(Task("theirs", user_id=stranger.id, tags=["secret"]))
    assert service.report(TAGS) == []
    assert service.rename_tag("secret", "leaked") == 0
    with factory.create_unit_of_work() as uow:
        assert uow.items.get(theirs.id, TASK).tags == ["secret"]


def test_another_users_series_is_not_materialized_into_my_lists(service, factory):
    with factory.create_unit_of_work() as uow:
        stranger = uow.users.create(User(None, "stranger"))
    stranger_service = type(service)(factory)
    stranger_service._ctx.remember_user(stranger.id)
    stranger_service.create(TASK, title="theirs", target_date=date(2026, 3, 2), recurrence=RecurrenceRule("daily"))
    assert service.report(AGENDA, start=date(2026, 3, 2), end=date(2026, 3, 9)) == []


@pytest.mark.parametrize("field, value", [
    ("title", ["a", "list"]), ("title", {"$ne": ""}), ("title", b"bytes"), ("title", 42),
    ("description", 3.14), ("tags", "not-a-list"), ("tags", [1, 2]), ("tags", {"set"}),
    ("tags", [["nested"]]), ("priority", "1"), ("priority", 1.0), ("priority", True),
    ("target_date", "2026-03-02"), ("target_date", datetime(2026, 3, 2, 9)), ("target_time", "09:00"),
    ("recurrence", {"frequency": "daily"}),
])
def test_values_of_the_wrong_type_are_rejected_and_nothing_is_stored(service, field, value):
    with pytest.raises(InvalidInputError):
        service.create(TASK, title="t", **{field: value}) if field != "title" else service.create(TASK, title=value)
    assert service.list(TASK, include_undated=True) == []


@pytest.mark.parametrize("payload", [
    "'; DROP TABLE item; --", "<img src=x onerror=alert(1)>", "{0.__class__}", "%s%s%n", "${jndi:ldap://x}",
])
def test_hostile_text_is_stored_verbatim_and_never_interpreted(service, payload):
    task = service.create(TASK, title=payload, description=payload, tags=[payload[:30]])
    stored = service.get(TASK, task.id)
    assert (stored.title, stored.description, stored.tags) == (payload, payload, [payload[:30].strip().lower()])


@pytest.mark.parametrize("kind, field", [(TASK, "title"), (TASK, "description"), (EVENT, "location"),
                                         (EVENT, "link"), (RECORD, "unit")])
@known_issue("No length limits on text fields")
def test_text_fields_have_a_length_limit(service, kind, field):
    with pytest.raises(InvalidInputError):
        service.create(kind, **{**REQUIRED[kind], field: "x" * 100_000})


@known_issue("No length limits on text fields")
def test_an_item_has_a_limited_number_of_tags(service):
    with pytest.raises(InvalidInputError):
        service.create(TASK, title="t", tags=[f"tag{n}" for n in range(10_000)])


@pytest.mark.parametrize("link", ["https://example.com/meet", "http://localhost:8000", "mailto:team@example.com"])
def test_web_and_mail_links_are_accepted(service, link):
    assert service.create(EVENT, title="e", link=link).link == link


@known_issue("Event links accept any URL scheme")
@pytest.mark.parametrize("link", ["javascript:alert(document.cookie)", "JaVaScRiPt:alert(1)",
                                  "data:text/html,<script>alert(1)</script>", "vbscript:msgbox(1)"])
def test_script_links_are_rejected(service, link):
    with pytest.raises(InvalidInputError):
        service.create(EVENT, title="e", link=link)
