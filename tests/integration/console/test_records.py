from datetime import date, timedelta
from decimal import Decimal

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import RECORD
from procday.service.topics import TAGS


def test_record_creation_retries_bad_decimal_and_normalizes_tags(app_service, run_app):
    output = run_app(app_service, ["4", "1", "Lunch", "not money", "12.50", "USD", "", "", " Food, HOME, food ", "b", "q"])

    item = app_service.get(RECORD, 1)
    assert "Enter a finite number." in output
    assert item.value == Decimal("12.50")
    assert item.begin_date == date.today()
    assert item.record_class == "daily record"
    assert item.tags == ["food", "home"]


def test_record_range_filter_and_tag_filter(app_service, run_app):
    today = date.today()
    app_service.create(RECORD, title="Groceries", value=Decimal("20"), unit="USD", record_date=today, tags=["food"])
    app_service.create(RECORD, title="Bus pass", value=Decimal("5"), unit="USD", record_date=today, tags=["travel"])
    app_service.create(RECORD, title="Old groceries", value=Decimal("9"), unit="USD", record_date=today - timedelta(days=10), tags=["food"])

    output = run_app(app_service, ["4", "2", today.isoformat(), today.isoformat(), "food", "b", "q"])

    assert any("Groceries" in line for line in output)
    assert not any("Bus pass" in line or "Old groceries" in line for line in output)


def test_record_edit_and_delete_confirmation(app_service, run_app):
    item = app_service.create(RECORD, title="Snack", value=Decimal("3"), unit="USD", record_date=date.today(), description="Old", tags=["food"])
    keep = app_service.create(RECORD, title="Keep", value=Decimal("5"), unit="USD", record_date=date.today())
    output = run_app(app_service, ["4", "3", str(item.id), "Dinner", "25.75", "CAD", "", "meal", "New",
                                   "food, home", "b", "4", "4", str(keep.id), "n", "b", "4", "4", str(item.id), "y", "b", "q"])

    assert any(f"Updated record {item.id}." in line for line in output)
    assert any(f"Deleted record {item.id}." in line for line in output)
    assert [record.id for record in app_service.list(RECORD, start=date.today(), end=date.today())] == [keep.id]
    with pytest.raises(NotFoundError):
        app_service.get(RECORD, item.id)
    assert app_service.get(RECORD, keep.id).title == "Keep"


def test_tag_listing_and_rename_merges_existing_tags(app_service, run_app):
    first = app_service.create(RECORD, title="One", value=Decimal("1"), unit="USD", tags=["snack"])
    app_service.create(RECORD, title="Two", value=Decimal("2"), unit="USD", tags=["snack", "food"])
    output = run_app(app_service, ["4", "5", "b", "4", "6", "snack", "food", "y", "b", "4", "5", "b", "q"])

    assert any("snack: 2" in line for line in output)
    assert any("into existing tag 'food'? 2 items will move." in line for line in output)
    assert any("Renamed tag on 2 item(s)." in line for line in output)
    assert app_service.report(TAGS, kind=RECORD) == [("food", 2)]
    assert app_service.get(RECORD, first.id).tags == ["food"]


def test_reversed_record_range_reports_error_and_returns_to_menu(app_service, run_app):
    today = date.today()
    yesterday = today - timedelta(days=1)
    output = run_app(app_service, ["4", "2", today.isoformat(), yesterday.isoformat(), "", "q"])

    assert any("Error: end must not be before start" in line for line in output)
    assert output[-1] == "Goodbye."
