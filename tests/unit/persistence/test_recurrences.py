"""Recurrence repository: store and read rules; the database enforces the frequency vocabulary."""

from datetime import date

import pytest

from procday.domain.errors import InvalidInputError
from procday.domain.recurrence import Recurrence, RecurrenceRule


def test_recurrence_repository_create_and_get(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        created = uow.recurrences.create(
            Recurrence(
                user_id=db_owner.id,
                rule=RecurrenceRule("monthly", interval=2, end_date=date(2026, 12, 31), max_occurrences=6),
            )
        )
        assert created.id is not None
        fetched = uow.recurrences.get(created.id)
        assert fetched == created
        assert (fetched.rule.frequency, fetched.rule.interval, fetched.rule.max_occurrences) == ("monthly", 2, 6)


def test_recurrence_repository_rejects_unknown_frequency(db_factory, db_owner):
    with pytest.raises(InvalidInputError):
        with db_factory.create_unit_of_work() as uow:
            uow.recurrences.create(Recurrence(user_id=db_owner.id, rule=RecurrenceRule("sometimes")))
    with db_factory.create_unit_of_work() as uow:
        valid = uow.recurrences.create(Recurrence(user_id=db_owner.id))
    assert valid.id is not None
