"""Failing repro tests for configurable per-operation join grace periods (PYPOST-1527).

These tests assert the desired behavior for LibraryPresenterSettings and
LibraryPresenter per-operation cancellation grace periods:
1. test_library_presenter_settings_validation_and_precedence
2. test_presenter_uses_configured_default_cancel_timeout
3. test_presenter_per_operation_grace_period_overrides_default
4. test_presenter_explicit_timeout_overrides_settings
5. test_presenter_teardown_and_close_honor_settings
6. test_presenter_zero_grace_period_cancels_without_blocking
7. test_presenter_multi_operation_concurrent_grace_periods
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from pypost.core.git_service import GitLibraryService
from pypost.ui.presenters.library_presenter import (
    DEFAULT_CANCEL_TIMEOUT_MS,
    LibraryPresenter,
    LibraryPresenterSettings,
)

pytestmark = pytest.mark.timeout(30)


@pytest.mark.timeout(10)
def test_library_presenter_settings_validation_and_precedence() -> None:
    """LibraryPresenterSettings validates inputs and resolves timeouts by precedence."""
    assert DEFAULT_CANCEL_TIMEOUT_MS == 1000

    default_settings = LibraryPresenterSettings()
    assert default_settings.cancel_timeout_ms == 1000
    assert dict(default_settings.operation_cancel_timeouts_ms) == {}

    configured = LibraryPresenterSettings(
        cancel_timeout_ms=400,
        operation_cancel_timeouts_ms={"clone": 2500, "refresh": 0},
    )
    # Precedence: explicit timeout_ms > per-operation > cancel_timeout_ms > 1000
    assert configured.resolve_cancel_timeout_ms("clone", timeout_ms=150) == 150
    assert configured.resolve_cancel_timeout_ms("clone", timeout_ms=0) == 0
    assert configured.resolve_cancel_timeout_ms("clone") == 2500
    assert configured.resolve_cancel_timeout_ms("refresh") == 0
    assert configured.resolve_cancel_timeout_ms("check_dirty") == 400

    # Validation: reject negative, bool, non-int, and blank operation names
    for bad_default in (-1, True, False, 1.5, "1000"):
        with pytest.raises(ValueError):
            LibraryPresenterSettings(cancel_timeout_ms=bad_default)  # type: ignore[arg-type]

    for bad_op_map in (
        {"": 500},
        {"   ": 500},
        {"clone": -1},
        {"clone": True},
        {"clone": "500"},
        ["clone"],
    ):
        with pytest.raises(ValueError):
            LibraryPresenterSettings(
                operation_cancel_timeouts_ms=bad_op_map  # type: ignore[arg-type]
            )


@pytest.mark.timeout(10)
def test_presenter_uses_configured_default_cancel_timeout(
    qapp: Any, tmp_path: Path
) -> None:
    """Configured cancel_timeout_ms allows cooperative worker >1000ms to drain cleanly."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    settings = LibraryPresenterSettings(cancel_timeout_ms=2500)
    presenter = LibraryPresenter(service=service, settings=settings)

    op_entered = threading.Event()
    release = threading.Event()

    def slow_cancellable_op(*, cancellation_token: Any | None = None) -> str:
        op_entered.set()
        while not release.is_set():
            if cancellation_token is not None and cancellation_token.is_cancellation_requested:
                # Simulate >1000 ms graceful cleanup before exiting
                release.wait(timeout=1.2)
                cancellation_token.throw_if_cancellation_requested()
            release.wait(timeout=0.02)
        return "done"

    try:
        assert presenter.run_operation_async("lib-1", "clone", slow_cancellable_op) is True
        assert op_entered.wait(timeout=3.0)

        joined = presenter.cancel_all_operations()
        qapp.processEvents()
        assert joined is True
    finally:
        release.set()
        for worker in list(getattr(presenter, "_workers", {}).values()):
            worker.wait(2000)


@pytest.mark.timeout(10)
def test_presenter_per_operation_grace_period_overrides_default(
    qapp: Any, tmp_path: Path
) -> None:
    """Per-operation timeout overrides default for heavy ops while keeping default for others."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    settings = LibraryPresenterSettings(
        cancel_timeout_ms=100,
        operation_cancel_timeouts_ms={"clone": 2500},
    )
    presenter = LibraryPresenter(service=service, settings=settings)

    clone_entered = threading.Event()
    release = threading.Event()

    def slow_clone(*, cancellation_token: Any | None = None) -> str:
        clone_entered.set()
        while not release.is_set():
            if cancellation_token is not None and cancellation_token.is_cancellation_requested:
                release.wait(timeout=1.2)
                cancellation_token.throw_if_cancellation_requested()
            release.wait(timeout=0.02)
        return "cloned"

    refresh_entered = threading.Event()

    def stuck_refresh(*, cancellation_token: Any | None = None) -> str:
        refresh_entered.set()
        release.wait(timeout=5.0)
        return "refreshed"

    try:
        # Heavy clone uses 2500 ms override and drains cleanly
        assert presenter.run_operation_async("lib-1", "clone", slow_clone) is True
        assert clone_entered.wait(timeout=3.0)
        assert presenter.cancel_all_operations() is True

        # Unconfigured refresh uses 100 ms default and returns False promptly
        assert presenter.run_operation_async("lib-1", "refresh", stuck_refresh) is True
        assert refresh_entered.wait(timeout=3.0)
        start = time.monotonic()
        joined_refresh = presenter.cancel_all_operations()
        elapsed = time.monotonic() - start
        assert joined_refresh is False
        assert elapsed < 0.8
    finally:
        release.set()
        for worker in list(getattr(presenter, "_workers", {}).values()):
            worker.wait(2000)
        qapp.processEvents()


@pytest.mark.timeout(10)
def test_presenter_explicit_timeout_overrides_settings(
    qapp: Any, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Explicit timeout_ms at call time overrides per-operation and default settings."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    settings = LibraryPresenterSettings(
        cancel_timeout_ms=3000,
        operation_cancel_timeouts_ms={"clone": 5000},
    )
    presenter = LibraryPresenter(service=service, settings=settings)

    op_entered = threading.Event()
    release = threading.Event()

    def stuck_clone(*, cancellation_token: Any | None = None) -> str:
        op_entered.set()
        release.wait(timeout=5.0)
        return "done"

    logger_name = "pypost.ui.presenters.library_presenter"
    try:
        assert presenter.run_operation_async("lib-1", "clone", stuck_clone) is True
        assert op_entered.wait(timeout=3.0)

        with caplog.at_level(logging.INFO, logger=logger_name):
            start = time.monotonic()
            joined = presenter.cancel_all_operations(timeout_ms=100)
            elapsed = time.monotonic() - start
        assert joined is False
        assert elapsed < 1.0
        assert any(
            "library_presenter_operation_cancelling" in r.message
            and "operation=clone" in r.message
            and "timeout_ms=100" in r.message
            for r in caplog.records
        )
        assert any(
            r.levelno == logging.WARNING
            and "library_presenter_operation_cancel_timeout" in r.message
            and "operation=clone" in r.message
            and "timeout_ms=100" in r.message
            for r in caplog.records
        )
    finally:
        release.set()
        for worker in list(getattr(presenter, "_workers", {}).values()):
            worker.wait(2000)
        qapp.processEvents()


@pytest.mark.timeout(10)
def test_presenter_teardown_and_close_honor_settings(
    qapp: Any, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """teardown() and close() apply settings, log effective timeout_ms, and stay idempotent."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    settings = LibraryPresenterSettings(
        cancel_timeout_ms=2200,
        operation_cancel_timeouts_ms={"clone": 2500},
    )
    presenter = LibraryPresenter(service=service, settings=settings)

    op_entered = threading.Event()
    release = threading.Event()

    def slow_clone(*, cancellation_token: Any | None = None) -> str:
        op_entered.set()
        while not release.is_set():
            if cancellation_token is not None and cancellation_token.is_cancellation_requested:
                release.wait(timeout=1.2)
                cancellation_token.throw_if_cancellation_requested()
            release.wait(timeout=0.02)
        return "done"

    logger_name = "pypost.ui.presenters.library_presenter"
    try:
        assert presenter.run_operation_async("lib-1", "clone", slow_clone) is True
        assert op_entered.wait(timeout=3.0)

        with caplog.at_level(logging.INFO, logger=logger_name):
            presenter.teardown()
            presenter.teardown()
            presenter.close()

        qapp.processEvents()
        assert presenter.is_torn_down is True
        assert len(presenter._active_operations) == 0
        assert any(
            "library_presenter_teardown_started" in r.message and "timeout_ms=2200" in r.message
            for r in caplog.records
        )
        assert any(
            "library_presenter_operation_cancelling" in r.message
            and "operation=clone" in r.message
            and "timeout_ms=2500" in r.message
            for r in caplog.records
        )
        assert any(
            "library_presenter_teardown_completed" in r.message and "all_joined=True" in r.message
            for r in caplog.records
        )
    finally:
        release.set()
        for worker in list(getattr(presenter, "_workers", {}).values()):
            worker.wait(2000)


@pytest.mark.timeout(10)
def test_presenter_zero_grace_period_cancels_without_blocking(
    qapp: Any, tmp_path: Path
) -> None:
    """A 0 ms grace period requests cancellation asynchronously without blocking."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    settings = LibraryPresenterSettings(operation_cancel_timeouts_ms={"refresh": 0})
    presenter = LibraryPresenter(service=service, settings=settings)

    op_entered = threading.Event()
    op_cancelled = threading.Event()
    release = threading.Event()

    def async_cancellable(*, cancellation_token: Any | None = None) -> str:
        op_entered.set()
        while not release.is_set():
            if cancellation_token is not None and cancellation_token.is_cancellation_requested:
                op_cancelled.set()
            release.wait(timeout=0.05)
        return "done"

    try:
        assert presenter.run_operation_async("lib-1", "refresh", async_cancellable) is True
        assert op_entered.wait(timeout=3.0)

        start = time.monotonic()
        joined = presenter.cancel_all_operations()
        elapsed = time.monotonic() - start

        assert joined is False
        assert elapsed < 0.25
        assert op_cancelled.wait(timeout=2.0)
    finally:
        release.set()
        for worker in list(getattr(presenter, "_workers", {}).values()):
            worker.wait(2000)
        qapp.processEvents()


@pytest.mark.timeout(10)
def test_presenter_multi_operation_concurrent_grace_periods(
    qapp: Any, tmp_path: Path
) -> None:
    """Concurrent operations with different grace periods share cancellation start anchor."""
    service = MagicMock(spec=GitLibraryService)
    service.base_dir = tmp_path
    settings = LibraryPresenterSettings(
        cancel_timeout_ms=100,
        operation_cancel_timeouts_ms={"refresh": 100, "clone": 2500},
    )
    presenter = LibraryPresenter(service=service, settings=settings)

    refresh_entered = threading.Event()
    clone_entered = threading.Event()
    release = threading.Event()

    def fast_refresh(*, cancellation_token: Any | None = None) -> str:
        refresh_entered.set()
        while not release.is_set():
            if cancellation_token is not None and cancellation_token.is_cancellation_requested:
                cancellation_token.throw_if_cancellation_requested()
            release.wait(timeout=0.02)
        return "refreshed"

    def slow_clone(*, cancellation_token: Any | None = None) -> str:
        clone_entered.set()
        while not release.is_set():
            if cancellation_token is not None and cancellation_token.is_cancellation_requested:
                release.wait(timeout=1.2)
                cancellation_token.throw_if_cancellation_requested()
            release.wait(timeout=0.02)
        return "cloned"

    try:
        assert presenter.run_operation_async("lib-1", "refresh", fast_refresh) is True
        assert presenter.run_operation_async("lib-2", "clone", slow_clone) is True
        assert refresh_entered.wait(timeout=3.0)
        assert clone_entered.wait(timeout=3.0)

        start = time.monotonic()
        joined = presenter.cancel_all_operations()
        elapsed = time.monotonic() - start
        qapp.processEvents()

        assert joined is True
        assert elapsed < 2.2
    finally:
        release.set()
        for worker in list(getattr(presenter, "_workers", {}).values()):
            worker.wait(2000)
