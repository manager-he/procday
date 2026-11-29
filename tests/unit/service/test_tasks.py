from datetime import date, datetime, time, timedelta

import pytest

from procday.domain.item import Task
from procday.domain.kinds import TASK
from procday.service.handlers.tasks import order_tasks, with_completion

USER_ID = 1
TODAY = date.today()


def test_create_task_defaults(service):
    task = service.create(TASK, title="Write report")
    assert task.priority == 4
    assert task.status == "todo"
    assert task.completed_at is None


def test_create_task_rejects_empty_title(service):
    with pytest.raises(ValueError):
        service.create(TASK, title="   ")


def test_complete_and_reopen_task(service):
    task = service.create(TASK, title="Pay bill")
    done = service.update(TASK, task.id, status="completed")
    assert done.status == "completed"
    assert done.completed_at is not None

    reopened = service.update(TASK, task.id, status="todo")
    assert reopened.status == "todo"
    assert reopened.completed_at is None


def test_update_task_keeps_unchanged_fields(service):
    task = service.create(TASK, title="Original", description="keep me", priority=2)
    updated = service.update(TASK, task.id, priority=1)
    assert updated.title == "Original"
    assert updated.description == "keep me"
    assert updated.priority == 1


def test_update_task_rejects_empty_title_and_unknown_status(service):
    task = service.create(TASK, title="Original")
    with pytest.raises(ValueError):
        service.update(TASK, task.id, title="")
    with pytest.raises(ValueError):
        service.update(TASK, task.id, status="missed")


def test_list_tasks_starting_puts_undated_last(service):
    service.create(TASK, title="later", target_date=TODAY + timedelta(days=2))
    service.create(TASK, title="soon", target_date=TODAY)
    service.create(TASK, title="undated")
    service.create(TASK, title="outside", target_date=TODAY + timedelta(days=10))
    titles = [task.title for task in service.list(TASK, days=3, include_undated=True)]
    assert titles == ["soon", "later", "undated"]


def test_list_tasks_starting_sorts_by_priority(service):
    service.create(TASK, title="low", target_date=TODAY, priority=4)
    service.create(TASK, title="high", target_date=TODAY + timedelta(days=1), priority=1)
    titles = [task.title for task in service.list(TASK, days=3, include_undated=True, order="priority")]
    assert titles == ["high", "low"]


def test_list_tasks_due_today(service):
    due = service.create(TASK, title="due", ddl_date=TODAY)
    service.create(TASK, title="not due", ddl_date=TODAY + timedelta(days=1))
    assert [task.id for task in service.list(TASK, days=0, by="deadline", order="priority")] == [due.id]


def test_order_tasks_puts_dated_by_date_and_time_before_undated():
    late = Task(title="late", id=1, target_date=TODAY + timedelta(days=1))
    early_pm = Task(title="early pm", id=2, target_date=TODAY, target_time=time(15, 0))
    early_am = Task(title="early am", id=3, target_date=TODAY, target_time=time(9, 0))
    undated = Task(title="undated", id=4)
    ordered = order_tasks([undated, late, early_pm, early_am], by_priority=False)
    assert [task.title for task in ordered] == ["early am", "early pm", "late", "undated"]


def test_order_tasks_by_priority_sorts_dated_then_undated_by_priority():
    low = Task(title="low", id=1, priority=4)
    high = Task(title="high", id=2, priority=1)
    dated = Task(title="dated", id=3, target_date=TODAY, priority=3)
    ordered = order_tasks([low, high, dated], by_priority=True)
    assert [task.title for task in ordered] == ["dated", "high", "low"]


def test_with_completion_sets_and_clears_completed_at():
    now = datetime(2026, 3, 2, 10, 0)
    done = with_completion(Task(title="x", status="completed"), now)
    assert done.completed_at == now
    assert with_completion(done, datetime(2026, 3, 3, 8, 0)).completed_at == now
    assert with_completion(Task(title="x", status="todo", completed_at=now), now).completed_at is None
