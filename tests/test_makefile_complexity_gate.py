"""Make-level contract of the per-function complexity gate (PYPOST-1717).

The script's exact 0 / 1 / 2 exit contract is covered in
``tests/test_check_function_complexity.py``. GNU make reports any recipe failure as exit 2, so
these tests assert only success vs failure (``!= 0``), as ``test_makefile_test_lint_gate.py``
does, plus the Makefile, CI, and ``AGENTS.md`` wiring.
"""

from __future__ import annotations

import re
import shlex
import shutil
import sys
from pathlib import Path

import pytest

from tests.helpers.ci_workflow_yaml import workflow_job_block
from tests.makefile_contract_helpers import makefile_target_help_comment
from tests.makefile_test_helpers import (
    MAKEFILE,
    MARKER_NAME,
    MARKER_REL,
    REPO_ROOT,
    _combined_output,
    _prerequisites,
    _run_make,
)

pytestmark = pytest.mark.timeout(60)

MAKE_TIMEOUT_S = 20
GATE_TARGETS = ("check-complexity", "complexity-report")
SCRIPT = REPO_ROOT / "scripts" / "check_function_complexity.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "test.yml"
AGENTS = REPO_ROOT / "AGENTS.md"
COMPLEXITY_STEP = "run: make check-complexity"

MODULE_SOURCE = """\
def branchy(a, b):
    if a:
        if b:
            return 1
    return 0
"""


def _registry(cc: int, nd: int, qualname: str = "branchy") -> str:
    """Render a one-entry registry for ``pypost/m.py::<qualname>``."""
    return f'schema = 1\n\n[functions."pypost/m.py::{qualname}"]\ncc = {cc}\nnd = {nd}\n'


@pytest.fixture
def gate_workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Copied Makefile + gate script, temp registry, tiny module, satisfied bare-venv marker."""
    shutil.copy(MAKEFILE, tmp_path / "Makefile")
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    if SCRIPT.is_file():
        shutil.copy(SCRIPT, scripts / SCRIPT.name)
    production = tmp_path / "pypost"
    production.mkdir()
    (production / "m.py").write_text(MODULE_SOURCE, encoding="utf-8")
    (tmp_path / "function-complexity-caps.toml").write_text(_registry(3, 2), encoding="utf-8")
    venv_bin = tmp_path / ".venv" / "bin"
    venv_bin.mkdir(parents=True)
    python = venv_bin / "python"
    python.write_text(
        f"#!/bin/sh\nexec {shlex.quote(sys.executable)} \"$@\"\n", encoding="utf-8",
    )
    python.chmod(0o755)
    (tmp_path / ".venv" / MARKER_NAME).touch()
    monkeypatch.setenv("PIP_NO_INDEX", "1")
    monkeypatch.delenv("MODULE", raising=False)
    return tmp_path


# --- Make-level pass / fail (FR-3, FR-4, NFR-3) -------------------------------------------


def test_check_complexity_within_caps_succeeds(gate_workspace: Path) -> None:
    result = _run_make(gate_workspace, "check-complexity", timeout=MAKE_TIMEOUT_S)
    output = _combined_output(result)
    assert result.returncode == 0, output
    assert "check-complexity: 1 entries checked, 0 violations" in output
    assert "pip install" not in output


@pytest.mark.parametrize(
    ("registry", "line"),
    [
        pytest.param(_registry(2, 2), "pypost/m.py::branchy: CC 3 exceeds cap 2", id="cc"),
        pytest.param(_registry(3, 1), "pypost/m.py::branchy: ND 2 exceeds cap 1", id="nd"),
        pytest.param(
            _registry(3, 2, qualname="gone"), "pypost/m.py::gone: not found", id="not-found",
        ),
    ],
)
def test_check_complexity_violation_fails(gate_workspace: Path, registry: str, line: str) -> None:
    (gate_workspace / "function-complexity-caps.toml").write_text(registry, encoding="utf-8")
    result = _run_make(gate_workspace, "check-complexity", timeout=MAKE_TIMEOUT_S)
    output = _combined_output(result)
    assert result.returncode != 0, output
    assert line in output
    assert "pip install" not in output


def test_check_complexity_malformed_registry_fails(gate_workspace: Path) -> None:
    (gate_workspace / "function-complexity-caps.toml").write_text("schema = 1\n", encoding="utf-8")
    result = _run_make(gate_workspace, "check-complexity", timeout=MAKE_TIMEOUT_S)
    output = _combined_output(result)
    assert result.returncode != 0, output
    assert "check-complexity: error:" in output


def test_complexity_report_prints_module_rows(gate_workspace: Path) -> None:
    result = _run_make(
        gate_workspace, "complexity-report", "MODULE=pypost/m.py", timeout=MAKE_TIMEOUT_S,
    )
    output = _combined_output(result)
    assert result.returncode == 0, output
    rows = [line.split() for line in result.stdout.splitlines()]
    assert ["qualname", "LOC", "CC", "ND"] in rows
    assert ["branchy", "5", "3", "2"] in rows
    assert "pip install" not in output


def test_complexity_report_without_module_fails(gate_workspace: Path) -> None:
    result = _run_make(gate_workspace, "complexity-report", timeout=MAKE_TIMEOUT_S)
    output = _combined_output(result)
    assert result.returncode != 0, output
    assert "MODULE is required" in output


def test_make_help_lists_gate_targets(gate_workspace: Path) -> None:
    result = _run_make(gate_workspace, "help", timeout=MAKE_TIMEOUT_S)
    assert result.returncode == 0, _combined_output(result)
    for target in GATE_TARGETS:
        assert target in result.stdout


# --- Makefile wiring (FR-8, AC-3, NFR-3) --------------------------------------------------


def test_check_gains_only_check_complexity(gate_workspace: Path) -> None:
    prereqs = _prerequisites(gate_workspace, "check")
    assert prereqs == ["lint", "check-complexity", "test", "verify-ai-tasks"]


@pytest.mark.parametrize("target", GATE_TARGETS)
def test_gate_targets_need_only_the_bare_venv(gate_workspace: Path, target: str) -> None:
    prereqs = _prerequisites(gate_workspace, target)
    assert prereqs == [MARKER_REL]
    for heavier in ("venv-test", "venv-otel", "install"):
        assert heavier not in prereqs


def _phony_targets(makefile_text: str) -> set[str]:
    """Return the targets of the (possibly continued) ``.PHONY`` declaration."""
    match = re.search(r"^\.PHONY:((?:.*\\\n)*.*)$", makefile_text, flags=re.MULTILINE)
    assert match, "Makefile has no .PHONY declaration"
    return set(match.group(1).replace("\\\n", " ").split())


@pytest.mark.parametrize("target", GATE_TARGETS)
def test_gate_targets_are_phony_with_help(target: str) -> None:
    text = MAKEFILE.read_text(encoding="utf-8")
    assert target in _phony_targets(text)
    assert makefile_target_help_comment(text, target)


# --- CI and documentation wiring (FR-8, FR-9) ---------------------------------------------


def _step_index(steps: list[str], needle: str) -> int:
    """Return the index of the only CI step containing ``needle``."""
    matches = [index for index, step in enumerate(steps) if needle in step]
    assert len(matches) == 1, f"expected exactly one CI step containing {needle!r}"
    return matches[0]


def test_ci_test_job_runs_gate_right_after_lint() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    block = workflow_job_block(text, "test", workflow_path=WORKFLOW)
    steps = re.split(r"^ {6}- ", block, flags=re.MULTILINE)[1:]
    lint = _step_index(steps, "name: Run lint")
    gate = _step_index(steps, COMPLEXITY_STEP)
    tests = _step_index(steps, "name: Run tests")
    assert (lint + 1, gate + 1) == (gate, tests)


def _table_row(text: str, command: str) -> str:
    """Return the first ``AGENTS.md`` table row whose command starts with ``command``."""
    rows = [line for line in text.splitlines() if line.startswith(f"| `{command}")]
    assert rows, f"AGENTS.md command table has no row for {command!r}"
    return rows[0]


def test_agents_command_table_lists_gate_targets() -> None:
    text = AGENTS.read_text(encoding="utf-8")
    assert _table_row(text, "make check-complexity`")
    assert _table_row(text, "make complexity-report MODULE=")
    assert "`check-complexity`" in _table_row(text, "make check`")
