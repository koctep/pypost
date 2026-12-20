"""Enforce the repository ceiling and reviewed last-resort exception boundaries."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.timeout(60)

PACKAGE = Path(__file__).resolve().parents[1] / "pypost"
LIMITS = {
    "core/mcp_server_registry.py": 10,
    "ui/presenters/library_presenter.py": 14,
    "core/mcp_process_supervisor.py": 13,
    "core/qt/websocket_transport.py": 0,
    "ui/mcp_persistence_transaction.py": 10,
}


def test_broad_exception_boundaries():
    total = 0
    for path in PACKAGE.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        handlers = [
            node for node in ast.walk(ast.parse(source, filename=str(path)))
            if isinstance(node, ast.ExceptHandler)
            and isinstance(node.type, ast.Name) and node.type.id == "Exception"
        ]
        total += len(handlers)
        module = path.relative_to(PACKAGE).as_posix()
        if module not in LIMITS:
            continue
        assert len(handlers) <= LIMITS[module], module
        lines = source.splitlines()
        for handler in handlers:
            reason = lines[handler.lineno - 2].strip()
            prefix = "# Last-resort boundary: "
            assert reason.startswith(prefix) and reason[len(prefix):].strip(), (
                module, handler.lineno
            )
    assert total <= 204
