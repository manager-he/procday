from datetime import date
from typing import Callable, Dict, Optional

from procday.service.service import Service

USER_IDS = [1, 2, 3]
USER_ID = 1  # User that task and event actions apply to.

MENU = """
1 - view all users
2 - add task
3 - list tasks for the next 7 days
4 - complete task
5 - add event
6 - list today's events
q - quit
"""


class Console:
    def __init__(
        self,
        service: Service,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self.service = service
        self.input_fn = input_fn
        self.output_fn = output_fn
        self.handlers: Dict[str, Callable[[], None]] = {
            "1": self.show_users,
            "2": self.add_task,
            "3": self.list_tasks,
            "4": self.complete_task,
            "5": self.add_event,
            "6": self.list_events_today,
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
        for name in self.service.get_user_names(USER_IDS):
            self.output_fn(name)

    def add_task(self) -> None:
        title = self._ask("Task title: ")
        deadline = self._ask_date("Deadline")
        task = self.service.create_task(USER_ID, title, ddl_date=deadline)
        self.output_fn(f"Created task {task.id}: {task.title}")

    def list_tasks(self) -> None:
        tasks = self.service.list_tasks_starting(USER_ID, days=7)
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
        event = self.service.create_event(USER_ID, title, begin_date=begin)
        self.output_fn(f"Created event {event.id}: {event.title}")

    def list_events_today(self) -> None:
        events = self.service.list_events_today(USER_ID)
        if not events:
            self.output_fn("No events today.")
        for event in events:
            self.output_fn(f"{event.id} {event.title} {event.begin_time or '-'}")

    def _ask(self, prompt: str) -> str:
        return self.input_fn(prompt).strip()

    def _ask_date(self, label: str) -> Optional[date]:
        while True:
            text = self._ask(f"{label} (YYYY-MM-DD, empty to skip): ")
            if not text:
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