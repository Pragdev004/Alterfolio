"""Feature 020: the ingestion libraries live behind ports. AST checks, no network, no libraries needed."""

import ast
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

# library -> the only files allowed to import it (relative to app/ or scripts/)
OWNERS = {
    "casparser": {("providers", "cas", "casparser_adapter.py")},
    "casparser_isin": {("providers", "cas", "casparser_adapter.py")},
    "yfinance": {("providers", "fundamentals", "yfinance_adapter.py"), ("scripts", "fetch_fundamentals.py")},
    "jugaad_data": {("scripts", "fetch_reference.py"), ("scripts", "fetch_fundamentals.py")},
    "pandas": {("providers", "fundamentals", "yfinance_adapter.py"), ("scripts", "fetch_fundamentals.py"), ("scripts", "fetch_reference.py")},
}
PORTS = ("app.providers.cas.port", "app.providers.fundamentals.port")
ADAPTERS = ("app.providers.cas.casparser_adapter", "app.providers.fundamentals.yfinance_adapter")


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and not node.level:
            found.add(node.module or "")
    return found


def _all():
    for path in sorted(APP.rglob("*.py")):
        yield path.relative_to(APP).parts, path
    for path in sorted(SCRIPTS.glob("*.py")):
        yield ("scripts", path.name), path


def test_each_ingestion_library_is_imported_only_by_its_owner_files():
    for rel, path in _all():
        for name in _imports(path):
            top = name.split(".")[0]
            if top in OWNERS:
                assert rel in OWNERS[top], f"{'/'.join(rel)} imports {name}"


def test_services_see_ports_never_adapters_and_lower_layers_see_neither():
    for path in sorted(APP.rglob("*.py")):
        rel = path.relative_to(APP).parts
        for name in _imports(path):
            if name.startswith(ADAPTERS):
                assert rel == ("api", "main.py"), f"{'/'.join(rel)} imports the concrete adapter {name}"
            if name.startswith(PORTS):
                assert rel[0] in ("services", "api", "providers"), f"{'/'.join(rel)} imports {name}"


def test_ports_import_only_the_standard_library_and_the_app():
    for name in ("cas", "fundamentals"):
        port = APP / "providers" / name / "port.py"
        if not port.exists():
            continue
        for imp in _imports(port):
            assert imp.split(".")[0] in sys.stdlib_module_names | {"app"}, f"{name}/port.py imports {imp}"
