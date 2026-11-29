from datetime import date, time
from decimal import Decimal

import pytest

from procday.domain.kinds import RECORD
from procday.service.topics import TAGS

USER_ID = 1


def test_create_record_defaults_to_today_and_daily_class(service):
    record = service.create(RECORD, title="Lunch", value=Decimal("12.50"), unit="USD", tags=["Food", "food"])
    assert record.begin_date == date.today()
    assert record.record_class == "daily record"
    assert record.tags == ["food"]


def test_create_record_rejects_bad_value_and_unit(service):
    with pytest.raises(ValueError):
        service.create(RECORD, title="Lunch", value=12.5, unit="USD")
    with pytest.raises(ValueError):
        service.create(RECORD, title="Lunch", value=Decimal("NaN"), unit="USD")
    with pytest.raises(ValueError):
        service.create(RECORD, title="Lunch", value=Decimal("1"), unit="  ")


def test_update_record_rejects_unknown_field(service):
    record = service.create(RECORD, title="Lunch", value=Decimal("12.50"), unit="USD")
    with pytest.raises(ValueError):
        service.update(RECORD, record.id, begin_time=time(12, 0))


def test_list_records_by_range_and_tag(service):
    service.create(RECORD, title="Lunch", value=Decimal("12.50"), unit="USD", record_date=date(2026, 10, 15), tags=["food"])
    service.create(RECORD, title="Bus", value=Decimal("5"), unit="USD", record_date=date(2026, 10, 3), tags=["transport"])
    service.create(RECORD, title="Dinner", value=Decimal("30"), unit="USD", record_date=date(2026, 11, 2), tags=["food"])

    october = service.list(RECORD, start=date(2026, 10, 1), end=date(2026, 10, 31))
    assert [record.title for record in october] == ["Bus", "Lunch"]

    food = service.list(RECORD, start=date(2026, 10, 1), end=date(2026, 11, 30), tag="food")
    assert [record.title for record in food] == ["Lunch", "Dinner"]

    with pytest.raises(ValueError):
        service.list(RECORD, start=date(2026, 11, 1), end=date(2026, 10, 1))


def test_list_tags_counts_and_rename(service):
    service.create(RECORD, title="Lunch", value=Decimal("1"), unit="USD", tags=["food"])
    service.create(RECORD, title="Dinner", value=Decimal("2"), unit="USD", tags=["food", "work"])
    service.create(RECORD, title="Bus", value=Decimal("3"), unit="USD", tags=["transport"])
    assert service.report(TAGS, kind=RECORD) == [("food", 2), ("transport", 1), ("work", 1)]

    assert service.rename_tag("food", "meal") == 2
    assert service.report(TAGS, kind=RECORD) == [("meal", 2), ("transport", 1), ("work", 1)]


def test_list_records_filters_date_range_in_sql(service, sql_statements):
    service.list(RECORD, start=date(2026, 10, 1), end=date(2026, 10, 31))
    item_queries = [statement for statement in sql_statements if "FROM item" in statement]
    assert len(item_queries) == 1
    where_clause = item_queries[0].split("WHERE", 1)[1]
    assert "item.begin_date BETWEEN" in where_clause
