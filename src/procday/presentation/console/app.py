from typing import Optional

from procday.domain.errors import ProcdayError
from procday.domain.user import User
from procday.presentation.console.confirming import ConfirmingService
from procday.presentation.console.context import ConsoleContext
from procday.presentation.console.flows import (
    ask,
    events,
    records,
    reminders,
    summary,
    tasks,
)
from procday.presentation.console.prompts import CancelFlow, Interrupted, Prompter
from procday.presentation.console.terminal import Terminal
from procday.service.assistant.interface import AssistantInterface
from procday.service.interface import ServiceInterface

SECTIONS = {"1": tasks.run, "2": events.run, "3": reminders.run, "4": records.run, "5": summary.run}
ASK = "a"


class ConsoleApp:
    def __init__(self, service: ServiceInterface, input_fn=input, output_fn=print, dev_mode: bool = False,
                 assistant: Optional[AssistantInterface] = None) -> None:
        self.service = service
        self.terminal = Terminal(input_fn, output_fn)
        self.prompter = Prompter(self.terminal.read, self.terminal.write)
        self.context = ConsoleContext(ConfirmingService(service, self.prompter), self.terminal, self.prompter,
                                      assistant)
        self.dev_mode = dev_mode
        # The assistant section exists only when a model is configured.
        self.sections = SECTIONS | ({ASK: ask.run} if assistant is not None else {})

    def run(self) -> None:
        if self.dev_mode:
            self.terminal.write("*** DEV MODE - in-memory sample data ***")
        self.terminal.write("ProcDay | Personal planning")
        try:
            user = self.service.user() or self._set_up_user()
        except (CancelFlow, EOFError):
            self.terminal.write("Goodbye.")
            return
        while True:
            self._show_menu(user)
            try:
                choice = self.prompter.choice("Select", (*self.sections, "q"))
            except (Interrupted, EOFError):
                choice = "q"
            except CancelFlow:
                self.terminal.write("Cancelled.")
                continue
            if choice == "q":
                self.terminal.write("Goodbye.")
                return
            try:
                self.sections[choice](self.context)
            except CancelFlow:
                self.terminal.write("Cancelled.")
            except (ProcdayError, ValueError) as error:
                self.terminal.write(f"Error: {error}")
            except EOFError:
                self.terminal.write("Goodbye.")
                return

    def _show_menu(self, user: User) -> None:
        self.terminal.write(f"\n{user.name}")
        self.terminal.write("  1  Tasks     2  Events     3  Reminders")
        ask = f"{ASK}  Ask       " if ASK in self.sections else ""
        self.terminal.write(f"  4  Records   5  Summaries  {ask}q  Quit")

    def _set_up_user(self) -> User:
        """First launch: ask for the user's name and create the profile."""
        self.terminal.write("Welcome! Let's set up your profile.")
        user = self.service.set_up_user(self.prompter.text("Your name"))
        self.terminal.write(f"Hello, {user.name}.")
        return user
