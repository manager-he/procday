from datetime import date, time
from decimal import Decimal

import pytest

from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service

USER_ID = 1


@pytest.fixture
def service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return Service(factory, from_db=True)


def test_reminder_without_date_can_be_finished_and_reopened(service):
    reminder = service.create_reminder(USER_ID, "Call mom")
    assert reminder.begin_date is None
    assert reminder.status == "todo"

    done = service.finish_reminder(reminder.id)
    assert done.status == "completed"
    assert service.list_reminders(USER_ID) == []
    assert [item.id for item in service.list_reminders(USER_ID, include_finished=True)] == [reminder.id]

    reopened = service.reopen_reminder(reminder.id)
    assert reopened.status == "todo"


def test_reminder_time_requires_date(service):
    with pytest.raises(ValueError):
        service.create_reminder(USER_ID, "Wash beddings", begin_time=time(18, 0))


def test_update_reminder_sets_date_and_time_but_rejects_status(service):
    reminder = service.create_reminder(USER_ID, "Wash beddings")
    updated = service.update_reminder(reminder.id, begin_date=date(2026, 11, 8), begin_time=time(18, 0))
    assert updated.begin_date == date(2026, 11, 8)
    assert updated.begin_time == time(18, 0)

    with pytest.raises(ValueError):
        service.update_reminder(reminder.id, status="completed")


def test_list_reminders_filters_by_normalized_tag(service):
    shopping = service.create_reminder(USER_ID, "Buy fruit", tags=["Shopping"])
    service.create_reminder(USER_ID, "Fix door", tags=["home"])
    found = service.list_reminders(USER_ID, tag="shopping")
    assert [item.id for item in found] == [shopping.id]


def test_reminders_do_not_appear_as_tasks(service):
    service.create_reminder(USER_ID, "Call mom", begin_date=date.today())
    assert service.list_tasks_starting(USER_ID, days=7) == []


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


def test_monthly_overview_totals_by_unit_and_tag(service):
    service.create_record(USER_ID, "Lunch", Decimal("12.50"), "USD", record_date=date(2026, 10, 15), tags=["food"])
    service.create_record(USER_ID, "Groceries", Decimal("6.00"), "USD", record_date=date(2026, 10, 20), tags=["food"])
    service.create_record(USER_ID, "Bus", Decimal("5.00"), "USD", record_date=date(2026, 10, 3), tags=["transport"])
    service.create_record(USER_ID, "Coffee", Decimal("3.00"), "EUR", record_date=date(2026, 10, 4), tags=["food"])
    service.create_record(USER_ID, "Dinner", Decimal("30.00"), "USD", record_date=date(2026, 11, 2), tags=["food"])

    overview = service.monthly_recorder_overview(USER_ID, 2026, 10)
    assert overview.month_start == date(2026, 10, 1)
    assert overview.record_count == 4
    assert overview.totals_by_unit == {"USD": Decimal("23.50"), "EUR": Decimal("3.00")}

    food_usd = next(entry for entry in overview.tag_totals if entry.tag == "food" and entry.unit == "USD")
    assert food_usd.total == Decimal("18.50")
    assert food_usd.count == 2
