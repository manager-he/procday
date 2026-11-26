from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service


def test_set_up_user_in_memory():
    service = Service(PersistenceFactory(), from_db=False)
    user = service.set_up_user("name1")
    assert user.name == "name1"
    assert service.user().id == user.id
