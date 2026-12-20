"""Enforce shared ownership of library message boxes."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.timeout(10)


def test_library_dialogs_delegate_message_boxes():
    path = Path(__file__).resolve().parents[1] / "pypost/ui/dialogs/library_dialogs.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    references = {
        node.lineno for node in ast.walk(tree)
        if (isinstance(node, ast.alias) and node.name.split(".")[-1] == "QMessageBox")
        or (isinstance(node, ast.Name) and node.id == "QMessageBox")
        or (isinstance(node, ast.Attribute) and node.attr == "QMessageBox")
    }
    assert not references, f"Direct QMessageBox references at lines {sorted(references)}"
