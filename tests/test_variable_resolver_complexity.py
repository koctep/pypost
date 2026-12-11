"""Complexity target of the resolver split (PYPOST-1718, AC-1) — red until Step 4.

Measures the live ``pypost/core/variable_resolver.py`` with the in-repo gate
(``scripts/check_function_complexity.py``, loaded in-process like
``tests/test_check_function_complexity.py``) and asserts the post-refactor shape:
every in-scope function at ``CC < 15`` / ``ND <= 3``, no ``resolve.<locals>`` closures, and
the registry lowered and extended to match. Behaviour is pinned separately by
``tests/test_variable_resolver_characterization.py``.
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
MODULE = "pypost/core/variable_resolver.py"
RESOLVE = "LibraryVariableResolver.resolve"
LOCALS_PREFIX = f"{RESOLVE}.<locals>."
CC_LIMIT = 15  # epic PYPOST-1648 target: cc < 15
ND_CAP = 3  # epic PYPOST-1648 target: nd <= 3
# Out of scope for PYPOST-1718 (measures CC 15 / ND 3); not extracted, not registered.
OUT_OF_SCOPE = {"resolve_detailed_variables"}
# Not registered today and not extracted by PYPOST-1718 (both CC 1 / ND 0).
UNREGISTERED = OUT_OF_SCOPE | {
    "resolve_effective_variables",
    "LibraryVariableResolver.resolve_context",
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
    """Return ``{qualname: (cc, nd)}`` for every def of the live resolver module."""
    metrics = _gate().measure_file(REPO_ROOT / MODULE)
    return {m.qualname: (m.cc, m.nd) for m in metrics}


def test_live_module_functions_within_epic_caps() -> None:
    measured = _measured()
    assert RESOLVE in measured, f"{RESOLVE} not found in {MODULE}"

    over = [
        f"{name}: CC {cc} (need < {CC_LIMIT}), ND {nd} (need <= {ND_CAP})"
        for name, (cc, nd) in measured.items()
        if name not in OUT_OF_SCOPE and (cc >= CC_LIMIT or nd > ND_CAP)
    ]

    assert over == [], "functions over the PYPOST-1648 caps: " + "; ".join(over)


def test_live_module_has_no_resolve_closures() -> None:
    closures = sorted(name for name in _measured() if name.startswith(LOCALS_PREFIX))

    assert closures == [], f"nested defs still inside {RESOLVE}: {closures}"


def test_registry_lowered_and_registers_extracted_helpers() -> None:
    registry = _gate().load_registry(REGISTRY)
    own = {
        key.split("::", 1)[1]: caps for key, caps in registry.items()
        if key.startswith(f"{MODULE}::")
    }
    problems: list[str] = []

    resolve_caps = own.get(RESOLVE)
    if resolve_caps is None:
        problems.append(f"{RESOLVE}: no registry entry")
    elif resolve_caps.cc >= CC_LIMIT or resolve_caps.nd > ND_CAP:
        problems.append(f"{RESOLVE}: registry cap {resolve_caps.cc} / {resolve_caps.nd}")
    problems.extend(
        f"stale closure key: {name}" for name in sorted(own) if name.startswith(LOCALS_PREFIX)
    )
    problems.extend(
        f"unregistered helper: {name}"
        for name in sorted(_measured())
        if name not in UNREGISTERED and name not in own
    )

    assert problems == [], "registry not updated for PYPOST-1718: " + "; ".join(problems)
