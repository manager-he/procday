"""Time source for the service layer, injected so tests can fix the current time."""

from datetime import date, datetime


class Clock:
    """Reads the system clock."""

    def now(self) -> datetime:
        return datetime.now()

    def today(self) -> date:
        return self.now().date()
