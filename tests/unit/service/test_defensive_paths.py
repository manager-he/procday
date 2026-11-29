"""Guards behind the request director: a handler, request, or helper called directly with a request the
director would never build still refuses it with a domain error instead of misbehaving."""

from datetime import date
from decimal import Decimal

import pytest

from procday.domain.errors import ConflictError, InvalidInputError
from procday.domain.item import Recorder, Task
from procday.domain.kinds import EVENT, RECORD, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.service.assistant.catalog import to_json
from procday.service.handlers import TagHandler, UnitsHandler
from procday.service.handlers.reports import month_range
from procday.service.requests import Action, Request
from procday.service.timing import Timed
from procday.service.topics import TAGS, UNITS
from tests.known_issues import known_issue


def test_a_report_handler_refuses_every_action_but_report(factory):
    with factory.create_unit_of_work() as uow:
        with pytest.raises(InvalidInputError, match="cannot list units"):
            UnitsHandler().handle(Request(UNITS, Action.LIST, 1), uow)


def test_the_tag_handler_refuses_actions_it_has_not(factory):
    with factory.create_unit_of_work() as uow:
        with pytest.raises(InvalidInputError, match="cannot delete tags"):
            TagHandler().handle(Request(TAGS, Action.DELETE, 1), uow)


def test_a_request_without_an_id_has_no_target():
    with pytest.raises(InvalidInputError, match="needs an id"):
        Request(TASK, Action.GET, 1).target


@pytest.mark.parametrize("year, month", [(2026, 13), ("2026", 1), (None, 1)])
def test_month_range_rejects_impossible_months(year, month):
    with pytest.raises(InvalidInputError, match="invalid month"):
        month_range(year, month)


def test_timed_reads_through_and_prints_its_item():
    timed = Timed(Task("t", id=1), date(2026, 3, 2))
    assert timed.title == "t" and "Timed(Task(" in repr(timed)
    with pytest.raises(AttributeError):
        timed.no_such_field


@known_issue("Topics are handled as plain dataclasses")
def test_kinds_inside_results_become_their_label():
    assert to_json({"kind": RECORD, "list": [TASK, EVENT]}) == {"kind": "record", "list": ["task", "event"]}


def test_the_repository_refuses_an_id_already_taken(factory, service):
    task = service.create(TASK, title="first")
    with pytest.raises(ConflictError, match="already exists"):
        with factory.create_unit_of_work() as uow:
            uow.items.create(Task("second", user_id=1, id=task.id))


def test_the_repository_turns_a_bad_value_into_invalid_input(factory, service):
    with pytest.raises(InvalidInputError):
        with factory.create_unit_of_work() as uow:
            uow.items.create(Recorder("r", "not a number", "USD", user_id=1))  # type: ignore[arg-type]


def test_record_values_are_read_back_as_decimals(service):
    record = service.create(RECORD, title="r", value=7, unit="USD")
    assert service.get(RECORD, record.id).value == Decimal("7")


@known_issue("A recurring occurrence can lose its date")
@pytest.mark.parametrize("kind, field", [(TASK, "target_date"), (EVENT, "begin_date")])
def test_a_recurring_occurrence_keeps_its_date(service, kind, field):
    item = service.create(kind, title="daily", **{field: date(2026, 3, 2)}, recurrence=RecurrenceRule("daily"))
    with pytest.raises(InvalidInputError):
        service.update(kind, item.id, **{field: None})
