from calendar import monthrange
from datetime import date, time, timedelta
from decimal import Decimal

from procday.domain.kinds import EVENT, RECORD, REMINDER, TASK
from procday.domain.recurrence import RecurrenceRule
from procday.service.interface import ServiceInterface


def build_sample_data(service: ServiceInterface, today: date) -> None:
    last_month_day = date(today.year, today.month, 1) - timedelta(days=1)
    last_month = date(last_month_day.year, last_month_day.month, 1)
    service.create(TASK, title="Plan the week", target_date=today, target_time=time(8, 30), priority=1,
                   tags=["planning", "weekly"])
    completed = service.create(TASK, title="Review yesterday's notes", target_date=today - timedelta(days=1))
    service.update(TASK, completed.id, status="completed")
    service.create(TASK, title="Pay rent", ddl_date=today, priority=2, tags=["home", "finance"])
    service.create(TASK, title="Quick capture: call the dentist")
    service.create(TASK, title="Daily language practice", target_date=today,
                   recurrence=RecurrenceRule(frequency="daily", interval=1, max_occurrences=5))

    service.create(EVENT, title="Morning planning", begin_date=today, begin_time=time(9, 0),
                   end_date=today, end_time=time(9, 30), location="Home", tags=["planning"])
    service.create(EVENT, title="Conference week", begin_date=today - timedelta(days=1),
                   end_date=today + timedelta(days=2), location="City Hall", tags=["work"])
    service.create(EVENT, title="Weekly team sync", begin_date=today, begin_time=time(11, 0),
                   recurrence=RecurrenceRule(frequency="weekly", interval=1, max_occurrences=4))

    service.create(REMINDER, title="Pick up the parcel", begin_date=today + timedelta(days=1),
                   tags=["errands", "home"])
    finished = service.create(REMINDER, title="Send thank-you note", tags=["personal"])
    service.update(REMINDER, finished.id, status="completed")
    service.create(REMINDER, title="Idea: try a new recipe", tags=["ideas", "home"])

    service.create(RECORD, title="Groceries", value=Decimal("42.80"), unit="USD", record_date=today,
                   tags=["food", "home"])
    service.create(RECORD, title="Coffee", value=Decimal("4.50"), unit="USD", record_date=today,
                   tags=["food", "treats"])
    service.create(RECORD, title="Reading", value=Decimal("35"), unit="minutes", record_date=today,
                   tags=["learning"])
    service.create(RECORD, title="Transit pass", value=Decimal("28.00"), unit="USD", record_date=last_month,
                   tags=["transport", "home"])
    month_end = date(last_month.year, last_month.month, monthrange(last_month.year, last_month.month)[1])
    service.create(RECORD, title="Project work", value=Decimal("120"), unit="minutes", record_date=month_end,
                   tags=["work", "learning"])
