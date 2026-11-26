import pytest

from procday.persistence.factory import PersistenceFactory
from procday.presentation.console import ConsoleApp
from procday.service.service import Service


class ScriptedInput:
    def __init__(self, values):
        self.values = iter(values)

    def __call__(self, _prompt=""):
        return next(self.values)


@pytest.fixture
def app_service():
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory)
    service.set_up_user("Primary")
    return service


@pytest.fixture
def run_app():
    def launch(service, values):
        output = []
        app = ConsoleApp(service, input_fn=ScriptedInput(values), output_fn=output.append)
        app.run()
        return output

    return launch

