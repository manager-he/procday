from datetime import date
from decimal import Decimal

from procday.domain.item import Recorder, Task
from procday.presentation.console.views import records, tasks


def test_empty_and_populated_task_views_are_readable():
    assert tasks([]) == ["No tasks found."]
    rendered = tasks([Task(id=7, title="Plan", target_date=date(2026, 11, 15), priority=2)])
    assert rendered[0].startswith("ID")
    assert "Plan" in rendered[-1]
    assert "2026-11-15" in rendered[-1]


def test_record_view_formats_decimal_unit_and_tags():
    rendered = records([Recorder(id=3, title="Lunch", value=Decimal("12.50"), unit="USD", tags=["food"])])
    assert "12.50" in rendered[-1]
    assert "USD" in rendered[-1]
    assert "food" in rendered[-1]
