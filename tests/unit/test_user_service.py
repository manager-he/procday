import pytest

from procday.service.service import Service

@pytest.fixture
def service():
    from procday.persistence.factory import PersistenceFactory
    repo_factory = PersistenceFactory()
    service = Service(repo_factory, from_db=False)
    return service


def test_create_user(service):
    name = "name1"
    uid = 888
    user = service.create_user(name, uid)
    assert user.name == name
