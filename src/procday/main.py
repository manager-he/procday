from procday.console import Console
from procday.persistence.factory import PersistenceFactory
from procday.persistence.db import DBUserRepository
from procday.service.service import Service
from procday.domain.user import User

url = "sqlite://"


def main():

    repo_factory = PersistenceFactory()
    repo_factory.config_db(url, echo = True)
    service = Service(repo_factory, from_db=True)
    service.create_user('name1', uid=1)
    service.create_user('name2', uid=2)
    service.create_user('name3', uid=3)
    ui = Console(service)
    ui.run()