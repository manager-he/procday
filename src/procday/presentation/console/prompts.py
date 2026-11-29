from datetime import date, time
from decimal import Decimal, InvalidOperation

from procday.domain.recurrence import RECURRENCE_FREQUENCIES, RecurrenceRule


class CancelFlow(Exception):
    """The user abandoned the current action (`:cancel`); nothing it was building is saved."""


class Interrupted(CancelFlow):
    """Ctrl+C: inside a flow it cancels like `:cancel`; at the main menu it quits."""


class Prompter:
    def __init__(self, read, write) -> None:
        self._read = read
        self._write = write

    def _value(self, label: str, default: str | None = None, optional: bool = False) -> str | None:
        suffix = f" [{default}]" if default is not None else ""
        while True:
            raw = self._read(f"{label}{suffix}: ").strip()
            if raw.lower() == ":cancel":
                raise CancelFlow
            if not raw:
                return default if default is not None else (None if optional else "")
            if raw == "-" and optional:
                return None
            return raw

    def text(self, label: str, default: str | None = None) -> str:
        while True:
            value = self._value(label, default)
            if value and value.strip():
                return value.strip()
            self._write("A value is required.")

    def optional_text(self, label: str, default: str | None = None) -> str | None:
        value = self._value(label, default, optional=True)
        return value.strip() if value else None

    def integer(self, label: str, default: int | None = None, minimum: int | None = None) -> int:
        while True:
            raw = self._value(label, str(default) if default is not None else None)
            try:
                value = int(raw or "")
                if minimum is not None and value < minimum:
                    raise ValueError
                return value
            except ValueError:
                self._write(f"Enter a whole number{f' of at least {minimum}' if minimum is not None else ''}.")

    def decimal(self, label: str, default: Decimal | None = None) -> Decimal:
        while True:
            raw = self._value(label, str(default) if default is not None else None)
            try:
                value = Decimal(raw or "")
                if value.is_finite():
                    return value
            except InvalidOperation:
                pass
            self._write("Enter a finite number.")

    def day(self, label: str, default: date | None = None, optional: bool = True) -> date | None:
        while True:
            raw = self._value(label, default.isoformat() if default else None, optional=optional)
            if raw is None:
                return None
            try:
                return date.fromisoformat(raw)
            except ValueError:
                self._write("Enter a date as YYYY-MM-DD.")

    def clock_time(self, label: str, default: time | None = None, optional: bool = True) -> time | None:
        while True:
            raw = self._value(label, default.strftime("%H:%M") if default else None, optional=optional)
            if raw is None:
                return None
            try:
                return time.fromisoformat(raw)
            except ValueError:
                self._write("Enter a time as HH:MM.")

    def choice(self, label: str, choices: tuple[str, ...], default: str | None = None) -> str:
        allowed = ", ".join(choices)
        while True:
            raw = self._value(f"{label} ({allowed})", default)
            if raw in choices:
                return raw
            self._write(f"Choose one of: {allowed}.")

    def yes_no(self, label: str, default: bool = False) -> bool:
        value = self.choice(label, ("y", "n"), "y" if default else "n")
        return value == "y"

    def month(self, label: str, default: date) -> tuple[int, int]:
        while True:
            raw = self._value(label, default.strftime("%Y-%m"))
            try:
                parsed = date.fromisoformat(f"{raw}-01")
                return parsed.year, parsed.month
            except ValueError:
                self._write("Enter a month as YYYY-MM.")

    def recurrence(self) -> RecurrenceRule | None:
        if not self.yes_no("Repeat this item?", False):
            return None
        frequency = self.choice("Frequency", RECURRENCE_FREQUENCIES, "weekly")
        interval = self.integer("Repeat every N periods", 1, minimum=1)
        end_date = self.day("Repeat through (optional)")
        return RecurrenceRule(frequency=frequency, interval=interval, end_date=end_date)
