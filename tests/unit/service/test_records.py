from datetime import date, time
from decimal import Decimal

import pytest

USER_ID = 1


def test_create_record_defaults_to_today_and_daily_class(service):
    record = service.create_record(USER_ID, "Lunch", Decimal("12.50"), "USD", tags=["Food", "food"])
    assert record.begin_date == date.today()
    assert record.record_class == "daily record"
    assert record.tags == ["food"]


def test_create_record_rejects_bad_value_and_unit(service):
    with pytest.raises(ValueError):
        service.create_record(USER_ID, "Lunch", 12.5, "USD")
    with pytest.raises(ValueError):
        service.create_record(USER_ID, "Lunch", Decimal("NaN"), "USD")
    with pytest.raises(ValueError):
        service.create_record(USER_ID, "Lunch", Decimal("1"), "  ")


def test_update_record_rejects_unknown_field(service):
    record = service.create_record(USER_ID, "Lunch", Decimal("12.50"), "USD")
    with pytest.raises(ValueError):
        service.update_record(record.id, begin_time=time(12, 0))


def test_list_records_by_range_and_tag(service):
    service.create_record(USER_ID, "Lunch", Decimal("12.50"), "USD", record_date=date(2026, 10, 15), tags=["food"])
    service.create_record(USER_ID, "Bus", Decimal("5"), "USD", record_date=date(2026, 10, 3), tags=["transport"])
    service.create_record(USER_ID, "Dinner", Decimal("30"), "USD", record_date=date(2026, 11, 2), tags=["food"])

    october = service.list_records(USER_ID, date(2026, 10, 1), date(2026, 10, 31))
    assert [record.title for record in october] == ["Bus", "Lunch"]

    food = service.list_records(USER_ID, date(2026, 10, 1), date(2026, 11, 30), tag="food")
    assert [record.title for record in food] == ["Lunch", "Dinner"]

    with pytest.raises(ValueError):
        service.list_records(USER_ID, date(2026, 11, 1), date(2026, 10, 1))


def test_list_tags_counts_and_rename(service):
    service.create_record(USER_ID, "Lunch", Decimal("1"), "USD", tags=["food"])
    service.create_record(USER_ID, "Dinner", Decimal("2"), "USD", tags=["food", "work"])
    service.create_record(USER_ID, "Bus", Decimal("3"), "USD", tags=["transport"])
    assert service.list_tags(USER_ID) == [("food", 2), ("transport", 1), ("work", 1)]

    assert service.rename_tag(USER_ID, "food", "meal") == 2
    assert service.list_tags(USER_ID) == [("meal", 2), ("transport", 1), ("work", 1)]


def test_list_records_filters_date_range_in_sql(service, sql_statements):
    service.list_records(USER_ID, date(2026, 10, 1), date(2026, 10, 31))
    item_queries = [statement for statement in sql_statements if "FROM item" in statement]
    assert len(item_queries) == 1
    where_clause = item_queries[0].split("WHERE", 1)[1]
    assert "item.begin_date BETWEEN" in where_clause
