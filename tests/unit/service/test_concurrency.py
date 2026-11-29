"""Calls running at the same time, as the web app's thread pool runs them."""

import threading
from collections import Counter
from datetime import date

import pytest

from procday.domain.kinds import EVENT, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.persistence.factory import PersistenceFactory
from procday.service.handlers import series
from procday.service.service import Service

START, END = date(2026, 3, 2), date(2026, 3, 6)


@pytest.fixture
def file_service(tmp_path):
    """A service on a file database, so each thread gets its own connection as in production."""
    factory = PersistenceFactory()
    factory.config_db(f"sqlite:///{tmp_path / 'procday.db'}")
    service = Service(factory)
    service.set_up_user("Tester")
    return service


def run_together(monkeypatch, calls):
    """Run the calls on threads that try to all reach the insert step of materialization before any of
    them writes, the interleaving a busy server produces by chance. A service that runs one call at a
    time never lets them meet; the wait then times out and each call goes on alone."""
    barrier = threading.Barrier(len(calls), timeout=0.5)
    plan = series.occurrences_to_create

    def plan_then_wait(*args, **kwargs):
        missing = plan(*args, **kwargs)
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass
        return missing

    monkeypatch.setattr(series, "occurrences_to_create", plan_then_wait)
    errors = []

    def run(call):
        try:
            call()
        except Exception as error:  # Collected so a failure in a thread fails the test.
            errors.append(error)

    threads = [threading.Thread(target=run, args=(call,)) for call in calls]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    monkeypatch.setattr(series, "occurrences_to_create", plan)
    assert errors == []


@pytest.mark.parametrize("kind, date_field", [(TASK, "target_date"), (EVENT, "begin_date")])
def test_concurrent_lists_store_each_occurrence_once(file_service, monkeypatch, kind, date_field):
    file_service.create(kind, title="daily", **{date_field: START}, recurrence=RecurrenceRule("daily"))
    run_together(monkeypatch, [lambda: file_service.list(kind, start=START, end=END)] * 2)
    dates = Counter(getattr(item, date_field) for item in file_service.list(kind, start=START, end=END))
    assert set(dates.values()) == {1}


def test_sequential_lists_store_each_occurrence_once(file_service):
    file_service.create(TASK, title="daily", target_date=START, recurrence=RecurrenceRule("daily"))
    for _ in range(3):
        tasks = file_service.list(TASK, start=START, end=END)
    assert sorted(task.target_date for task in tasks) == [date(2026, 3, d) for d in range(2, 7)]


def test_concurrent_creates_all_commit(file_service):
    threads = [threading.Thread(target=file_service.create, args=(TASK,), kwargs={"title": f"t{n}"})
               for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(file_service.list(TASK, include_undated=True)) == 8
