"""Confirmation tokens (Confirm 01) as a security control: unguessable, single-use, short-lived, bound to
the service that issued them, never logged, and unable to run anything but the request they hold."""

import logging
import re

import pytest

from procday.domain.errors import ConfirmationRequired, ConflictError, NotFoundError
from procday.domain.kinds import TASK
from procday.service.confirmation import CONFIRMATION_LIFETIME
from procday.service.service import Service


def hold_delete(service, title="Gym"):
    task = service.create(TASK, title=title)
    with pytest.raises(ConfirmationRequired) as held:
        service.delete(TASK, task.id)
    return task, held.value.token


def test_tokens_are_long_random_and_url_safe(confirming_service):
    tokens = {hold_delete(confirming_service, f"t{n}")[1] for n in range(50)}
    assert len(tokens) == 50
    assert all(re.fullmatch(r"[A-Za-z0-9_-]{22,}", token) for token in tokens)  # 16 random bytes or more


def test_holding_a_request_changes_nothing(confirming_service):
    task, _ = hold_delete(confirming_service)
    assert confirming_service.get(TASK, task.id) == task


def test_a_token_runs_exactly_the_request_it_holds(confirming_service):
    gym, token = hold_delete(confirming_service, "Gym")
    other = confirming_service.create(TASK, title="Other")
    assert confirming_service.confirm(token).id == gym.id
    assert confirming_service.get(TASK, other.id) == other


def test_a_token_works_only_once(confirming_service):
    _, token = hold_delete(confirming_service)
    confirming_service.confirm(token)
    with pytest.raises(NotFoundError):
        confirming_service.confirm(token)


def test_a_token_expires_exactly_at_its_lifetime(confirming_service, clock):
    _, before = hold_delete(confirming_service, "a")
    _, at = hold_delete(confirming_service, "b")
    clock.advance(seconds=CONFIRMATION_LIFETIME.total_seconds() - 1)
    confirming_service.confirm(before)
    clock.advance(seconds=1)
    with pytest.raises(NotFoundError):
        confirming_service.confirm(at)


@pytest.mark.parametrize("token", ["", " ", "x" * 10_000, "../../etc", None, 123])
def test_made_up_tokens_are_not_found(confirming_service, token):
    hold_delete(confirming_service)
    with pytest.raises(NotFoundError):
        confirming_service.confirm(token)


def test_a_token_from_another_service_does_not_work(factory, clock, confirming_service):
    _, token = hold_delete(confirming_service)
    other = Service(factory, clock=clock, confirmations=True)
    with pytest.raises(NotFoundError):
        other.confirm(token)


def test_a_wrong_guess_does_not_use_up_the_real_token(confirming_service):
    task, token = hold_delete(confirming_service)
    with pytest.raises(NotFoundError):
        confirming_service.confirm(token[:-1] + ("A" if token[-1] != "A" else "B"))
    assert confirming_service.confirm(token).id == task.id


def test_confirming_after_the_item_is_gone_fails(confirming_service, factory, clock):
    task, token = hold_delete(confirming_service)
    Service(factory, clock=clock).delete(TASK, task.id)
    with pytest.raises(NotFoundError):
        confirming_service.confirm(token)


def test_a_token_never_deletes_an_item_the_user_was_not_asked_about(confirming_service, factory, clock):
    """The user is asked "Delete task 1 'Gym'?". Meanwhile another front end deletes Gym and creates a task,
    which SQLite gives the freed id 1. Saying yes must not delete the new task."""
    gym, token = hold_delete(confirming_service, "Gym")
    plain = Service(factory, clock=clock)
    plain.delete(TASK, gym.id)
    tax = plain.create(TASK, title="Tax return")
    with pytest.raises(NotFoundError):
        confirming_service.confirm(token)
    assert plain.get(TASK, tax.id).title == "Tax return"


def test_a_token_is_refused_when_its_item_changed_since_the_question(confirming_service, factory, clock):
    """The user was asked about 'Gym'; if the item became something else meanwhile, yes runs nothing."""
    gym, token = hold_delete(confirming_service, "Gym")
    Service(factory, clock=clock).update(TASK, gym.id, title="Tax return")
    with pytest.raises(ConflictError, match="changed since you were asked"):
        confirming_service.confirm(token)
    assert confirming_service.get(TASK, gym.id).title == "Tax return"


def test_a_series_edit_is_refused_when_the_series_grew_since_the_question(confirming_service, factory, clock):
    from datetime import date

    from procday.domain.recurrence import RecurrenceRule
    task = confirming_service.create(TASK, title="Gym", target_date=date(2026, 3, 2), recurrence=RecurrenceRule("daily"))
    with pytest.raises(ConfirmationRequired) as held:
        confirming_service.update(TASK, task.id, title="Swim")
    assert "all 1 tasks" in held.value.message
    Service(factory, clock=clock).list(TASK, start=date(2026, 3, 2), end=date(2026, 3, 5))
    with pytest.raises(ConflictError):
        confirming_service.confirm(held.value.token)
    assert confirming_service.get(TASK, task.id).title == "Gym"


def test_expired_requests_are_dropped_from_memory(confirming_service, clock):
    for n in range(20):
        hold_delete(confirming_service, f"t{n}")
    clock.advance(seconds=CONFIRMATION_LIFETIME.total_seconds() + 1)
    hold_delete(confirming_service, "fresh")
    assert len(confirming_service._confirmations._held) == 1


def test_tokens_never_reach_the_log(confirming_service, caplog):
    caplog.set_level(logging.DEBUG, logger="procday")
    _, token = hold_delete(confirming_service)
    confirming_service.confirm(token)
    assert token not in caplog.text
    assert "holding delete task" in caplog.text and "confirmed delete task" in caplog.text
