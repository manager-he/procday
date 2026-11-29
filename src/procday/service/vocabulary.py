"""Service vocabulary: the actions a request can take and the choices list filters accept. Shared by the
request builder, which checks values against it, and the operation declarations, which describe it."""

from enum import Enum

from procday.domain.item import EVENT_STATUSES, REMINDER_STATUSES, TASK_STATUSES
from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK


class Action(Enum):
    GET = "get"
    LIST = "list"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    REPORT = "report"


# The largest whole number storage holds (a signed 64-bit integer); ids and counts stay within it.
MAX_STORED_INT = 2**63 - 1
# Longest date window for task, event, and agenda lists: listing creates the recurring occurrences in
# the window, so an unbounded window could write an unbounded number of rows.
MAX_WINDOW_DAYS = 366

# List choices. Task order: by date and time, by priority, or most recently completed first.
TASK_LIST_BY = ("begin", "deadline")
TASK_ORDERS = ("date", "priority", "completion")
RECORD_ORDERS = ("date", "newest")
EVENT_MATCHES = ("starting", "spanning")

# Settable statuses and list orders per topic name.
STATUSES = {TASK.name: TASK_STATUSES, EVENT.name: EVENT_STATUSES, REMINDER.name: REMINDER_STATUSES}
ORDERS = {TASK.name: TASK_ORDERS, RECORD.name: RECORD_ORDERS}
