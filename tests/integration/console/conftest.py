import pytest

from procday.persistence.factory import PersistenceFactory
from procday.presentation.console import ConsoleApp
from procday.service.service import Service


class ScriptedInput:
    """Answers prompts in order; each prompt is also recorded in `seen` so tests can check questions."""

    def __init__(self, values, seen=None):
        self.values = iter(values)
        self.seen = seen if seen is not None else []

    def __call__(self, prompt=""):
        self.seen.append(prompt)
        return next(self.values)


@pytest.fixture
def app_service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, confirmations=True)
    service.set_up_user("Primary")
    return service


@pytest.fixture
def run_app():
    def launch(service, values):
        output = []
        app = ConsoleApp(service, input_fn=ScriptedInput(values, output), output_fn=output.append)
        app.run()
        return output

    return launch

