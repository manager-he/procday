# Global fixtures (app settings, base config)
# No import Required, fixtures can directly be used in other tests

import pytest
from sqlalchemy import event

from procday.logging.logging import setup_applevel_logger
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service

logging_path = '.log/test.log'
setup_applevel_logger(file_name=logging_path)


@pytest.fixture
def service():
    """Service backed by an in-memory SQLite database."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return Service(factory, from_db=True)


@pytest.fixture
def sql_statements(service):
    """List that collects every SQL statement executed by the service's engine."""
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = service.repo_factory.engine
    event.listen(engine, "before_cursor_execute", record)
    yield statements
    event.remove(engine, "before_cursor_execute", record)
