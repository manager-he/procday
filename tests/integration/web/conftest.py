import pytest
from fastapi.testclient import TestClient

from procday.persistence.factory import PersistenceFactory
from procday.presentation.web.api.app import create_app
from procday.service.service import Service


@pytest.fixture
def client(service):
    """API client on the in-memory service whose user is already set up."""
    return TestClient(create_app(service))


@pytest.fixture
def new_client():
    """API client on an empty database, before first-launch setup."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return TestClient(create_app(Service(factory)))
