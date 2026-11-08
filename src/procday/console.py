from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Callable, Dict, List, Optional

from procday.config import UserConfig, load_user_config
from procday.service.service import Service

MENU = """
1 - view all users
2 - add task
3 - list tasks for the next 7 days
4 - complete task
5 - add event
6 - list today's events
7 - add reminder
8 - list reminders
9 - finish reminder
10 - delete reminder
11 - add record
12 - list records in a date range
13 - delete record
14 - list tags
15 - rename tag
16 - monthly recorder overview
q - quit
"""


class Console:
    def __init__(
        self,
        service: Service,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
        user_config: Optional[UserConfig] = None,
    ) -> None:
        self.service = service
        self.user_config = user_config or load_user_config()
        self.input_fn = input_fn
        self.output_fn = output_fn
        self.handlers: Dict[str, Callable[[], None]] = {
            "1": self.show_users,
            "2": self.add_task,
            "3": self.list_tasks,
            "4": self.complete_task,
            "5": self.add_event,
            "6": self.list_events_today,
            "7": self.add_reminder,
            "8": self.list_reminders,
            "9": self.finish_reminder,
            "10": self.delete_reminder,
            "11": self.add_record,
            "12": self.list_records,
            "13": self.delete_record,
            "14": self.list_tags,
            "15": self.rename_tag,
            "16": self.monthly_recorder_overview,
        }

    def read_instruction(self) -> str:
        return self._ask("Enter an option: ")

    def run(self) -> None:
        self.output_fn(MENU)
        while True:
            choice = self.read_instruction()
            if choice == "q":
                self.output_fn("Goodbye !")
                break
            handler = self.handlers.get(choice)
            if handler is None:
                self.output_fn("Unknown option, try again.")
                continue
            try:
                handler()
            except ValueError as error:
                self.output_fn(f"Error: {error}")

    def show_users(self) -> None:
        for name in self.service.get_user_names(self.user_config.ids):
            self.output_fn(name)

    def add_task(self) -> None:
        title = self._ask("Task title: ")
        deadline = self._ask_date("Deadline")
        task = self.service.create_task(self.user_config.default_id, title, ddl_date=deadline)
        self.output_fn(f"Created task {task.id}: {task.title}")

    def list_tasks(self) -> None:
        tasks = self.service.list_tasks_starting(self.user_config.default_id, days=7)
        if not tasks:
            self.output_fn("No tasks.")
        for task in tasks:
            self.output_fn(f"{task.id} [{task.status}] {task.title} {task.target_date or '-'}")

    def complete_task(self) -> None:
        task_id = self._ask_int("Task id: ")
        if self.service.complete_task(task_id) is None:
            self.output_fn("Task not found.")
        else:
            self.output_fn(f"Completed task {task_id}.")

    def add_event(self) -> None:
        title = self._ask("Event title: ")
        begin = self._ask_date("Date")
        event = self.service.create_event(self.user_config.default_id, title, begin_date=begin)
        self.output_fn(f"Created event {event.id}: {event.title}")

    def list_events_today(self) -> None:
        events = self.service.list_events_today(self.user_config.default_id)
        if not events:
            self.output_fn("No events today.")
        for event in events:
            self.output_fn(f"{event.id} {event.title} {event.begin_time or '-'}")

    def _ask(self, prompt: str) -> str:
        return self.input_fn(prompt).strip()

    def add_reminder(self) -> None:
        title = self._ask("Reminder title: ")
        begin = self._ask_date("Date")
        begin_time = self._ask_time() if begin is not None else None
        tags = self._split_tags(self._ask("Tags (comma separated, empty to skip): "))
        reminder = self.service.create_reminder(
            self.user_config.default_id, title, begin_date=begin, begin_time=begin_time, tags=tags
        )
        if reminder is None:
            self.output_fn("Could not create reminder.")
        else:
            self.output_fn(f"Created reminder {reminder.id}: {reminder.title}")

    def list_reminders(self) -> None:
        include_finished = self._ask("Include finished? (y/N): ").lower() == "y"
        reminders = self.service.list_reminders(self.user_config.default_id, include_finished=include_finished)
        if not reminders:
            self.output_fn("No reminders.")
        for reminder in reminders:
            when = self._format_when(reminder.begin_date, reminder.begin_time)
            self.output_fn(f"{reminder.id} [{reminder.status}] {reminder.title} {when}")

    def finish_reminder(self) -> None:
        reminder_id = self._ask_int("Reminder id: ")
        if self.service.finish_reminder(reminder_id) is None:
            self.output_fn("Reminder not found.")
        else:
            self.output_fn(f"Finished reminder {reminder_id}.")

    def delete_reminder(self) -> None:
        reminder_id = self._ask_int("Reminder id: ")
        if self.service.delete_reminder(reminder_id) is None:
            self.output_fn("Reminder not found.")
        else:
            self.output_fn(f"Deleted reminder {reminder_id}.")

    def add_record(self) -> None:
        title = self._ask("Record title: ")
        value = self._ask_decimal("Value: ")
        unit = self._ask("Unit (e.g. USD): ")
        record_date = self._ask_date("Date, empty for today")
        record_class = self._ask("Class (empty for daily record): ") or None
        tags = self._split_tags(self._ask("Tags (comma separated, empty to skip): "))
        record = self.service.create_record(
            self.user_config.default_id,
            title,
            value,
            unit,
            record_date=record_date,
            record_class=record_class,
            tags=tags,
        )
        if record is None:
            self.output_fn("Could not create record.")
        else:
            self.output_fn(f"Created record {record.id}: {record.title} {record.value} {record.unit}")

    def list_records(self) -> None:
        start = self._ask_date("Start date", required=True)
        end = self._ask_date("End date", required=True)
        tag = self._ask("Tag filter (empty for all): ") or None
        records = self.service.list_records(self.user_config.default_id, start, end, tag=tag)
        if not records:
            self.output_fn("No records.")
        for record in records:
            self.output_fn(
                f"{record.id} {record.begin_date} {record.title} {record.value} {record.unit} "
                f"[{record.record_class}] {', '.join(record.tags)}"
            )

    def delete_record(self) -> None:
        record_id = self._ask_int("Record id: ")
        if self.service.delete_record(record_id) is None:
            self.output_fn("Record not found.")
        else:
            self.output_fn(f"Deleted record {record_id}.")

    def list_tags(self) -> None:
        tags = self.service.list_tags(self.user_config.default_id)
        if not tags:
            self.output_fn("No tags.")
        for name, count in tags:
            self.output_fn(f"{name}: {count}")

    def rename_tag(self) -> None:
        old_name = self._ask("Tag to rename: ")
        new_name = self._ask("New name: ")
        changed = self.service.rename_tag(self.user_config.default_id, old_name, new_name)
        self.output_fn(f"Renamed tag on {changed} record(s).")

    def monthly_recorder_overview(self) -> None:
        year, month = self._ask_month()
        overview = self.service.monthly_recorder_overview(self.user_config.default_id, year, month)
        self.output_fn(f"{overview.month_start:%Y-%m}: {overview.record_count} record(s)")
        for unit, total in overview.totals_by_unit.items():
            self.output_fn(f"total {unit}: {total}")
        for entry in overview.tag_totals:
            self.output_fn(f"{entry.tag or '(untagged)'} {entry.unit}: {entry.total} ({entry.count})")

    def _ask(self, prompt: str) -> str:
        return self.input_fn(prompt).strip()

    def _ask_time(self) -> Optional[time]:
        while True:
            text = self._ask("Time (HH:MM, empty to skip): ")
            if not text:
                return None
            try:
                return time.fromisoformat(text)
            except ValueError:
                self.output_fn("Invalid time.")

    def _ask_decimal(self, prompt: str) -> Decimal:
        while True:
            text = self._ask(prompt)
            try:
                value = Decimal(text)
                if value.is_finite():
                    return value
            except InvalidOperation:
                pass
            self.output_fn("Please enter a number.")

    def _ask_month(self) -> tuple[int, int]:
        while True:
            text = self._ask("Month (YYYY-MM): ")
            try:
                parsed = date.fromisoformat(f"{text}-01")
                return parsed.year, parsed.month
            except ValueError:
                self.output_fn("Invalid month.")

    @staticmethod
    def _split_tags(text: str) -> List[str]:
        return [part.strip() for part in text.split(",") if part.strip()]

    @staticmethod
    def _format_when(day: Optional[date], at: Optional[time]) -> str:
        if day is None:
            return "-"
        return f"{day} {at:%H:%M}" if at is not None else str(day)

    def _ask_date(self, label: str, required: bool = False) -> Optional[date]:
        while True:
            text = self._ask(f"{label} (YYYY-MM-DD, empty to skip): ")
            if not text:
                if required:
                    self.output_fn("A date is required.")
                    continue
                return None
            try:
                return date.fromisoformat(text)
            except ValueError:
                self.output_fn("Invalid date.")

    def _ask_int(self, prompt: str) -> int:
        while True:
            try:
                return int(self._ask(prompt))
            except ValueError:
                self.output_fn("Please enter a number.")