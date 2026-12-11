"""Complexity target of the ``worker_main`` dispatch split (PYPOST-1720, AC-1).

Measures the live ``pypost/core/mcp_worker_process.py`` with the in-repo gate
(``scripts/check_function_complexity.py``, loaded in-process like
``tests/test_check_function_complexity.py``) and asserts the post-refactor shape: every
function at ``CC < 15`` / ``ND <= 3``, the ``worker_main`` registry cap lowered, the
``worker_main.<locals>._send_ipc`` closure and key gone, and every extracted helper
registered with its measured value within its cap. Behaviour is pinned separately by
``tests/test_mcp_worker_main_characterization.py``.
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
MODULE = "pypost/core/mcp_worker_process.py"
ENTRY = "worker_main"
LOCALS = f"{ENTRY}.<locals>."
CC_LIMIT = 15  # epic PYPOST-1648 target: cc < 15
ND_CAP = 3  # epic PYPOST-1648 target: nd <= 3
# Every def of the module at 3632f8e5; all but ENTRY are CC <= 4 / ND <= 2.
BASELINE = {
    "_debug_ipc_allowed",
    "_SnapshotStore.__init__",
    "_SnapshotStore.update",
    "_run_uvicorn",
    "_run_uvicorn.<locals>.startup_with_notify",
    ENTRY,
    f"{LOCALS}_send_ipc",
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
    """Return ``{qualname: (cc, nd)}`` for every def of the live worker module."""
    metrics = _gate().measure_file(REPO_ROOT / MODULE)
    return {m.qualname: (m.cc, m.nd) for m in metrics}


def _own_registry() -> dict[str, tuple[int, int]]:
    """Return ``{qualname: (cc, nd)}`` caps registered for the worker module."""
    registry = _gate().load_registry(REGISTRY)
    return {
        key.split("::", 1)[1]: (caps.cc, caps.nd) for key, caps in registry.items()
        if key.startswith(f"{MODULE}::")
    }


def test_live_module_functions_within_epic_caps() -> None:
    measured = _measured()
    assert ENTRY in measured, f"{ENTRY} not found in {MODULE}"

    over = [
        f"{name}: CC {cc} (need < {CC_LIMIT}), ND {nd} (need <= {ND_CAP})"
        for name, (cc, nd) in measured.items()
        if cc >= CC_LIMIT or nd > ND_CAP
    ]

    assert over == [], "functions over the PYPOST-1648 caps: " + "; ".join(over)


def test_registry_lowers_entry_cap_and_drops_closure_keys() -> None:
    own = _own_registry()
    caps = own.get(ENTRY)
    stale_keys = sorted(name for name in own if name.startswith(LOCALS))
    nested = sorted(name for name in _measured() if name.startswith(LOCALS))

    assert caps is not None, f"{ENTRY}: no registry entry"
    cc, nd = caps
    assert cc < CC_LIMIT and nd <= ND_CAP, f"{ENTRY}: registry cap still {cc} / {nd}"
    assert stale_keys == [], f"closure keys still registered: {stale_keys}"
    assert nested == [], f"closures still defined in {ENTRY}: {nested}"


def test_registry_registers_extracted_helpers_within_caps() -> None:
    measured = _measured()
    own = _own_registry()
    helpers = sorted(name for name in measured if name not in BASELINE)
    problems: list[str] = []

    if not helpers:
        problems.append(f"no helper extracted from {ENTRY} (measures {measured.get(ENTRY)})")
    for name in helpers:
        caps = own.get(name)
        if caps is None:
            problems.append(f"unregistered helper: {name}")
            continue
        (cc, nd), (cap_cc, cap_nd) = measured[name], caps
        if cc > cap_cc or nd > cap_nd:
            problems.append(f"{name}: measured {cc} / {nd} over cap {cap_cc} / {cap_nd}")

    assert problems == [], "registry not updated for PYPOST-1720: " + "; ".join(problems)
