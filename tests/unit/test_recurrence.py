import pytest
from datetime import date

from procday.domain.recurrence import RecurrenceRule
from procday.service.recurrence import expand_dates, next_date_after


def test_weekly_occurrences_within_window():
    rule = RecurrenceRule(frequency="weekly")
    dates = expand_dates(rule, date(2026, 1, 1), date(2026, 1, 10), date(2026, 1, 25))
    assert dates == [date(2026, 1, 15), date(2026, 1, 22)]


def test_interval_skips_periods():
    rule = RecurrenceRule(frequency="daily", interval=3)
    dates = expand_dates(rule, date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 8))
    assert dates == [date(2026, 1, 1), date(2026, 1, 4), date(2026, 1, 7)]


def test_no_occurrence_before_anchor():
    rule = RecurrenceRule(frequency="daily")
    dates = expand_dates(rule, date(2026, 1, 5), date(2026, 1, 1), date(2026, 1, 6))
    assert dates == [date(2026, 1, 5), date(2026, 1, 6)]


def test_end_date_stops_expansion():
    rule = RecurrenceRule(frequency="daily", end_date=date(2026, 1, 3))
    dates = expand_dates(rule, date(2026, 1, 1), date(2026, 1, 1), date(2026, 12, 31))
    assert dates == [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]


def test_max_occurrences_counts_from_anchor():
    rule = RecurrenceRule(frequency="daily", max_occurrences=2)
    dates = expand_dates(rule, date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 31))
    assert dates == [date(2026, 1, 1), date(2026, 1, 2)]


def test_monthly_clamps_to_last_day_of_month():
    rule = RecurrenceRule(frequency="monthly")
    dates = expand_dates(rule, date(2026, 1, 31), date(2026, 1, 1), date(2026, 4, 30))
    assert dates == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_yearly_leap_day_clamps_in_non_leap_year():
    rule = RecurrenceRule(frequency="yearly")
    dates = expand_dates(rule, date(2024, 2, 29), date(2025, 1, 1), date(2025, 12, 31))
    assert dates == [date(2025, 2, 28)]


def test_next_date_after_skips_past_dates():
    rule = RecurrenceRule(frequency="weekly")
    assert next_date_after(rule, date(2026, 1, 1), date(2026, 1, 8)) == date(2026, 1, 15)
    assert next_date_after(RecurrenceRule(frequency="daily", max_occurrences=2), date(2026, 1, 1), date(2026, 1, 1)) == date(2026, 1, 2)
    assert next_date_after(RecurrenceRule(frequency="daily", max_occurrences=2), date(2026, 1, 1), date(2026, 1, 2)) is None


def test_rejects_invalid_rule():
    with pytest.raises(ValueError):
        expand_dates(RecurrenceRule(frequency="hourly"), date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 2))
    with pytest.raises(ValueError):
        expand_dates(RecurrenceRule(interval=0), date(2026, 1, 1), date(2026, 1, 1), date(2026, 1, 2))
