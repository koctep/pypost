"""Complexity target of the ``_McpServerEditor.__init__`` split (PYPOST-1722, AC-1).

Measures the live ``pypost/ui/dialogs/mcp_servers_dialog.py`` with the in-repo gate
(``scripts/check_function_complexity.py``, loaded in-process like
``tests/test_mcp_registry_reconcile_complexity.py``) and asserts the post-refactor shape:
``_McpServerEditor.__init__`` at ``CC < 15`` / ``ND <= 3`` with its registry cap lowered, every
qualname added since the frozen 58-name baseline at ``eb78876b`` registered within its cap, and
the new helpers placed as one block directly after ``__init__`` (FR-1, NFR-4). Other
over-limit functions of the module belong to other work and are not asserted; "only this
child's registry keys" (FR-13) stays a review check. Behaviour is pinned separately by
``tests/test_mcp_server_editor_construction_characterization.py``.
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
MODULE = "pypost/ui/dialogs/mcp_servers_dialog.py"
OWNER = "_McpServerEditor."
TARGET = f"{OWNER}__init__"
NEXT_EXISTING = f"{OWNER}_mark_copy_closed"
CC_LIMIT = 15  # epic PYPOST-1648 target: cc < 15
ND_CAP = 3  # epic PYPOST-1648 target: nd <= 3

# Every def of the module at eb78876b (58 qualnames), from
# ``make complexity-report MODULE=pypost/ui/dialogs/mcp_servers_dialog.py``.
_DIALOG_MEMBERS = (
    "__init__", "_build_ui", "refresh", "_builtin_collection_description",
    "_library_collection_description", "_selected", "_add", "_edit", "_operate",
    "_remove_selected", "_show_activity", "_show_tools", "_log_save_failure", "_show_error",
    "_save_configuration",
)
_BUTTON_MEMBERS = ("__init__", "setVisible", "isVisible")
_EDITOR_MEMBERS = (
    "__init__", "_mark_copy_closed", "_copy_context", "_refresh_copy_action",
    "_create_paired_environment", "_create_paired_environment.<locals>.completed",
    "_on_environment_changed", "_on_server_type_changed", "_on_collection_source_changed",
    "_on_library_changed", "_begin_library_listing", "_on_libraries_loaded",
    "prepare_library_collections", "_on_library_collections_loaded", "_on_library_error",
    "cancel_library_preparation", "_cancel_library_discovery", "reject",
    "_replace_library_selections", "_selection_identity", "_on_library_collection_changed",
    "_on_library_profile_changed", "_library_variables_widget_visible", "_variable_value",
    "_populate_library_environment", "library_selection", "library_handoff",
    "_library_overlay_candidate", "_update_configure_variables_button_state",
    "_create_variable_wizard", "_launch_variable_wizard", "_on_configure_variables_clicked",
    "_sync_wizard_results_to_overlay", "_parse_headers", "_select_data",
    "_conflicting_server_for_port", "_port_conflict_message", "_on_port_changed",
    "_accept_if_complete", "configuration",
)
BASELINE = frozenset(
    tuple("McpServersDialog." + name for name in _DIALOG_MEMBERS)
    + tuple("_ConfigureVariablesButton." + name for name in _BUTTON_MEMBERS)
    + tuple(OWNER + name for name in _EDITOR_MEMBERS)
)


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


def _measured_in_order() -> list[tuple[str, int, int]]:
    """Return ``(qualname, cc, nd)`` for every def of the live module, in source order."""
    return [(m.qualname, m.cc, m.nd) for m in _gate().measure_file(REPO_ROOT / MODULE)]


def _measured() -> dict[str, tuple[int, int]]:
    return {name: (cc, nd) for name, cc, nd in _measured_in_order()}


def _own_registry() -> dict[str, tuple[int, int]]:
    """Return ``{qualname: (cc, nd)}`` caps registered for the dialog module."""
    registry = _gate().load_registry(REGISTRY)
    return {
        key.split("::", 1)[1]: (caps.cc, caps.nd) for key, caps in registry.items()
        if key.startswith(f"{MODULE}::")
    }


def test_baseline_is_frozen_at_58_names() -> None:
    assert len(BASELINE) == 58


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

    assert problems == [], "registry not updated for PYPOST-1722: " + "; ".join(problems)


def test_helpers_placed_as_one_block_after_init() -> None:
    order = [name for name, _cc, _nd in _measured_in_order()]
    assert TARGET in order and NEXT_EXISTING in order, f"{TARGET} / {NEXT_EXISTING} missing"
    start, stop = order.index(TARGET) + 1, order.index(NEXT_EXISTING)
    new = [name for name in order if name not in BASELINE]

    assert new, f"no helper extracted from {TARGET}"
    assert order[start:stop] == new, (
        f"new qualnames {new} must sit directly between {TARGET} and {NEXT_EXISTING}; "
        f"found {order[start:stop]}"
    )
