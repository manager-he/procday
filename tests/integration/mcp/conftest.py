import pytest

from procday.persistence.factory import PersistenceFactory
from procday.presentation.mcp.server import build_server
from procday.service.assistant.catalog import ToolCatalog
from procday.service.service import Service


@pytest.fixture
def service():
    """A service with confirmations on, as `procday-mcp` builds it."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    service = Service(factory, confirmations=True)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def server(service):
    return build_server(ToolCatalog(service))
