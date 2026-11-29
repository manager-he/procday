import pytest

from procday.persistence.factory import PersistenceFactory
from procday.presentation.console import ConsoleApp
from procday.service.service import Service

# Keys that end input instead of typing a line, as `input()` reports them.
CTRL_D = EOFError()
CTRL_C = KeyboardInterrupt()


class ScriptedInput:
    """Answers prompts in order; each prompt is also recorded in `seen` so tests can check questions.
    An exception in the script (CTRL_D, CTRL_C) is raised at that prompt, as the terminal would."""

    def __init__(self, values, seen=None):
        self.values = iter(values)
        self.seen = seen if seen is not None else []

    def __call__(self, prompt=""):
        self.seen.append(prompt)
        value = next(self.values)
        if isinstance(value, BaseException):
            raise value
        return value


@pytest.fixture
def app_service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, confirmations=True)
    service.set_up_user("Primary")
    return service


@pytest.fixture
def run_app():
    def launch(service, values, **options):
        output = []
        app = ConsoleApp(service, input_fn=ScriptedInput(values, output), output_fn=output.append, **options)
        app.run()
        return output

    return launch
