"""PYPOST-1742: Unit, async/threadpool, and Qt-free tests for execution_context."""

from __future__ import annotations

import asyncio
from pathlib import Path
import re
import subprocess
import sys

import pytest
from starlette.concurrency import run_in_threadpool

import pypost.core.execution_context as ec
from pypost.core.execution_context import (
    EXECUTION_ID_FIELD,
    ensure_execution_context,
    execution_context,
    execution_id_or_dash,
    execution_id_suffix,
    get_execution_id,
    new_execution_id,
    optional_execution_context,
)

pytestmark = pytest.mark.timeout(15)

_HEX_16_RE = re.compile(r"^[0-9a-f]{16}$")
_REPO_ROOT = Path(__file__).resolve().parents[1]
_EXPECTED_PUBLIC_EXPORTS = (
    "EXECUTION_ID_FIELD",
    "ensure_execution_context",
    "execution_context",
    "execution_id_or_dash",
    "execution_id_suffix",
    "get_execution_id",
    "new_execution_id",
    "optional_execution_context",
)

_QT_FREE_IMPORT_SNIPPET = """
import sys

sys.path.insert(0, {repo_root!r})

import pypost.core.execution_context as ec

eid = ec.new_execution_id()
with ec.execution_context(eid) as bound:
    assert bound == eid
    assert ec.get_execution_id() == eid

pyside_modules = [
    name for name in sys.modules
    if name == "PySide6" or name.startswith("PySide6.")
]
assert not pyside_modules, f"Unexpected PySide6 imports: {{pyside_modules!r}}"
"""


def test_public_exports_and_canonical_field() -> None:
    """Canonical field name and explicit __all__ export list match the contract."""
    assert EXECUTION_ID_FIELD == "execution_id"
    assert tuple(ec.__all__) == _EXPECTED_PUBLIC_EXPORTS
    for name in _EXPECTED_PUBLIC_EXPORTS:
        assert hasattr(ec, name)


def test_new_execution_id_format_and_uniqueness() -> None:
    """new_execution_id generates unique 16-character lowercase hex tokens."""
    batch_size = 200
    tokens = [new_execution_id() for _ in range(batch_size)]
    assert len(tokens) == batch_size
    assert all(isinstance(token, str) and _HEX_16_RE.fullmatch(token) for token in tokens)
    assert len(set(tokens)) == batch_size


def test_get_execution_id_defaults_to_none() -> None:
    """Unbound execution context returns None."""
    assert get_execution_id() is None


def test_execution_context_binds_mints_nests_and_resets() -> None:
    """execution_context binds explicit/trimmed values, mints on empty/None, nests, and resets."""
    assert get_execution_id() is None

    with execution_context() as minted_default:
        assert _HEX_16_RE.fullmatch(minted_default) is not None
        assert get_execution_id() == minted_default
    assert get_execution_id() is None

    for blank_input in (None, "", "   "):
        with execution_context(blank_input) as minted_blank:
            assert _HEX_16_RE.fullmatch(minted_blank) is not None
            assert get_execution_id() == minted_blank
        assert get_execution_id() is None

    with execution_context("  abc123  ") as trimmed:
        assert trimmed == "abc123"
        assert get_execution_id() == "abc123"
    assert get_execution_id() is None

    with execution_context("outer") as outer:
        assert outer == "outer"
        assert get_execution_id() == "outer"
        with execution_context("inner") as inner:
            assert inner == "inner"
            assert get_execution_id() == "inner"
        assert get_execution_id() == "outer"
        with execution_context() as nested_minted:
            assert _HEX_16_RE.fullmatch(nested_minted) is not None
            assert nested_minted != "outer"
            assert get_execution_id() == nested_minted
        assert get_execution_id() == "outer"
    assert get_execution_id() is None


def test_execution_context_resets_on_exception() -> None:
    """execution_context restores prior state (None or outer) when an exception propagates."""
    assert get_execution_id() is None

    with pytest.raises(RuntimeError, match="top-level failure"):
        with execution_context("top-exc") as eid:
            assert eid == "top-exc"
            assert get_execution_id() == "top-exc"
            raise RuntimeError("top-level failure")
    assert get_execution_id() is None

    with execution_context("outer"):
        with pytest.raises(ValueError, match="nested failure"):
            with execution_context("inner-exc") as eid:
                assert eid == "inner-exc"
                assert get_execution_id() == "inner-exc"
                raise ValueError("nested failure")
        assert get_execution_id() == "outer"
    assert get_execution_id() is None


def test_ensure_execution_context_reuses_mints_overrides_and_resets() -> None:
    """ensure_execution_context mints when unbound, reuses outer ID, overrides explicitly."""
    assert get_execution_id() is None

    for blank_input in (None, "", "   "):
        with ensure_execution_context(blank_input) as minted:
            assert _HEX_16_RE.fullmatch(minted) is not None
            assert get_execution_id() == minted
        assert get_execution_id() is None

    with ensure_execution_context() as minted_no_arg:
        assert _HEX_16_RE.fullmatch(minted_no_arg) is not None
        assert get_execution_id() == minted_no_arg
    assert get_execution_id() is None

    with execution_context("outer-id"):
        with ensure_execution_context() as reused_default:
            assert reused_default == "outer-id"
            assert get_execution_id() == "outer-id"
        for blank_input in (None, "", "   "):
            with ensure_execution_context(blank_input) as reused:
                assert reused == "outer-id"
                assert get_execution_id() == "outer-id"
        with ensure_execution_context("  override-id  ") as override:
            assert override == "override-id"
            assert get_execution_id() == "override-id"
        assert get_execution_id() == "outer-id"
    assert get_execution_id() is None

    with pytest.raises(RuntimeError, match="ensure top failure"):
        with ensure_execution_context() as eid:
            assert _HEX_16_RE.fullmatch(eid) is not None
            assert get_execution_id() == eid
            raise RuntimeError("ensure top failure")
    assert get_execution_id() is None

    with execution_context("outer-id"):
        with pytest.raises(RuntimeError, match="ensure reuse failure"):
            with ensure_execution_context() as eid:
                assert eid == "outer-id"
                assert get_execution_id() == "outer-id"
                raise RuntimeError("ensure reuse failure")
        assert get_execution_id() == "outer-id"

        with pytest.raises(RuntimeError, match="ensure nested failure"):
            with ensure_execution_context("override-exc") as eid:
                assert eid == "override-exc"
                assert get_execution_id() == "override-exc"
                raise RuntimeError("ensure nested failure")
        assert get_execution_id() == "outer-id"
    assert get_execution_id() is None


def test_optional_execution_context_binds_or_noop() -> None:
    """optional_execution_context binds non-blank IDs and is a strict no-op for None/blank."""
    assert get_execution_id() is None

    with optional_execution_context("  opt-1  ") as bound:
        assert bound == "opt-1"
        assert get_execution_id() == "opt-1"
    assert get_execution_id() is None

    with pytest.raises(RuntimeError, match="optional unbound failure"):
        with optional_execution_context("opt-exc") as bound:
            assert bound == "opt-exc"
            assert get_execution_id() == "opt-exc"
            raise RuntimeError("optional unbound failure")
    assert get_execution_id() is None

    with execution_context("outer"):
        with optional_execution_context("opt-inner") as bound:
            assert bound == "opt-inner"
            assert get_execution_id() == "opt-inner"
        assert get_execution_id() == "outer"

        with pytest.raises(RuntimeError, match="optional nested failure"):
            with optional_execution_context("opt-inner-exc") as bound:
                assert bound == "opt-inner-exc"
                assert get_execution_id() == "opt-inner-exc"
                raise RuntimeError("optional nested failure")
        assert get_execution_id() == "outer"
    assert get_execution_id() is None

    for noop_input in (None, "", "   "):
        with optional_execution_context(noop_input) as yielded:
            assert yielded is None
            assert get_execution_id() is None
            assert execution_id_or_dash() == "-"
            assert execution_id_suffix() == ""
        assert get_execution_id() is None

        with pytest.raises(RuntimeError, match="optional noop unbound failure"):
            with optional_execution_context(noop_input) as yielded:
                assert yielded is None
                assert get_execution_id() is None
                raise RuntimeError("optional noop unbound failure")
        assert get_execution_id() is None

    with execution_context("outer-keep"):
        for noop_input in (None, "", "   "):
            with optional_execution_context(noop_input) as yielded:
                assert yielded is None
                assert get_execution_id() == "outer-keep"
            assert get_execution_id() == "outer-keep"

            with pytest.raises(RuntimeError, match="optional noop outer failure"):
                with optional_execution_context(noop_input) as yielded:
                    assert yielded is None
                    assert get_execution_id() == "outer-keep"
                    raise RuntimeError("optional noop outer failure")
            assert get_execution_id() == "outer-keep"
    assert get_execution_id() is None


def test_execution_id_or_dash_and_suffix_resolution() -> None:
    """Precedence is explicit non-blank arg > active context > '-' / '' fallback."""
    assert get_execution_id() is None
    assert execution_id_or_dash() == "-"
    assert execution_id_or_dash(None) == "-"
    assert execution_id_or_dash("") == "-"
    assert execution_id_or_dash("   ") == "-"
    assert execution_id_or_dash("explicit-1") == "explicit-1"
    assert execution_id_or_dash("  trimmed  ") == "trimmed"

    assert execution_id_suffix() == ""
    assert execution_id_suffix(None) == ""
    assert execution_id_suffix("") == ""
    assert execution_id_suffix("   ") == ""
    assert execution_id_suffix("explicit-1") == " execution_id=explicit-1"
    assert execution_id_suffix("  trimmed  ") == " execution_id=trimmed"

    with execution_context("active-1"):
        assert execution_id_or_dash() == "active-1"
        assert execution_id_or_dash(None) == "active-1"
        assert execution_id_or_dash("") == "active-1"
        assert execution_id_or_dash("   ") == "active-1"
        assert execution_id_or_dash("explicit-2") == "explicit-2"
        assert execution_id_or_dash("  trimmed  ") == "trimmed"

        assert execution_id_suffix() == " execution_id=active-1"
        assert execution_id_suffix(None) == " execution_id=active-1"
        assert execution_id_suffix("") == " execution_id=active-1"
        assert execution_id_suffix("   ") == " execution_id=active-1"
        assert execution_id_suffix("explicit-2") == " execution_id=explicit-2"
        assert execution_id_suffix("  trimmed  ") == " execution_id=trimmed"

    assert execution_id_or_dash() == "-"
    assert execution_id_suffix() == ""


def test_async_gather_isolation_and_run_in_threadpool_propagation() -> None:
    """Concurrent asyncio tasks isolate contextvars and propagate into run_in_threadpool."""
    task_count = 8

    def _sync_worker(task_idx: int) -> tuple[str | None, str, str | None]:
        seen_id = get_execution_id()
        seen_or_dash = execution_id_or_dash()
        with execution_context(f"thread-local-{task_idx}") as nested:
            assert get_execution_id() == nested
        return seen_id, seen_or_dash, get_execution_id()

    async def _run_all() -> list[tuple[str, str | None, str, str | None, str | None]]:
        entered = 0
        all_entered = asyncio.Event()

        async def _task(idx: int) -> tuple[str, str | None, str, str | None, str | None]:
            nonlocal entered
            with execution_context() as minted:
                entered += 1
                if entered == task_count:
                    all_entered.set()
                await asyncio.wait_for(all_entered.wait(), timeout=5.0)
                await asyncio.sleep(0)
                seen_id, seen_or_dash, after_nested = await run_in_threadpool(
                    _sync_worker,
                    idx,
                )
                assert after_nested == minted
                await asyncio.sleep(0)
                post_worker = get_execution_id()
            post_exit = get_execution_id()
            return minted, seen_id, seen_or_dash, post_worker, post_exit

        return list(await asyncio.gather(*(_task(i) for i in range(task_count))))

    results = asyncio.run(_run_all())
    assert len(results) == task_count
    minted_ids: set[str] = set()
    for minted, seen_id, seen_or_dash, post_worker, post_exit in results:
        assert _HEX_16_RE.fullmatch(minted) is not None
        assert seen_id == minted
        assert seen_or_dash == minted
        assert post_worker == minted
        assert post_exit is None
        minted_ids.add(minted)
    assert len(minted_ids) == task_count
    assert get_execution_id() is None


def test_import_does_not_load_pyside6() -> None:
    """Importing and using execution_context in a clean interpreter must not load PySide6."""
    code = _QT_FREE_IMPORT_SNIPPET.format(repo_root=str(_REPO_ROOT))
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            "Qt-free import check failed:\n"
            f"stdout: {result.stdout}\n"
            f"stderr: {result.stderr}"
        )
