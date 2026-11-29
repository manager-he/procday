"""Composition shared by every front end: logging, storage, and the service."""

import os
from datetime import date
from pathlib import Path
from typing import Optional

from procday.dev_data import build_sample_data
from procday.logging.logging import setup_applevel_logger
from procday.persistence.factory import PersistenceFactory
from procday.service.assistant.agent import Assistant
from procday.service.assistant.catalog import ToolCatalog
from procday.service.interface import ServiceInterface
from procday.service.service import Service

DATA_DIR = Path.home() / ".procday"
MODEL_ENV = "PROCDAY_MODEL"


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


def build_assistant(service: ServiceInterface, model: Optional[str] = None) -> Optional[Assistant]:
    """The plain-English assistant on `model` (a LiteLLM model string, default $PROCDAY_MODEL), or None when
    no model is configured. `service` should have confirmations on, so sensitive calls wait for the user."""
    name = model or os.environ.get(MODEL_ENV)
    if not name:
        return None
    from procday.llm.litellm_model import (
        LiteLLMChatModel,  # Imported only when used: LiteLLM loads slowly.
    )
    return Assistant(ToolCatalog(service), LiteLLMChatModel(name))
