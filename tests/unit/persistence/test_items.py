"""Item repository CRUD for tasks and events, kind checks, and database rejections turned into domain errors."""

from datetime import date, datetime, time

import pytest

from procday.domain.errors import ConflictError, InvalidInputError, NotFoundError
from procday.domain.item import Event, Task
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK


def test_task_repository_crud(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        repository = uow.items
        created = repository.create(
            Task(
                title="Review notes",
                user_id=user_id,
                target_date=date(2026, 10, 26),
                target_time=time(9, 0),
                tags=["work"],
            )
        )
        assert isinstance(created, Task)
        fetched = repository.get(created.id, TASK)
        assert fetched == created
        assert fetched.target_date == date(2026, 10, 26)
        assert fetched.target_time == time(9, 0)
        assert fetched.tags == ["work"]

        updated = Task(
            id=created.id,
            user_id=user_id,
            title="Review updated notes",
            status="completed",
            priority=1,
            tags=["school"],
            target_date=date(2026, 10, 27),
            ddl_time=time(12, 0),
        )
        result = repository.update(updated)
        assert result.title == "Review updated notes"
        assert result.status == "completed"
        assert result.priority == 1
        assert result.target_date == date(2026, 10, 27)
        assert result.ddl_time == time(12, 0)
        assert result.tags == ["school"]
        assert repository.get(created.id, TASK).status == "completed"

        deleted = repository.delete(created.id, TASK)
        assert deleted.title == "Review updated notes"
        assert repository.get(created.id, TASK) is None


def test_event_repository_crud(db_factory, db_owner):
    user_id = db_owner.id
    with db_factory.create_unit_of_work() as uow:
        repository = uow.items
        created = repository.create(
            Event(
                title="Study group",
                user_id=user_id,
                begin_date=date(2026, 10, 26),
                begin_time=time(14, 0),
                location="Library",
                link="https://example.com",
                tags=["school"],
            )
        )
        fetched = repository.get(created.id, EVENT)
        assert fetched == created
        assert fetched.location == "Library"
        assert fetched.link == "https://example.com"

        result = repository.update(
            Event(
                id=created.id,
                user_id=user_id,
                title="Study group updated",
                status="completed",
                begin_date=date(2026, 10, 27),
                end_time=time(16, 0),
                location="Main library",
                tags=["friends"],
            )
        )
        assert result.status == "completed"
        assert result.begin_date == date(2026, 10, 27)
        assert result.end_time == time(16, 0)
        assert result.tags == ["friends"]

        assert repository.delete(created.id, EVENT).title == "Study group updated"
        assert repository.get(created.id, EVENT) is None


def test_get_only_returns_the_requested_kind(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
        assert uow.items.get(task.id, TASK) == task
        assert uow.items.get(task.id, EVENT) is None
        assert uow.items.get(task.id, REMINDER) is None
        assert uow.items.get(task.id, RECORD) is None


def test_delete_of_another_kind_raises_not_found_and_keeps_item(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
    with pytest.raises(NotFoundError, match="event .* not found"):
        with db_factory.create_unit_of_work() as uow:
            uow.items.delete(task.id, EVENT)
    with db_factory.create_unit_of_work() as uow:
        assert uow.items.get(task.id, TASK) is not None


def test_get_returns_none_for_missing_ids(db_factory):
    with db_factory.create_unit_of_work() as uow:
        assert uow.users.get(9999) is None
        assert uow.items.get(9999, TASK) is None
        assert uow.recurrences.get(9999) is None


@pytest.mark.parametrize(("write", "error"), [
    pytest.param(lambda uow: uow.items.update(Task(id=9999, title="missing")), NotFoundError, id="item-update-missing"),
    pytest.param(lambda uow: uow.items.delete(9999, TASK), NotFoundError, id="item-delete-missing"),
    pytest.param(lambda uow: uow.items.update(Task(title="missing id")), InvalidInputError, id="item-update-without-id"),
    pytest.param(lambda uow: uow.items.create(Task(title="missing owner")), InvalidInputError, id="item-create-without-owner"),
])
def test_writes_reject_missing_or_incomplete_records(db_factory, write, error):
    with pytest.raises(error):
        with db_factory.create_unit_of_work() as uow:
            write(uow)


def test_item_repository_cannot_change_an_items_kind(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        task = uow.items.create(Task(title="A task", user_id=db_owner.id))
    with pytest.raises(NotFoundError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.update(Event(id=task.id, title="Not a task", user_id=db_owner.id))


def test_item_repository_rejects_missing_required_title(db_factory, db_owner):
    with pytest.raises(ConflictError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task(title=None, user_id=db_owner.id))
    with db_factory.create_unit_of_work() as uow:
        valid = uow.items.create(Task(title="Valid after rollback", user_id=db_owner.id))
    assert isinstance(valid, Task)


def test_item_repository_rejects_wrong_date_type(db_factory, db_owner):
    with pytest.raises(InvalidInputError):
        with db_factory.create_unit_of_work() as uow:
            uow.items.create(Task(title="Invalid date", user_id=db_owner.id, target_date="not a date"))
    with db_factory.create_unit_of_work() as uow:
        valid = uow.items.create(Task(title="Valid date", user_id=db_owner.id))
    assert isinstance(valid, Task)


def test_task_completed_at_round_trip(db_factory, db_owner):
    with db_factory.create_unit_of_work() as uow:
        created = uow.items.create(Task(title="Finish", user_id=db_owner.id))
        assert created.completed_at is None
        done_at = datetime(2026, 11, 8, 18, 30)
        completed = uow.items.update(
            Task(id=created.id, user_id=db_owner.id, title="Finish", status="completed", completed_at=done_at)
        )
        assert completed.completed_at == done_at
        assert uow.items.get(created.id, TASK).completed_at == done_at
