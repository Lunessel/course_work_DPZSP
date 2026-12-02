import ast
from pathlib import Path

FORBIDDEN = {"fastapi", "sqlalchemy", "pydantic", "httpx"}
OUTER_LAYERS = ("app.infrastructure", "app.services", "app.api")
DOMAIN = Path(__file__).parents[2] / "app" / "domain"


def imported_modules(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield node.module or ""


def test_domain_has_no_framework_imports():
    files = list(DOMAIN.rglob("*.py"))
    assert files
    for path in files:
        for name in imported_modules(path):
            assert name.split(".")[0] not in FORBIDDEN, path
            assert not name.startswith(OUTER_LAYERS), path
