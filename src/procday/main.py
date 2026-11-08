import argparse
from datetime import date, time, timedelta

from procday.config import load_user_config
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

def seed_sample_data(service: Service, user_ids: list[int], user_id: int) -> None:
    for uid in user_ids:
        service.create_user(f'name{uid}', uid=uid)
    today = date.today()
    service.create_task(user_id, "Buy milk")
    service.create_task(user_id, "Write report", ddl_date=today)
    service.create_task(user_id, "Pay rent", target_date=today + timedelta(days=2), priority=1)
    service.create_event(user_id, "Team standup", begin_date=today, begin_time=time(9, 0))


def main(argv=None):
    parser = argparse.ArgumentParser(description="ProcDay")
    parser.add_argument("--dev", action="store_true", help="start with sample data for testing")
    args = parser.parse_args(argv)

    logger.info("Start ProcDay!")
    repo_factory = PersistenceFactory()
    repo_factory.config_db(url, clean_mode = True, echo = False)
    service = Service(repo_factory, from_db=True)
    user_config = load_user_config()
    if args.dev:
        seed_sample_data(service, user_config.ids, user_config.default_id)
    ui = Console(service, user_config=user_config)
    ui.run()


if __name__ == "__main__":
    main()