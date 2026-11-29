"""The console's only link to the real terminal: every line read and written passes through here."""

import re
from collections.abc import Callable

from procday.presentation.console.prompts import Interrupted

# C0 controls except tab and newline, DEL, and C1 controls: they move the cursor, clear the screen, or set
# the window title. Stored text can come from the web API, MCP, or a model, so none may reach the terminal.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
REPLACEMENT = "\ufffd"


def printable(text: str) -> str:
    """`text` with every terminal control character replaced by a visible placeholder."""
    return _CONTROL.sub(REPLACEMENT, text)


class Terminal:
    def __init__(self, input_fn: Callable[[str], str] = input, output_fn: Callable[[str], None] = print) -> None:
        self._input = input_fn
        self._output = output_fn

    def read(self, prompt: str = "") -> str:
        """One line from the user; Ctrl+C raises Interrupted, which cancels like `:cancel`."""
        try:
            return self._input(printable(prompt))
        except KeyboardInterrupt:
            raise Interrupted from None

    def write(self, text: str = "") -> None:
        self._output(printable(text))
