"""Storage hardening: hostile text is stored verbatim and never runs as SQL, filters match exactly, every
query is scoped to one user, and database rejections come back as domain errors."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import inspect

from procday.domain.errors import ConflictError, InvalidInputError, ProcdayError
from procday.domain.item import Event, Recorder, Reminder, Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.user import User
from procday.persistence.interface import ItemQuery
from tests.known_issues import known_issue

SQL_PAYLOADS = [
    "'; DROP TABLE item; --",
    "\" OR 1=1 --",
    "x') UNION SELECT name FROM sqlite_master --",
    "Robert'); DELETE FROM tag WHERE ('1'='1",
    "%",
    "_",
    "\\",
]
ODD_TEXT = ["Ünïcødé ✓ 漢字 🚀", "line\nbreak\ttab", "nul\x00byte", "‮RTL override", "<script>alert(1)</script>"]


def table_names(factory):
    return set(inspect(factory.engine).get_table_names())


@pytest.mark.parametrize("payload", SQL_PAYLOADS)
def test_sql_in_every_text_field_is_stored_verbatim(db_factory, db_owner, payload):
    tables = table_names(db_factory)
    tag = payload.lower()[:30]
    with db_factory.create_unit_of_work() as uow:
        event = uow.items.create(Event(payload, user_id=db_owner.id, description=payload, location=payload,
                                       link=payload, tags=[tag]))
        record = uow.items.create(Recorder(payload, Decimal("1"), payload, user_id=db_owner.id,
                                           record_class=payload, tags=[tag]))
    with db_factory.create_unit_of_work() as uow:
        stored = uow.items.get(event.id, EVENT)
        assert (stored.title, stored.description, stored.location, stored.link, stored.tags) == \
            (payload, payload, payload, payload, [tag])
        assert uow.items.get(record.id, RECORD).unit == payload
        assert uow.tags.counts(db_owner.id) == [(tag, 2)]
    assert table_names(db_factory) == tables


@pytest.mark.parametrize("payload", SQL_PAYLOADS)
def test_sql_in_a_tag_filter_or_rename_matches_nothing_else(db_factory, db_owner, payload):
    with db_factory.create_unit_of_work() as uow:
        kept = uow.items.create(Reminder("kept", user_id=db_owner.id, tags=["home"]))
        assert uow.items.find(ItemQuery(REMINDER, db_owner.id, tag=payload)) == []
        assert uow.tags.rename(db_owner.id, payload, "renamed") == 0
        assert uow.items.get(kept.id, REMINDER).tags == ["home"]


@pytest.mark.parametrize("wildcard", ["%", "_", "hom_", "h%"])
def test_tag_filters_are_exact_not_patterns(db_factory, db_owner, wildcard):
    with db_factory.create_unit_of_work() as uow:
        uow.items.create(Task("t", user_id=db_owner.id, tags=["home"]))
        assert uow.items.find(ItemQuery(TASK, db_owner.id, tag=wildcard)) == []


@pytest.mark.parametrize("text", ODD_TEXT)
def test_unusual_text_round_trips_unchanged(db_factory, db_owner, text):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(text, user_id=db_owner.id, description=text))
    with db_factory.create_unit_of_work() as uow:
        stored = uow.items.get(task.id, TASK)
        assert (stored.title, stored.description) == (text, text)


def test_queries_and_tag_reports_never_cross_users(db_factory):
    with db_factory.create_unit_of_work() as uow:
        alice = uow.users.create(User(None, "alice"))
        bob = uow.users.create(User(None, "bob"))
        uow.items.create(Task("bob's", user_id=bob.id, target_date=date(2026, 3, 2), tags=["private"]))
        uow.items.create(Recorder("bob's", Decimal("9"), "USD", user_id=bob.id, begin_date=date(2026, 3, 2)))
        for kind in (TASK, EVENT, REMINDER, RECORD):
            assert uow.items.find(ItemQuery(kind, alice.id)) == []
        assert uow.items.find(ItemQuery(TASK, alice.id, tag="private")) == []
        assert uow.tags.counts(alice.id) == []


def test_a_tag_belongs_to_its_user(db_factory):
    """Two users with the same tag name get two tags; renaming one leaves the other."""
    with db_factory.create_unit_of_work() as uow:
        alice = uow.users.create(User(None, "alice"))
        bob = uow.users.create(User(None, "bob"))
        uow.items.create(Task("a", user_id=alice.id, tags=["home"]))
        uow.items.create(Task("b", user_id=bob.id, tags=["home"]))
        assert uow.tags.rename(alice.id, "home", "house") == 1
        assert uow.tags.counts(bob.id) == [("home", 1)]


def test_repository_get_is_not_user_scoped_so_the_service_must_check(db_factory):
    """Documents the contract: get() trusts its caller; ItemHandler._load checks the owner."""
    with db_factory.create_unit_of_work() as uow:
        uow.users.create(User(None, "alice"))
        bob = uow.users.create(User(None, "bob"))
        task = uow.items.create(Task("bob's", user_id=bob.id))
        assert uow.items.get(task.id, TASK).user_id == bob.id


def test_an_item_cannot_be_created_without_an_owner(db_factory):
    with pytest.raises(InvalidInputError, match="user id"):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task("orphan"))


@known_issue("A confirmation can run on another item than the one it asked about")
def test_ids_of_deleted_items_are_not_reused(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        first = uow.items.create(Task("first", user_id=db_owner.id))
        uow.items.delete(first.id, TASK)
        second = uow.items.create(Task("second", user_id=db_owner.id))
    assert second.id != first.id


@known_issue("SQLite does not enforce foreign keys")
def test_an_item_cannot_point_at_a_missing_user(db_factory):
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task("orphan", user_id=999))


def test_duplicate_tags_at_the_repository_are_a_conflict(db_factory, db_owner):
    """The service drops duplicate tags first; the repository relies on the unique constraint."""
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task("dup", user_id=db_owner.id, tags=["a", "a"]))


@pytest.mark.parametrize("bad", [
    Task("bad status", status="deleted"),
    Task("bad date", target_date="2026-03-02"),
    Task(None),
])
def test_database_rejections_become_domain_errors(db_factory, db_owner, bad):
    bad.user_id = db_owner.id
    with pytest.raises(ProcdayError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(bad)


@known_issue("Out-of-range integers crash calls")
def test_an_id_beyond_the_database_range_is_invalid_input(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        with pytest.raises(InvalidInputError):
            uow.items.get(2**64, TASK)


@known_issue("Out-of-range integers crash calls")
def test_a_priority_beyond_the_database_range_is_invalid_input(db_factory, db_owner):
    with pytest.raises(InvalidInputError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task("huge", user_id=db_owner.id, priority=2**64))
