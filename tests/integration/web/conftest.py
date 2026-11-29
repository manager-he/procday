import pytest
from fastapi.testclient import TestClient

from procday.persistence.factory import PersistenceFactory
from procday.presentation.web.api.app import create_app
from procday.service.service import Service


LOCAL_URL = "http://127.0.0.1:8000"


def local_client(app, **options) -> TestClient:
    """A test client that calls the app the way a browser on this machine does (the API refuses other hosts)."""
    return TestClient(app, base_url=LOCAL_URL, **options)


@pytest.fixture
def client(service):
    """API client on the in-memory service whose user is already set up."""
    return local_client(create_app(service))


@pytest.fixture
def new_client():
    """API client on an empty database, before first-launch setup."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return local_client(create_app(Service(factory)))
