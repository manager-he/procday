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
