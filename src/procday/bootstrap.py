"""Composition shared by every front end: logging, storage, and the service."""

from datetime import date
from pathlib import Path
from typing import Optional

from procday.dev_data import build_sample_data
from procday.logging.logging import setup_applevel_logger
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service

DATA_DIR = Path.home() / ".procday"


def setup_logging(data_dir: Path = DATA_DIR) -> None:
    """Send application logs to <data_dir>/procday.log, never to the terminal."""
    data_dir.mkdir(parents=True, exist_ok=True)
    setup_applevel_logger(file_name=data_dir / "procday.log", console=False)


def build_service(db_path: Optional[Path] = None, *, dev: bool = False, data_dir: Path = DATA_DIR,
                  confirmations: bool = False) -> Service:
    """A service on the SQLite file `db_path` (default <data_dir>/procday.db), or in dev mode on a
    fresh in-memory database with a "Dev user" profile and sample data for today.
    With `confirmations`, sensitive calls ask before they run (the console turns this on)."""
    if dev and db_path is not None:
        raise ValueError("a database path cannot be combined with dev mode")
    factory = PersistenceFactory()
    if dev:
        factory.config_db("sqlite://", clean_mode=True)
    else:
        path = (db_path or data_dir / "procday.db").expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        factory.config_db(f"sqlite:///{path}")
    service = Service(factory, from_db=True, confirmations=confirmations)
    if dev:
        service.set_up_user("Dev user")
        build_sample_data(service, date.today())
    return service
