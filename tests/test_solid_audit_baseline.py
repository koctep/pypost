"""Regression guards for PYPOST-40 / PYPOST-376 SOLID audit baseline metrics."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import pytest

pytestmark = pytest.mark.timeout(30)

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
_BASELINE_SNAPSHOT = _SCRIPTS.parent / "ai-tasks" / "PYPOST-376" / "baseline-metrics.md"
_spec = importlib.util.spec_from_file_location(
    "audit_baseline_metrics",
    _SCRIPTS / "audit_baseline_metrics.py",
)
assert _spec and _spec.loader
_baseline = importlib.util.module_from_spec(_spec)
sys.modules["audit_baseline_metrics"] = _baseline
_spec.loader.exec_module(_baseline)

EXPECTED_CAP_TEMPLATE_SERVICE = 265


class TestSolidAuditBaseline(unittest.TestCase):
    def test_template_service_cap_expected(self):
        self.assertEqual(
            _baseline.FILE_CAPS["pypost/core/template_service.py"],
            EXPECTED_CAP_TEMPLATE_SERVICE,
        )

    def test_markdown_snapshot_matches_current_metrics(self):
        expected = _baseline.format_markdown(_baseline.measure_all())
        actual = _BASELINE_SNAPSHOT.read_text(encoding="utf-8")

        self.assertEqual(actual, expected)

    def test_main_window_file_loc_within_cap(self):
        metrics = _baseline.measure_file("pypost/ui/main_window.py")
        self.assertLessEqual(
            metrics.total_lines,
            metrics.cap,
            msg=f"main_window.py grew to {metrics.total_lines} (cap {metrics.cap})",
        )

    def test_main_window_class_loc_within_cap(self):
        metrics = _baseline.measure_file("pypost/ui/main_window.py")
        class_loc = metrics.class_lines[_baseline.MAIN_WINDOW_CLASS]
        self.assertLessEqual(
            class_loc,
            _baseline.MAIN_WINDOW_CLASS_CAP,
            msg=(
                f"{_baseline.MAIN_WINDOW_CLASS} class is {class_loc} lines "
                f"(cap {_baseline.MAIN_WINDOW_CLASS_CAP})"
            ),
        )

    def test_audit_module_inventory_within_caps(self):
        violations = _baseline.check_caps()
        self.assertEqual(
            violations,
            [],
            msg="Baseline cap violations:\n" + "\n".join(violations),
        )

    def test_regeneration_instructions_prescribe_make_target(self):
        rendered = _baseline.format_markdown(_baseline.measure_all())
        self.assertIn(
            "make baseline-metrics",
            rendered,
            msg="Baseline markdown instructions should prescribe 'make baseline-metrics'",
        )
        self.assertNotIn(
            ".venv/bin/python",
            rendered,
            msg="Baseline markdown instructions must not prescribe raw .venv invocations",
        )

    def test_makefile_defines_baseline_metrics_targets(self):
        makefile_text = (_SCRIPTS.parent / "Makefile").read_text(encoding="utf-8")
        self.assertIn(
            "\nbaseline-metrics:",
            makefile_text,
            msg="Makefile must define baseline-metrics target",
        )
        self.assertIn(
            "\ncheck-baseline-metrics:",
            makefile_text,
            msg="Makefile must define check-baseline-metrics target",
        )


@pytest.mark.timeout(10)
@pytest.mark.parametrize(
    ("path", "expected_cap"),
    [
        ("pypost/ui/widgets/library_manager_panel.py", 1012),
        ("pypost/ui/mcp_persistence_transaction.py", 943),
        ("pypost/ui/presenters/collection_import_actions.py", 874),
        ("pypost/core/encryption_migration.py", 828),
        ("pypost/ui/widgets/request_editor.py", 808),
    ],
)
def test_mid_size_module_cap_registered(path: str, expected_cap: int) -> None:
    """Pin the five mid-size module limits (PYPOST-1751)."""
    assert _baseline.FILE_CAPS.get(path) == expected_cap
