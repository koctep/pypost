"""Complexity target of the ``reconcile_references`` per-kind split (PYPOST-1721, AC-1).

Measures the live ``pypost/core/mcp_server_registry.py`` with the in-repo gate
(``scripts/check_function_complexity.py``, loaded in-process like
``tests/test_mcp_worker_main_complexity.py``) and asserts the post-refactor shape:
``MCPServerRegistry.reconcile_references`` at ``CC < 15`` / ``ND <= 3`` with its registry cap
lowered, and every qualname added since the frozen 72-name baseline at ``117eeeb5`` registered
within its cap. Other over-limit functions of the module (``stop``, ``refresh_collection``,
``_reconfigure_process``, ``_validate_replacement_references``) belong to other work and are
not asserted. ``_missing_reference`` must still exist (FR-1); "untouched" and "only this
child's registry keys" (FR-11) stay review checks. Behaviour is pinned separately by
``tests/test_mcp_registry_reconcile_characterization.py``.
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
MODULE = "pypost/core/mcp_server_registry.py"
OWNER = "MCPServerRegistry."
TARGET = f"{OWNER}reconcile_references"
EXISTING_HELPER = f"{OWNER}_missing_reference"
CC_LIMIT = 15  # epic PYPOST-1648 target: cc < 15
ND_CAP = 3  # epic PYPOST-1648 target: nd <= 3

# Every def of the module at 117eeeb5 (72 qualnames), from
# ``make complexity-report MODULE=pypost/core/mcp_server_registry.py``.
_ADAPTER_MEMBERS = (
    "_BundledLibraryAdapter.__init__",
    "_BundledLibraryAdapter.get_connection",
    "_BundledLibraryAdapter.resolve_path",
)
_REGISTRY_MEMBERS = (
    "__init__", "restart_policy", "resource_limits", "heartbeat_policy", "get", "get_config",
    "upsert", "install", "configuration", "clear", "snapshot", "restore_snapshot",
    "_require_process_cleanup_complete", "install_library_candidate",
    "validate_library_candidate", "start_enabled", "start", "stop", "stop_all",
    "stop_all.<locals>._worker_stop", "reconfigure", "_reconfigure", "_matches_collection",
    "_merge_workspace_variables", "refresh_collection",
    "refresh_collection.<locals>.supply_vars", "refresh_collection.<locals>.supply_hidden",
    "refresh_collection.<locals>.supply_overridable", "reconcile_references",
    "refresh_environment", "refresh_environment.<locals>.supply_variables",
    "refresh_environment.<locals>.supply_hidden_keys",
    "refresh_environment.<locals>.supply_overridable_keys", "remove", "is_running",
    "manager_for", "_on_worker_activity", "activity_entries", "runner_for", "status",
    "list_statuses", "list_configurations", "wait_for_state", "_refresh_async_failure",
    "_configuration", "_runtime_inputs", "_ordinary_library_collection_resolves",
    "_missing_reference", "_start_manager", "_complete_reconfiguration",
    "_watch_reconfiguration", "_rollback_reconfiguration", "_validate_available_port",
    "_validate_replacement_references", "_detect_address_family", "_validate_os_port",
    "_reconfigure_process", "_reclaim_process_candidate", "_start_process_runner",
    "_on_worker_unexpected_exit", "_on_worker_restarting", "_handle_worker_restarting",
    "_on_worker_restarted", "_handle_worker_restarted", "_handle_worker_unexpected_exit",
    "_new_manager", "_new_manager.<locals>.on_status_changed", "_set_status",
    "_publish_instance_metrics",
)
BASELINE = frozenset(_ADAPTER_MEMBERS + tuple(OWNER + name for name in _REGISTRY_MEMBERS))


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
    """Return ``{qualname: (cc, nd)}`` for every def of the live registry module."""
    metrics = _gate().measure_file(REPO_ROOT / MODULE)
    return {m.qualname: (m.cc, m.nd) for m in metrics}


def _own_registry() -> dict[str, tuple[int, int]]:
    """Return ``{qualname: (cc, nd)}`` caps registered for the registry module."""
    registry = _gate().load_registry(REGISTRY)
    return {
        key.split("::", 1)[1]: (caps.cc, caps.nd) for key, caps in registry.items()
        if key.startswith(f"{MODULE}::")
    }


def test_baseline_is_frozen_at_72_names() -> None:
    assert len(BASELINE) == 72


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

    assert problems == [], "registry not updated for PYPOST-1721: " + "; ".join(problems)


def test_existing_missing_reference_helper_kept() -> None:
    assert EXISTING_HELPER in _measured(), f"{EXISTING_HELPER} removed or renamed (FR-1)"
