"""The three programs and their shared composition root: flags, where data and logs go, and the safety
settings each one must start with (confirmations on for console and MCP, the web app on localhost only)."""

import importlib
import logging

import pytest

from procday import bootstrap
from procday.bootstrap import MODEL_ENV, build_assistant, build_service, setup_logging
from procday.domain.kinds import TASK
from procday.presentation.mcp import server as mcp_server
from procday.presentation.web import server as web_server

# procday/__init__.py exports a main() function that shadows the module of the same name.
console_main = importlib.import_module("procday.main")


@pytest.fixture
def started(monkeypatch, tmp_path):
    """Stubs the parts that would block or touch the home folder, and records how each program starts."""
    seen = {}
    monkeypatch.setattr(bootstrap, "DATA_DIR", tmp_path)

    def fake_build_service(db_path=None, *, dev=False, confirmations=False):
        seen.update(db_path=db_path, dev=dev, confirmations=confirmations)
        return build_service(tmp_path / "test.db" if not dev else None, dev=dev, data_dir=tmp_path,
                             confirmations=confirmations)

    for module in (console_main, mcp_server, web_server):
        monkeypatch.setattr(module, "build_service", fake_build_service)
        monkeypatch.setattr(module, "setup_logging", lambda: None)
    return seen


def test_dev_cannot_be_combined_with_a_database_path(tmp_path):
    with pytest.raises(ValueError):
        build_service(tmp_path / "x.db", dev=True)
    for program in (console_main.main, web_server.main, mcp_server.main):
        with pytest.raises(SystemExit):
            program(["--dev", "--db", str(tmp_path / "x.db")])


def test_a_database_file_and_its_folder_are_created(tmp_path):
    service = build_service(tmp_path / "nested" / "deeper" / "procday.db")
    service.set_up_user("Ada")
    assert (tmp_path / "nested" / "deeper" / "procday.db").is_file()


def test_the_default_database_lives_in_the_data_folder(tmp_path):
    build_service(data_dir=tmp_path).set_up_user("Ada")
    assert (tmp_path / "procday.db").is_file()


def test_dev_mode_starts_with_a_dev_user_and_sample_data_in_memory(tmp_path):
    service = build_service(dev=True, data_dir=tmp_path)
    assert service.user().name == "Dev user"
    assert service.list(TASK, include_undated=True)
    assert not (tmp_path / "procday.db").exists()


def test_logs_go_to_the_data_folder_and_never_to_the_terminal(tmp_path, capsys):
    try:
        setup_logging(tmp_path / "logs")
        logging.getLogger("procday").info("hello from the test")
        assert "hello from the test" in (tmp_path / "logs" / "procday.log").read_text()
        assert capsys.readouterr().out == ""
    finally:
        from procday.logging.logging import setup_applevel_logger
        from tests.conftest import LOG_FILE
        setup_applevel_logger(file_name=LOG_FILE, console=False)


def test_there_is_no_assistant_without_a_model(monkeypatch):
    monkeypatch.delenv(MODEL_ENV, raising=False)
    assert build_assistant(build_service(dev=True)) is None


def test_the_model_can_come_from_the_environment(monkeypatch):
    monkeypatch.setenv(MODEL_ENV, "ollama/test-model")
    assistant = build_assistant(build_service(dev=True))
    assert assistant is not None and assistant._model._model == "ollama/test-model"


def test_the_console_starts_with_confirmations_on(started, monkeypatch):
    runs = []
    monkeypatch.setattr(console_main.ConsoleApp, "run", lambda self: runs.append(self))
    console_main.main(["--dev"])
    assert started == {"db_path": None, "dev": True, "confirmations": True}
    assert runs and runs[0].dev_mode


def test_the_mcp_server_starts_with_confirmations_on(started, monkeypatch):
    served = []
    monkeypatch.setattr(mcp_server.FastMCP, "run", lambda self, *args, **kwargs: served.append(self))
    mcp_server.main(["--dev"])
    assert started["confirmations"] is True and served


def test_the_mcp_server_refuses_to_start_before_the_user_is_set_up(started, monkeypatch):
    monkeypatch.setattr(mcp_server.FastMCP, "run", lambda self, *args, **kwargs: pytest.fail("served"))
    with pytest.raises(SystemExit):
        mcp_server.main([])


def test_the_web_app_listens_on_localhost_only(started, monkeypatch, capsys):
    listened = {}
    monkeypatch.setattr(web_server.uvicorn, "run", lambda app, **options: listened.update(options))
    web_server.main(["--dev", "--port", "8123", "--frontend", "no-such-frontend"])
    assert listened == {"host": "127.0.0.1", "port": 8123}
    assert "No built frontend" in capsys.readouterr().out


def test_frontend_choice_cannot_escape_through_a_name(tmp_path):
    """A name that is not a folder is looked up under web/frontends/; it is a plain path segment."""
    chosen = web_server.frontend_dir("../../../etc")
    assert chosen == web_server.FRONTENDS_DIR / "../../../etc"
    assert not (chosen / "index.html").is_file()


def test_the_web_app_starts_with_confirmations_on(started, monkeypatch):
    monkeypatch.setattr(web_server.uvicorn, "run", lambda app, **options: None)
    web_server.main(["--dev", "--frontend", "no-such-frontend"])
    assert started["confirmations"] is True
