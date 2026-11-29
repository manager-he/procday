"""Task operations (Task 01-04, Recurrence 01)."""

from typing import Annotated, Optional

from pydantic import Field

from procday.domain.item import DEFAULT_PRIORITY, TASK_STATUSES
from procday.domain.kinds import TASK
from procday.service.operations.base import (
    Fields,
    Notes,
    Recurrence,
    Tags,
    Title,
    choice,
    clock,
    day,
    flag,
    item_operations,
)
from procday.service.vocabulary import MAX_WINDOW_DAYS, TASK_LIST_BY, TASK_ORDERS

Priority = Annotated[Optional[int], Field(description=f"1 is most urgent; default {DEFAULT_PRIORITY}.")]


class _TaskDetails(Fields):
    description: Notes = None
    target_date: day("Day the task is planned for.") = None
    target_time: clock("Planned time of day") = None
    ddl_date: day("Deadline day.") = None
    ddl_time: clock("Deadline time of day") = None
    tags: Tags = None
    priority: Priority = None


class CreateTask(_TaskDetails):
    """Create a task: something to do, with an optional planned day, deadline, priority, and repeat rule."""

    title: Title
    recurrence: Optional[Recurrence] = None


class UpdateTask(_TaskDetails):
    """Change a task; only the fields given change and null clears a field. Set status to completed to
    finish it, or todo to reopen it."""

    title: Optional[str] = None
    status: choice(TASK_STATUSES, "New status.") = None


class FindTasks(Fields):
    """Find tasks in a date window, by planned day or deadline, optionally by status and in an order.
    Use it to get a task's id before changing the task."""

    start: day("First day of the window.") = None
    end: day("Last day of the window, inclusive.") = None
    days: Annotated[Optional[int], Field(
        description="Window from today through today plus this many days; use instead of start and end.",
        ge=0, le=MAX_WINDOW_DAYS - 1)] = None
    by: choice(TASK_LIST_BY, "Which date the window tests: begin (planned day) or deadline.") = None
    include_undated: flag("Also include tasks without a date.") = None
    include_past_unfinished: flag("Also include unfinished tasks dated before the window.") = None
    status: choice(TASK_STATUSES, "Only tasks with this status.") = None
    order: choice(TASK_ORDERS, "Sort order.") = None


OPERATIONS = item_operations(TASK, find=FindTasks, create=CreateTask, update=UpdateTask)
