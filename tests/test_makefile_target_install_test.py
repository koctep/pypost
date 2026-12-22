"""Integration tests for Makefile target execution (install and test targets).

Covers PYPOST-274, PYPOST-872, PYPOST-1262.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests import makefile_test_helpers as helpers
from tests.makefile_test_helpers import VENV_OTEL_STAMP_NAME, VENV_TEST_STAMP_NAME, _run_make

pytestmark = pytest.mark.timeout(60)
make_workspace = helpers.make_workspace
bare_workspace = helpers.bare_workspace


@pytest.fixture(scope="class")
def installed_workspace(make_workspace: Path) -> Path:
    result = _run_make(make_workspace, "install")
    assert result.returncode == 0, result.stderr
    return make_workspace


class TestTargetInstallTest:
    @pytest.mark.timeout(60)
    def test_venv_test_installs_pytest_and_flake8(self, bare_workspace: Path) -> None:
        venv_result = _run_make(bare_workspace, "venv")
        assert venv_result.returncode == 0, venv_result.stderr
        venv_test_result = _run_make(bare_workspace, "venv-test")
        assert venv_test_result.returncode == 0, venv_test_result.stderr
        bin_python = bare_workspace / ".venv" / "bin" / "python"
        proc = subprocess.run(
            [str(bin_python), "-c", "import pytest, flake8"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr

    @pytest.mark.timeout(60)
    def test_install_succeeds_with_minimal_pyproject(
        self,
        installed_workspace: Path,
    ) -> None:
        assert (installed_workspace / ".venv" / VENV_TEST_STAMP_NAME).is_file()

    @pytest.mark.timeout(60)
    def test_test_succeeds_from_bare_venv_via_venv_test(
        self,
        bare_workspace: Path,
    ) -> None:
        """PYPOST-872: make test installs both dev and OTel extras in a bare venv."""
        venv_result = _run_make(bare_workspace, "venv")
        assert venv_result.returncode == 0, venv_result.stderr
        venv = bare_workspace / ".venv"
        assert not (venv / VENV_TEST_STAMP_NAME).exists()
        assert not (venv / VENV_OTEL_STAMP_NAME).exists()
        test_result = _run_make(bare_workspace, "test")
        assert test_result.returncode == 0, test_result.stderr + test_result.stdout
        assert (venv / VENV_TEST_STAMP_NAME).is_file()
        assert (venv / VENV_OTEL_STAMP_NAME).is_file()

    @pytest.mark.timeout(60)
    def test_test_succeeds_after_install(self, installed_workspace: Path) -> None:
        test_result = _run_make(installed_workspace, "test")
        assert test_result.returncode == 0, test_result.stderr
