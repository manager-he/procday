from decimal import Decimal

import pytest

from procday.domain.errors import NotFoundError
from procday.domain.kinds import TASK, EVENT, REMINDER, RECORD


def test_getters_return_only_the_requested_item_type(service):
    task = service.create(TASK, title="Task")
    event = service.create(EVENT, title="Event")
    reminder = service.create(REMINDER, title="Reminder")
    record = service.create(RECORD, title="Record", value=Decimal("1"), unit="unit")

    assert service.get(TASK, task.id) == task
    assert service.get(EVENT, event.id) == event
    assert service.get(REMINDER, reminder.id) == reminder
    assert service.get(RECORD, record.id) == record
    with pytest.raises(NotFoundError, match="task .* not found"):
        service.get(TASK, event.id)


def test_getters_raise_not_found_for_missing_ids(service):
    for kind in (TASK, EVENT, REMINDER, RECORD):
        with pytest.raises(NotFoundError):
            service.get(kind, 999)
