from datetime import date
from decimal import Decimal

from procday.domain.item import Event, Recorder, Task
from procday.domain.kinds import EVENT, RECORD, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.service.handlers import AgendaHandler, Handler, MonthlyOverviewHandler
from procday.service.requests import Action, RequestBuilder
from procday.service.service import Service
from procday.service.topics import AGENDA, MONTHLY_OVERVIEW

USER_ID = 1
START = date(2026, 3, 2)


class FakeListHandler(Handler):
    """Returns fixed items and records the requests and unit of work it was given."""

    def __init__(self, kind, items):
        self.topic = kind
        self.items = items
        self.calls = []

    def handle(self, request, uow):
        self.calls.append((request, uow))
        return self.items


def test_composite_runs_children_in_the_callers_unit_of_work_and_combines_results():
    tasks = FakeListHandler(TASK, [Task(title="t", id=2, target_date=START)])
    events = FakeListHandler(EVENT, [Event(title="e", id=1, begin_date=START)])
    agenda = AgendaHandler(children={TASK.name: tasks, EVENT.name: events})
    uow = object()

    request = RequestBuilder(AGENDA, Action.REPORT, USER_ID).set_start(START).set_end(START).build()
    result = agenda.handle(request, uow)

    assert [item.id for item in result] == [1, 2]
    for child in (tasks, events):
        (child_request, child_uow), = child.calls
        assert child_uow is uow
        assert child_request.action is Action.LIST
        assert dict(child_request.values) == {"start": START, "end": START}


def test_monthly_overview_is_built_from_the_record_list():
    records = FakeListHandler(RECORD, [Recorder(title="r", value=Decimal("2"), unit="USD")])
    overview = MonthlyOverviewHandler(children={RECORD.name: records})

    request = RequestBuilder(MONTHLY_OVERVIEW, Action.REPORT, USER_ID).set_year(2026).set_month(2).build()
    result = overview.handle(request, object())

    (child_request, _), = records.calls
    assert dict(child_request.values) == {"start": date(2026, 2, 1), "end": date(2026, 2, 28)}
    assert result.totals_by_unit == {"USD": Decimal("2")}


class CountingFactory:
    def __init__(self, factory):
        self.factory = factory
        self.opened = 0

    def create_unit_of_work(self, from_db=True):
        self.opened += 1
        return self.factory.create_unit_of_work(from_db)


def test_each_call_runs_in_one_unit_of_work(factory):
    counting = CountingFactory(factory)
    service = Service(counting)
    service.set_up_user("Tester")
    service.create(TASK, title="Gym", target_date=START, recurrence=RecurrenceRule("daily"))

    counting.opened = 0
    service.report(AGENDA, start=START, end=START.replace(day=8))
    assert counting.opened == 1
