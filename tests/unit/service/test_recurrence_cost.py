"""The work a list does for recurring series must depend on the window, not on how far the window is from
the series anchor; otherwise one old series makes every list slow (denial of service).

Work is counted as calls to the rule's date step, so the tests do not depend on machine speed."""

from datetime import date, timedelta

import pytest

from procday.domain.kinds import TASK
from procday.domain.recurrence import RecurrenceRule
from procday.service.handlers import series
from tests.known_issues import known_issue

WINDOW = 10


@pytest.fixture
def steps(monkeypatch):
    """Counts how many rule dates the service computes."""
    counted = {"n": 0}
    step = series._nth_date

    def counting(*args):
        counted["n"] += 1
        return step(*args)

    monkeypatch.setattr(series, "_nth_date", counting)
    return counted


def list_window(service, start):
    return service.list(TASK, start=start, end=start + timedelta(days=WINDOW - 1))


def test_a_window_near_the_anchor_costs_about_the_window(service, steps):
    anchor = date(2026, 3, 2)
    service.create(TASK, title="daily", target_date=anchor, recurrence=RecurrenceRule("daily"))
    steps["n"] = 0
    assert len(list_window(service, anchor)) == WINDOW
    assert steps["n"] <= 2 * WINDOW


def test_a_series_that_ended_costs_nothing(service, steps):
    service.create(TASK, title="ended", target_date=date(2020, 1, 1),
                   recurrence=RecurrenceRule("daily", end_date=date(2020, 1, 31)))
    steps["n"] = 0
    list_window(service, date(2026, 3, 2))
    assert steps["n"] == 0


@known_issue("Listing far from a series anchor is slow")
@pytest.mark.parametrize("frequency", ["daily", "weekly"])
def test_a_window_far_from_the_anchor_costs_about_the_window(service, steps, frequency):
    service.create(TASK, title="ancient", target_date=date(1, 1, 1), recurrence=RecurrenceRule(frequency))
    steps["n"] = 0
    list_window(service, date(9000, 1, 1))
    assert steps["n"] <= 2 * WINDOW + 2
