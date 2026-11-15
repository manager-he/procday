from datetime import date, time

import pytest

USER_ID = 1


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
