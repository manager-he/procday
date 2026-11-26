"""One handler per topic: item kinds (tasks, events, reminders, records) and reports."""

from procday.service.handlers.base import CompositeHandler, Handler, ItemHandler, ReportHandler
from procday.service.handlers.events import EventHandler
from procday.service.handlers.records import RecordHandler
from procday.service.handlers.reminders import ReminderHandler
from procday.service.handlers.reports import AgendaHandler, MonthlyOverviewHandler, TagHandler, WeeklySummaryHandler
from procday.service.handlers.series import Series
from procday.service.handlers.tasks import TaskHandler

__all__ = [
    "AgendaHandler",
    "CompositeHandler",
    "EventHandler",
    "Handler",
    "ItemHandler",
    "MonthlyOverviewHandler",
    "RecordHandler",
    "ReminderHandler",
    "ReportHandler",
    "Series",
    "TagHandler",
    "TaskHandler",
    "WeeklySummaryHandler",
]
