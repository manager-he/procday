from collections.abc import Callable


class Terminal:
    def __init__(self, input_fn: Callable[[str], str] = input, output_fn: Callable[[str], None] = print) -> None:
        self._input = input_fn
        self._output = output_fn

    def read(self, prompt: str = "") -> str:
        return self._input(prompt)

    def write(self, text: str = "") -> None:
        self._output(text)
