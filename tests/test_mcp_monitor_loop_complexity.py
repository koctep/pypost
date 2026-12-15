"""Complexity target of the ``_monitor_loop`` per-check split (PYPOST-1724, AC-1).

Measures the live ``pypost/core/mcp_process_supervisor.py`` with the in-repo gate
(``scripts/check_function_complexity.py``, loaded in-process like
``tests/test_mcp_worker_main_complexity.py``) and asserts the post-refactor shape:
``McpProcessSupervisor._monitor_loop`` at ``CC < 15`` / ``ND <= 3`` with its registry cap
lowered, every qualname added since the frozen 35-name baseline at ``c11d6d1a`` registered
within the epic caps and its own cap, and the PYPOST-1647 kill primitives keeping their caps.
Other over-limit functions of the module (``_check_admission``, ``stop_worker``,
``_apply_ipc_message``, ``_attempt_restart``, ``get_process_rss_mb``) belong to other work and
are not asserted. Behaviour is pinned separately by
``tests/test_mcp_monitor_loop_characterization.py`` and
``tests/test_mcp_supervisor_lock_discipline.py``.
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
MODULE = "pypost/core/mcp_process_supervisor.py"
OWNER = "McpProcessSupervisor."
TARGET = f"{OWNER}_monitor_loop"
CC_LIMIT = 15  # epic PYPOST-1648 target: cc < 15
ND_CAP = 3  # epic PYPOST-1648 target: nd <= 3

# PYPOST-1647 kill primitives and their registered caps at c11d6d1a (cc, nd).
PRIMITIVES = {
    "_escalate_kill": (4, 3),
    "_CondemnedProcesses.__init__": (1, 0),
    "_CondemnedProcesses.__enter__": (1, 0),
    "_CondemnedProcesses.add": (1, 0),
    "_CondemnedProcesses.__exit__": (3, 2),
    "_reap_condemned": (3, 2),
}

# Every def of the module at c11d6d1a (35 qualnames), from
# ``make complexity-report MODULE=pypost/core/mcp_process_supervisor.py``.
_MODULE_LEVEL = ("get_process_rss_mb", "_set_event", *PRIMITIVES)
_SUPERVISOR_MEMBERS = (
    "__init__", "restart_policy", "resource_limits", "heartbeat_policy", "_check_admission",
    "is_restarting", "retry_count", "spawn_worker", "update_tools", "update_variables",
    "send_debug_opcode", "is_alive", "state", "last_error", "_read_reaped", "stop_worker",
    "shutdown", "_send", "_wait_started", "_start_reader", "_stop_reader", "_reader_loop",
    "_apply_ipc_message", "_monitor_loop", "_attempt_restart", "_spawn_restart_process",
    "_handle_restart_failure",
)
BASELINE = frozenset(_MODULE_LEVEL + tuple(OWNER + name for name in _SUPERVISOR_MEMBERS))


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
    """Return ``{qualname: (cc, nd)}`` for every def of the live supervisor module."""
    metrics = _gate().measure_file(REPO_ROOT / MODULE)
    return {m.qualname: (m.cc, m.nd) for m in metrics}


def _own_registry() -> dict[str, tuple[int, int]]:
    """Return ``{qualname: (cc, nd)}`` caps registered for the supervisor module."""
    registry = _gate().load_registry(REGISTRY)
    return {
        key.split("::", 1)[1]: (caps.cc, caps.nd) for key, caps in registry.items()
        if key.startswith(f"{MODULE}::")
    }


def test_baseline_is_frozen_at_35_names() -> None:
    assert len(BASELINE) == 35


def test_target_measures_within_epic_caps() -> None:
    measured = _measured()
    assert TARGET in measured, f"{TARGET} not found in {MODULE}"
    cc, nd = measured[TARGET]

    assert cc < CC_LIMIT and nd <= ND_CAP, (
        f"{TARGET}: CC {cc} (need < {CC_LIMIT}), ND {nd} (need <= {ND_CAP})"
    )


def test_registry_lowers_target_cap() -> None:
    caps = _own_registry().get(TARGET)

    assert caps is not None, f"{TARGET}: no registry entry"
    cc, nd = caps
    assert cc < CC_LIMIT and nd <= ND_CAP, f"{TARGET}: registry cap still {cc} / {nd}"


def test_registry_registers_extracted_helpers_within_caps() -> None:
    measured = _measured()
    own = _own_registry()
    helpers = sorted(name for name in measured if name not in BASELINE)
    problems: list[str] = []

    if not helpers:
        problems.append(f"no helper extracted from {TARGET} (measures {measured.get(TARGET)})")
    for name in helpers:
        (cc, nd), caps = measured[name], own.get(name)
        if cc >= CC_LIMIT or nd > ND_CAP:
            problems.append(f"{name}: CC {cc} / ND {nd} over the epic caps")
        if caps is None:
            problems.append(f"unregistered helper: {name}")
        elif cc > caps[0] or nd > caps[1]:
            problems.append(f"{name}: measured {cc} / {nd} over cap {caps[0]} / {caps[1]}")

    assert problems == [], "registry not updated for PYPOST-1724: " + "; ".join(problems)


def test_kill_primitives_keep_their_caps() -> None:
    measured = _measured()
    own = _own_registry()
    problems: list[str] = []

    for name, frozen in PRIMITIVES.items():
        if own.get(name) != frozen:
            problems.append(f"{name}: registry cap {own.get(name)} != {frozen}")
        if name not in measured:
            problems.append(f"{name}: removed or renamed")
        elif measured[name][0] > frozen[0] or measured[name][1] > frozen[1]:
            problems.append(f"{name}: measured {measured[name]} over cap {frozen}")

    assert problems == [], "PYPOST-1647 primitives changed: " + "; ".join(problems)
