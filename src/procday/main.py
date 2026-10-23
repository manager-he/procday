from procday.console import Console
from procday.persistence.factory import PersistenceFactory
from procday.persistence.db import DBUserRepository
from procday.service.service import Service
from procday.domain.user import User
from procday.logging.logging import setup_applevel_logger, get_logger

url = "sqlite://"
logging_path = ".log/main.log"
setup_applevel_logger("procday", file_name=logging_path)
logger = get_logger(__name__)

def main():
    logger.info("Start ProcDay!")
    repo_factory = PersistenceFactory()
    repo_factory.config_db(url, echo = False)
    service = Service(repo_factory, from_db=True)
    service.create_user('name1', uid=1)
    service.create_user('name2', uid=2)
    service.create_user('name3', uid=3)
    ui = Console(service)
    ui.run()