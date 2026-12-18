"""Keep MCP server dialog constructors small (PYPOST-1750)."""

from inspect import signature

import pytest

from pypost.ui.dialogs.mcp_servers_dialog import McpServersDialog, _McpServerEditor


@pytest.mark.timeout(10)
@pytest.mark.parametrize("dialog", [McpServersDialog, _McpServerEditor])
def test_mcp_dialog_input_limit(dialog: type) -> None:
    inputs = [p for name, p in signature(dialog.__init__).parameters.items() if name != "self"]
    variadic = [p.name for p in inputs if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD)]
    assert not variadic, f"{dialog.__name__} hides inputs in {variadic}"
    assert len(inputs) <= 7, f"{dialog.__name__} takes {len(inputs)} inputs"
