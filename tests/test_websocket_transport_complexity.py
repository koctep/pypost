"""Complexity target of the TLS-error slot split (PYPOST-1719, AC-1).

Measures the live ``pypost/core/qt/websocket_transport.py`` with the in-repo gate
(``scripts/check_function_complexity.py``, loaded in-process like
``tests/test_check_function_complexity.py``) and asserts the post-refactor shape: every
function at ``CC < 15`` / ``ND <= 3``, the ``_on_ssl_errors`` registry cap lowered, and every
extracted helper registered with its measured value within its cap. Behaviour is pinned
separately by ``tests/test_websocket_ssl_errors_characterization.py``.
"""

from __future__ import annotations

import functools
import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.timeout(30)

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_function_complexity.py"
REGISTRY = REPO_ROOT / "function-complexity-caps.toml"
MODULE = "pypost/core/qt/websocket_transport.py"
SLOT = "QtWebSocketTransport._on_ssl_errors"
CC_LIMIT = 15  # epic PYPOST-1648 target: cc < 15
ND_CAP = 3  # epic PYPOST-1648 target: nd <= 3
# Every def of the module at c0ac2d63; all but SLOT are CC <= 5 / ND <= 2 and unregistered.
BASELINE = {
    f"QtWebSocketTransport.{name}"
    for name in (
        "__init__", "_connect_signals", "_on_connected", "_on_disconnected",
        "_on_text_message", "_on_binary_message", "_on_pong", "_on_error_occurred",
        "_on_ssl_errors", "set_listener", "open", "send_text", "send_binary", "ping",
        "close", "abort", "negotiated_subprotocol",
    )
}


@functools.cache
def _gate() -> ModuleType:
    """Load the gate script in-process (same pattern as test_check_function_complexity)."""
    spec = importlib.util.spec_from_file_location("check_function_complexity", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve annotations via sys.modules
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(spec.name, None)
        raise
    return module


def _measured() -> dict[str, tuple[int, int]]:
    """Return ``{qualname: (cc, nd)}`` for every def of the live transport module."""
    metrics = _gate().measure_file(REPO_ROOT / MODULE)
    return {m.qualname: (m.cc, m.nd) for m in metrics}


def _own_registry() -> dict[str, tuple[int, int]]:
    """Return ``{qualname: (cc, nd)}`` caps registered for the transport module."""
    registry = _gate().load_registry(REGISTRY)
    return {
        key.split("::", 1)[1]: (caps.cc, caps.nd) for key, caps in registry.items()
        if key.startswith(f"{MODULE}::")
    }


def test_live_module_functions_within_epic_caps() -> None:
    measured = _measured()
    assert SLOT in measured, f"{SLOT} not found in {MODULE}"

    over = [
        f"{name}: CC {cc} (need < {CC_LIMIT}), ND {nd} (need <= {ND_CAP})"
        for name, (cc, nd) in measured.items()
        if cc >= CC_LIMIT or nd > ND_CAP
    ]

    assert over == [], "functions over the PYPOST-1648 caps: " + "; ".join(over)


def test_registry_lowers_slot_cap() -> None:
    caps = _own_registry().get(SLOT)

    assert caps is not None, f"{SLOT}: no registry entry"
    cc, nd = caps
    assert cc < CC_LIMIT and nd <= ND_CAP, f"{SLOT}: registry cap still {cc} / {nd}"


def test_registry_registers_extracted_helpers_within_caps() -> None:
    measured = _measured()
    own = _own_registry()
    helpers = sorted(name for name in measured if name not in BASELINE)
    problems: list[str] = []

    if not helpers:
        problems.append(f"no helper extracted from {SLOT} (measures {measured.get(SLOT)})")
    for name in helpers:
        caps = own.get(name)
        if caps is None:
            problems.append(f"unregistered helper: {name}")
            continue
        (cc, nd), (cap_cc, cap_nd) = measured[name], caps
        if cc > cap_cc or nd > cap_nd:
            problems.append(f"{name}: measured {cc} / {nd} over cap {cap_cc} / {cap_nd}")

    assert problems == [], "registry not updated for PYPOST-1719: " + "; ".join(problems)
