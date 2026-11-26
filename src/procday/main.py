import argparse
from datetime import date
from pathlib import Path

from procday.logging.logging import get_logger, setup_applevel_logger
from procday.persistence.factory import PersistenceFactory
from procday.presentation.console import ConsoleApp
from procday.presentation.console.dev_data import build_sample_data
from procday.service.service import Service


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="ProcDay personal planning console")
    parser.add_argument("--dev", action="store_true", help="use temporary SQLite storage and load sample data")
    parser.add_argument("--db", type=Path, help="SQLite database file (default: ~/.procday/procday.db)")
    args = parser.parse_args(argv)
    if args.dev and args.db is not None:
        parser.error("--db cannot be combined with --dev")

    data_dir = Path.home() / ".procday"
    data_dir.mkdir(parents=True, exist_ok=True)
    setup_applevel_logger(file_name=data_dir / "procday.log", console=False)
    logger = get_logger(__name__)

    factory = PersistenceFactory()
    if args.dev:
        database_url = "sqlite://"
        factory.config_db(database_url, clean_mode=True)
    else:
        db_path = (args.db or data_dir / "procday.db").expanduser().resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        factory.config_db(f"sqlite:///{db_path}")

    service = Service(factory, from_db=True)
    if args.dev:
        service.set_up_user("Dev user")
        build_sample_data(service, date.today())
    logger.info("Starting ProcDay console")
    ConsoleApp(service, dev_mode=args.dev).run()


if __name__ == "__main__":
    main()
