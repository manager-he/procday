import ast
from pathlib import Path

SOURCE = Path(__file__).parents[2] / "src" / "procday"


def imported_modules(package: str):
    for path in (SOURCE / package).rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    yield path, alias.name
            elif isinstance(node, ast.ImportFrom):
                yield path, node.module or ""


def test_presentation_does_not_import_storage_layers():
    for path, name in imported_modules("presentation"):
        assert not name.startswith(("procday.persistence", "procday.database")), path


def test_service_depends_only_on_persistence_interfaces():
    for path, name in imported_modules("service"):
        if name.startswith("procday.persistence"):
            assert name == "procday.persistence.interface", (path, name)
        assert not name.startswith("procday.database"), path
        assert not name.startswith("sqlalchemy"), path


def test_console_and_web_do_not_import_each_other():
    for path, name in imported_modules("presentation/web"):
        assert not name.startswith("procday.presentation.console"), path
    for path, name in imported_modules("presentation/console"):
        assert not name.startswith("procday.presentation.web"), path


def test_service_depends_only_on_the_model_interface():
    for path, name in imported_modules("service"):
        if name.startswith("procday.llm"):
            assert name == "procday.llm.interface", (path, name)
        assert not name.startswith(("litellm", "openai")), path


def test_presentation_does_not_import_model_adapters():
    for path, name in imported_modules("presentation"):
        assert not name.startswith(("procday.llm", "litellm", "openai")), path


def test_mcp_is_its_own_front_end():
    for path, name in imported_modules("presentation/mcp"):
        assert not name.startswith(("procday.presentation.console", "procday.presentation.web")), path
    for front_end in ("presentation/console", "presentation/web"):
        for path, name in imported_modules(front_end):
            assert not name.startswith(("procday.presentation.mcp", "fastmcp")), path


def test_the_app_logger_can_also_write_to_stdout(capsys):
    """Only scripts and tests use the console handler; the programs log to their file only."""
    import logging

    from procday.logging.logging import setup_applevel_logger
    from tests.conftest import LOG_FILE

    try:
        setup_applevel_logger("procday-test-console", console=True).info("to stdout")
        assert "to stdout" in capsys.readouterr().out
    finally:
        logging.getLogger("procday-test-console").handlers.clear()
        setup_applevel_logger(file_name=LOG_FILE, console=False)
