from datetime import date, time

import pytest

from procday.domain.kinds import REMINDER, TASK

USER_ID = 1


def test_reminder_without_date_can_be_finished_and_reopened(service):
    reminder = service.create(REMINDER, title="Call mom")
    assert reminder.begin_date is None
    assert reminder.status == "todo"

    done = service.update(REMINDER, reminder.id, status="completed")
    assert done.status == "completed"
    assert service.list(REMINDER) == []
    assert [item.id for item in service.list(REMINDER, include_finished=True)] == [reminder.id]

    reopened = service.update(REMINDER, reminder.id, status="todo")
    assert reopened.status == "todo"


def test_reminder_time_requires_date(service):
    with pytest.raises(ValueError):
        service.create(REMINDER, title="Wash beddings", begin_time=time(18, 0))


def test_update_reminder_sets_date_and_time_but_rejects_unknown_status(service):
    reminder = service.create(REMINDER, title="Wash beddings")
    updated = service.update(REMINDER, reminder.id, begin_date=date(2026, 11, 8), begin_time=time(18, 0))
    assert updated.begin_date == date(2026, 11, 8)
    assert updated.begin_time == time(18, 0)

    with pytest.raises(ValueError):
        service.update(REMINDER, reminder.id, status="missed")


def test_list_reminders_filters_by_normalized_tag(service):
    shopping = service.create(REMINDER, title="Buy fruit", tags=["Shopping"])
    service.create(REMINDER, title="Fix door", tags=["home"])
    found = service.list(REMINDER, tag="shopping")
    assert [item.id for item in found] == [shopping.id]


def test_reminders_do_not_appear_as_tasks(service):
    service.create(REMINDER, title="Call mom", begin_date=date.today())
    assert service.list(TASK, days=7, include_undated=True) == []
