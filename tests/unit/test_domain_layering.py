"""Unit test: the domain layer must not depend on DB or transport layers."""

from __future__ import annotations

import ast
from pathlib import Path

DOMAIN_DIR = Path(__file__).resolve().parents[2] / "src" / "app" / "domain"
FORBIDDEN_TOP_LEVEL = {"sqlalchemy", "aiogram", "fastapi", "httpx", "asyncpg"}


def _is_forbidden(module: str) -> bool:
    if module.split(".")[0] in FORBIDDEN_TOP_LEVEL:
        return True
    return module == "app.db" or module.startswith("app.db.")


def _imported_modules(tree: ast.AST) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


def test_domain_modules_do_not_import_db_or_transport_layers() -> None:
    paths = sorted(DOMAIN_DIR.glob("*.py"))
    assert paths, "domain package must contain modules"

    violations: list[str] = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for module in _imported_modules(tree):
            if _is_forbidden(module):
                violations.append(f"{path.name}: {module}")

    assert violations == []
