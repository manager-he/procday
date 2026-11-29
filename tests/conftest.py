"""Fixtures shared by every test; pytest loads them without an import.

MySQL tests run only when PROCDAY_TEST_MYSQL_URL names a server, such as
mysql+pymysql://user:password@localhost:3306/test_db; otherwise they are skipped.
"""

import os
import re
from pathlib import Path

import pytest
from sqlalchemy import event

from procday.logging.logging import setup_applevel_logger
from procday.persistence.factory import PersistenceFactory
from procday.service.service import Service
from tests.fakes import FixedClock
from tests.known_issues import ISSUES_FILE, REASON_PREFIX

LOG_FILE = Path(__file__).parents[1] / ".log" / "test.log"
LOG_FILE.parent.mkdir(exist_ok=True)
setup_applevel_logger(file_name=LOG_FILE, console=False)

MYSQL_URL = os.environ.get("PROCDAY_TEST_MYSQL_URL")
requires_mysql = pytest.mark.skipif(not MYSQL_URL, reason="set PROCDAY_TEST_MYSQL_URL to run MySQL tests")


def pytest_collection_modifyitems(config, items):
    """Every known-issue test must name an open entry in issues.md, so the two never drift apart."""
    headings = set(re.findall(r"^## (.+?)\s*$", ISSUES_FILE.read_text(), flags=re.MULTILINE))
    for item in items:
        for mark in item.iter_markers("xfail"):
            reason = mark.kwargs.get("reason", "")
            if reason.startswith(REASON_PREFIX) and reason[len(REASON_PREFIX):] not in headings:
                raise pytest.UsageError(f"{item.nodeid}: no issues.md entry '## {reason[len(REASON_PREFIX):]}'")


@pytest.fixture
def factory():
    """Persistence factory backed by an in-memory SQLite database."""
    factory = PersistenceFactory()
    factory.config_db("sqlite://")
    return factory


@pytest.fixture
def service(factory):
    """Service backed by the in-memory SQLite factory, with its user set up (id 1)."""
    service = Service(factory, from_db=True)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def clock():
    """A clock the test sets and moves; starts on Monday 2026-03-02 at 09:00."""
    return FixedClock()


@pytest.fixture
def clocked_service(factory, clock):
    """Like `service`, but on the fixed clock."""
    service = Service(factory, clock=clock)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def confirming_service(factory, clock):
    """A service on the fixed clock with confirmations on, as the console and MCP server build it."""
    service = Service(factory, clock=clock, confirmations=True)
    service.set_up_user("Tester")
    return service


@pytest.fixture
def sql_statements(factory):
    """List that collects every SQL statement executed by the service's engine."""
    statements = []

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = factory.engine
    event.listen(engine, "before_cursor_execute", record)
    yield statements
    event.remove(engine, "before_cursor_execute", record)
