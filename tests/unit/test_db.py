import pytest

from procday.persistence.db import DBUserRepository
from procday.persistence.factory import PersistenceFactory
from procday.domain.user import User

@pytest.fixture(params=[
    User(0, "name1", "me@mail.com", "pittsburgh, PA"),
    User(-1, "name2", "me@gmail.com", "pittsburgh, PA")
])
def user(request):
    yield request.param


@pytest.fixture(params=["memory", "sqlite", "mysql"])
def user_repo(request):
    db_type = request.param
    url = "sqlite://" if db_type == "sqlite" else "mysql+pymysql://root:procnow@localhost:3306/test_db" if db_type == "mysql" else None
    factory = PersistenceFactory()
    if url:
        factory.config_db(url, echo=True)
        return factory.create_user_repo(from_db=True)
    return factory.create_user_repo(from_db=False)


def test_create(user_repo, user):
    with user_repo:
        assert user_repo.create(user) == True
