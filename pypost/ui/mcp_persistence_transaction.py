"""Stage-aware, secret-safe MCP persistence transaction and diagnostics (PYPOST-1561)."""

from __future__ import annotations

import errno
import json
import logging
import os
import shutil
import time
import uuid
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from pypost.core.config_manager import ConfigManager, StrictConfigError
from pypost.core.metrics_protocol import MetricsTrackerProtocol, resolve_metrics
from pypost.core.safe_traceback import safe_traceback
from pypost.models.library_manifest import LocalLibraryOverlay
from pypost.models.settings import AppSettings
from pypost.ui.mcp_port_validation import (
    infer_changed_server_id,
    validate_candidate_app_settings,
)

logger = logging.getLogger(__name__)

_MAX_CAUSE_DEPTH = 3


class VerificationError(Exception):
    """Raised when post-write readback does not match the expected payload."""


class OverlayUnavailableError(Exception):
    """Raised when an overlay payload is provided without an overlay manager."""


@dataclass(frozen=True)
class PersistenceDiagnostic:
    """Sanitized, secret-free diagnostic record for a failed persistence stage."""

    stage: str
    category: str
    failure_type: str
    cause_type: str = ""
    cause_category: str = ""
    errno_name: str = ""
    traceback: str = ""


@dataclass(frozen=True)
class RollbackResult:
    """Outcome of a persistence rollback or journal recovery attempt."""

    restored: bool
    category: str = ""
    safe_message: str = ""
    stage: str = ""
    failure_type: str = ""
    cause_type: str = ""
    cause_category: str = ""


@dataclass(frozen=True)
class SaveResult:
    """Outcome of a transactional MCP settings/overlay persistence operation."""

    committed: bool
    category: str = ""
    safe_message: str = ""
    stage: str = ""
    failure_type: str = ""
    cause_type: str = ""
    cause_category: str = ""
    rollback_failed: bool = False
    rollback_category: str = ""
    rollback_stage: str = ""
    rollback_failure_type: str = ""


class McpPersistenceError(ValueError):
    """Secret-safe persistence exception preserving stage and failure classification.

    Subclasses ``ValueError`` so existing ``except ValueError`` handlers and
    ``pytest.raises(ValueError, match="persistence_failure")`` contracts remain valid.
    """

    def __init__(
        self,
        message: str,
        *,
        category: str = "persistence_failure",
        stage: str = "",
        failure_type: str = "",
        rollback_failed: bool = False,
    ) -> None:
        super().__init__(message)
        self.category = category
        self.stage = stage
        self.failure_type = failure_type
        self.rollback_failed = rollback_failed


def _errno_name(exc: BaseException) -> str:
    err_no = getattr(exc, "errno", None)
    if isinstance(err_no, int):
        return errno.errorcode.get(err_no, f"ERRNO_{err_no}")
    return ""


def _classify_exception_category(exc: BaseException, stage: str) -> str:
    if isinstance(exc, VerificationError):
        return "verification_mismatch"
    if isinstance(exc, OverlayUnavailableError):
        return "overlay_unavailable"
    if isinstance(exc, (StrictConfigError, json.JSONDecodeError)):
        return "corrupt_config"
    if isinstance(exc, PermissionError) or (
        isinstance(exc, OSError)
        and getattr(exc, "errno", None) in (errno.EACCES, errno.EPERM, errno.EROFS)
    ):
        return "permission_denied"
    if isinstance(exc, OSError) and getattr(exc, "errno", None) == errno.ENOSPC:
        return "disk_full"
    if isinstance(exc, OSError):
        return "io_error"
    if isinstance(exc, ValidationError) or (
        isinstance(exc, ValueError) and stage in ("overlay_validation", "validation")
    ):
        return "validation_error"
    if isinstance(exc, TypeError) and stage in (
        "journal_staging",
        "settings_save",
        "overlay_save",
        "rollback_settings",
        "rollback_overlay",
    ):
        return "serialization_error"
    if stage in ("registry_install", "rollback_registry"):
        return "registry_error"
    if stage.startswith("rollback_") or stage == "journal_recovery":
        return "rollback_failure"
    return "persistence_failure"


def classify_persistence_exception(exc: BaseException, stage: str) -> PersistenceDiagnostic:
    """Classify an exception by type/errno/stage without reading ``str(exc)``."""
    category = _classify_exception_category(exc, stage)
    failure_type = type(exc).__name__
    err_name = _errno_name(exc)

    cause_type = ""
    cause_category = ""
    seen: set[int] = {id(exc)}
    current: BaseException | None = exc.__cause__ or exc.__context__
    depth = 0
    while current is not None and id(current) not in seen and depth < _MAX_CAUSE_DEPTH:
        seen.add(id(current))
        if not cause_type:
            cause_type = type(current).__name__
            cause_category = _classify_exception_category(current, stage)
        current = current.__cause__ or current.__context__
        depth += 1

    return PersistenceDiagnostic(
        stage=stage,
        category=category,
        failure_type=failure_type,
        cause_type=cause_type,
        cause_category=cause_category,
        errno_name=err_name,
        traceback=safe_traceback(exc),
    )


def log_persistence_stage_failure(diag: PersistenceDiagnostic) -> None:
    """Emit a structured, secret-free warning for a failed persistence stage."""
    logger.warning(
        "mcp_persistence_stage_failed stage=%s category=%s failure_type=%s "
        "cause_type=%s cause_category=%s errno=%s traceback=%s",
        diag.stage or "unknown",
        diag.category or "persistence_failure",
        diag.failure_type or "unknown",
        diag.cause_type or "none",
        diag.cause_category or "none",
        diag.errno_name or "none",
        diag.traceback,
    )


def build_safe_persistence_message(
    diag: PersistenceDiagnostic,
    *,
    rollback_result: RollbackResult | None = None,
) -> str:
    """Build an actionable, secret-free message distinguishing primary vs rollback failures."""
    stage = diag.stage or "unknown"
    category = diag.category or "persistence_failure"
    if rollback_result is not None and not rollback_result.restored:
        rb_stage = rollback_result.stage or "rollback_settings"
        rb_category = rollback_result.category or "rollback_failure"
        return (
            f"rollback_failure: Saving MCP configuration failed at stage '{stage}' "
            f"({category}), and automatic rollback also failed at stage '{rb_stage}' "
            f"({rb_category}). Configuration files may be inconsistent; check disk "
            "permissions/space and restart the application to trigger journal recovery."
        )
    if category == "permission_denied":
        return (
            f"persistence_failure: Could not save MCP configuration at stage '{stage}' "
            "because file permissions denied write access. Your previous settings were "
            "preserved. Check permissions on the configuration directory and try again."
        )
    if category == "disk_full":
        return (
            f"persistence_failure: Could not save MCP configuration at stage '{stage}' "
            "because the disk is full. Your previous settings were preserved. Free disk "
            "space and try again."
        )
    if category == "overlay_unavailable":
        return (
            f"persistence_failure: Could not save MCP configuration at stage '{stage}' "
            "because the MCP library overlay store is unavailable. Your previous settings "
            "were preserved."
        )
    return (
        f"persistence_failure: Could not save MCP configuration at stage '{stage}' "
        f"({category}). Your previous settings were preserved."
    )


def build_safe_rollback_message(
    diag: PersistenceDiagnostic,
    *,
    primary_stage: str = "",
) -> str:
    """Build an actionable, secret-free message for a standalone rollback failure."""
    rb_stage = diag.stage or "rollback_settings"
    rb_category = diag.category or "rollback_failure"
    if primary_stage:
        return (
            f"rollback_failure: Saving MCP configuration failed at stage '{primary_stage}', "
            f"and automatic rollback also failed at stage '{rb_stage}' ({rb_category}). "
            "Configuration files may be inconsistent; check disk permissions/space and "
            "restart the application to trigger journal recovery."
        )
    return (
        f"rollback_failure: Could not restore previous MCP configuration at stage "
        f"'{rb_stage}' ({rb_category}). Configuration files may be inconsistent; check "
        "disk permissions/space and restart the application to trigger journal recovery."
    )


def raise_persistence_error_from_save_result(result: SaveResult) -> None:
    """Raise ``McpPersistenceError`` from a failed ``SaveResult``."""
    message = result.safe_message or "MCP settings or overlay could not be saved"
    if result.rollback_failed:
        if not message.startswith("rollback_failure:"):
            message = f"rollback_failure: {message}"
        raise McpPersistenceError(
            message,
            category="rollback_failure",
            stage=result.rollback_stage or result.stage,
            failure_type=result.rollback_failure_type or result.failure_type,
            rollback_failed=True,
        )
    if not message.startswith("persistence_failure:"):
        message = f"persistence_failure: {message}"
    raise McpPersistenceError(
        message,
        category=result.category or "persistence_failure",
        stage=result.stage,
        failure_type=result.failure_type,
        rollback_failed=False,
    )


class CheckedSettingsStore:
    """Small checked in-memory store used by library MCP saves and tests."""

    def __init__(self, *, root: Path | str | None = None, fail_commit: bool = False):
        self.root = Path(root) if root is not None else None
        self.fail_commit = fail_commit
        self._snapshot: dict = {}
        self.overlay_write_count = 0
        self.handles_overlay = False

    def commit(
        self,
        candidate_settings: dict,
        candidate_overlay: dict,
        expected_previous: dict,
        expected_previous_overlay=None,
    ) -> SaveResult:
        if self.fail_commit:
            self._snapshot = deepcopy(expected_previous)
            return SaveResult(
                False,
                "persistence_failure",
                "persistence_failure: MCP library settings could not be saved",
                stage="settings_save",
                failure_type="RuntimeError",
            )
        self._snapshot = {
            "server": deepcopy(candidate_settings),
            "overlay": deepcopy(candidate_overlay),
        }
        self.overlay_write_count += 1
        return SaveResult(True)

    def read_snapshot(self) -> dict:
        return deepcopy(self._snapshot)

    def restore(self, snapshot: dict, _overlay_snapshot=None) -> RollbackResult:
        self._snapshot = deepcopy(snapshot)
        return RollbackResult(True)


class ConfigManagerSettingsStore:
    """Checked persistence adapter for the real on-disk settings provider."""

    def __init__(self, config_manager: ConfigManager, overlay_manager=None):
        self.config_manager = config_manager
        self.overlay_manager = overlay_manager
        self.handles_overlay = overlay_manager is not None
        self._journal_path = self.config_manager.config_dir / ".mcp-library-save-journal.json"
        self._recover_pending()

    def _save_settings_strict(self, settings: Any) -> None:
        save_strict = getattr(self.config_manager, "save_config_strict", None)
        if callable(save_strict):
            save_strict(settings)
        else:
            self.config_manager.save_config(settings)

    def _settings_match_expected(self, expected_previous: Any) -> bool:
        try:
            return bool(self.config_manager.load_config_strict() == expected_previous)
        except (StrictConfigError, OSError):
            return False

    @staticmethod
    def _failed_save_result(
        diag: PersistenceDiagnostic,
        *,
        rollback_result: RollbackResult | None = None,
    ) -> SaveResult:
        rollback_failed = rollback_result is not None and not rollback_result.restored
        return SaveResult(
            committed=False,
            category=diag.category,
            safe_message=build_safe_persistence_message(
                diag, rollback_result=rollback_result
            ),
            stage=diag.stage,
            failure_type=diag.failure_type,
            cause_type=diag.cause_type,
            cause_category=diag.cause_category,
            rollback_failed=rollback_failed,
            rollback_category=(
                rollback_result.category if rollback_failed and rollback_result else ""
            ),
            rollback_stage=rollback_result.stage if rollback_failed and rollback_result else "",
            rollback_failure_type=(
                rollback_result.failure_type if rollback_failed and rollback_result else ""
            ),
        )

    def _rollback_on_commit_failure(
        self,
        expected_previous: Any,
        expected_previous_overlay: Any,
        journal: dict | None,
    ) -> RollbackResult:
        try:
            rollback = self.restore(expected_previous, expected_previous_overlay)
        # Last-resort boundary: recover the journal even if restore crashes.
        except Exception as exc:
            diag = classify_persistence_exception(exc, "rollback_settings")
            logger.warning(
                "mcp_library_save_rollback_failed stage=%s category=%s "
                "failure_type=%s cause_type=%s traceback=%s",
                diag.stage,
                diag.category,
                diag.failure_type,
                diag.cause_type or "none",
                diag.traceback,
            )
            self._recover_pending()
            return RollbackResult(
                False,
                "rollback_failure",
                build_safe_rollback_message(diag),
                stage=diag.stage,
                failure_type=diag.failure_type,
                cause_type=diag.cause_type,
                cause_category=diag.cause_category,
            )
        if rollback.restored:
            self._clear_journal_best_effort(journal)
        else:
            self._recover_pending()
        return rollback

    def commit(
        self,
        candidate_settings,
        candidate_overlay,
        expected_previous,
        expected_previous_overlay=None,
    ) -> SaveResult:
        try:
            journal = self._stage_journal(candidate_overlay)
        # Last-resort boundary: abort before writing without a journal.
        except Exception as exc:
            diag = classify_persistence_exception(exc, "journal_staging")
            log_persistence_stage_failure(diag)
            return self._failed_save_result(diag)

        settings_to_save = deepcopy(candidate_settings)
        try:
            self._save_settings_strict(settings_to_save)
        # Last-resort boundary: restore settings after any partial write.
        except Exception as exc:
            diag = classify_persistence_exception(exc, "settings_save")
            log_persistence_stage_failure(diag)
            unchanged = False
            rb = None
            try:
                unchanged = self._settings_match_expected(expected_previous)
            finally:
                if unchanged:
                    self._clear_journal_best_effort(journal)
                else:
                    rb = self._rollback_on_commit_failure(
                        expected_previous, expected_previous_overlay, journal
                    )
            return self._failed_save_result(diag, rollback_result=rb)

        try:
            persisted = self.config_manager.load_config_strict()
            if persisted != settings_to_save:
                raise VerificationError("settings_readback")
        # Last-resort boundary: roll back an unverifiable settings write.
        except Exception as exc:
            diag = classify_persistence_exception(exc, "settings_readback")
            log_persistence_stage_failure(diag)
            rb = self._rollback_on_commit_failure(
                expected_previous, expected_previous_overlay, journal
            )
            return self._failed_save_result(diag, rollback_result=rb)

        if candidate_overlay:
            if self.overlay_manager is None:
                diag = classify_persistence_exception(
                    OverlayUnavailableError(), "overlay_save"
                )
                log_persistence_stage_failure(diag)
                rb = self._rollback_on_commit_failure(
                    expected_previous, expected_previous_overlay, journal
                )
                return self._failed_save_result(diag, rollback_result=rb)

            try:
                overlay = LocalLibraryOverlay.model_validate(candidate_overlay)
            # Last-resort boundary: undo settings if overlay validation fails.
            except Exception as exc:
                diag = classify_persistence_exception(exc, "overlay_validation")
                log_persistence_stage_failure(diag)
                rb = self._rollback_on_commit_failure(
                    expected_previous, expected_previous_overlay, journal
                )
                return self._failed_save_result(diag, rollback_result=rb)

            try:
                self.overlay_manager.save_overlay(overlay)
            # Last-resort boundary: restore both files after a partial save.
            except Exception as exc:
                diag = classify_persistence_exception(exc, "overlay_save")
                log_persistence_stage_failure(diag)
                rb = self._rollback_on_commit_failure(
                    expected_previous, expected_previous_overlay, journal
                )
                return self._failed_save_result(diag, rollback_result=rb)

            try:
                persisted_overlay = self.overlay_manager.get_overlay(overlay.library_id)
                if persisted_overlay.model_dump(mode="json") != overlay.model_dump(mode="json"):
                    raise VerificationError("overlay_readback")
            # Last-resort boundary: roll back unverifiable overlay writes.
            except Exception as exc:
                diag = classify_persistence_exception(exc, "overlay_readback")
                log_persistence_stage_failure(diag)
                rb = self._rollback_on_commit_failure(
                    expected_previous, expected_previous_overlay, journal
                )
                return self._failed_save_result(diag, rollback_result=rb)

        self._clear_journal_best_effort(journal)
        return SaveResult(True)

    def restore(self, snapshot, overlay_snapshot=None) -> RollbackResult:
        journal = None
        stage = "journal_staging"
        try:
            journal = self._stage_journal(
                overlay_snapshot.model_dump(mode="json")
                if isinstance(overlay_snapshot, LocalLibraryOverlay)
                else overlay_snapshot
            )
            stage = "rollback_settings"
            settings_to_save = deepcopy(snapshot)
            self._save_settings_strict(settings_to_save)
            settings_restored = self.config_manager.load_config_strict() == settings_to_save
            if not settings_restored:
                raise VerificationError("rollback_settings")
            if self.overlay_manager is not None and overlay_snapshot is not None:
                stage = "rollback_overlay"
                previous_overlay = LocalLibraryOverlay.model_validate(overlay_snapshot)
                self.overlay_manager.save_overlay(previous_overlay)
                persisted_overlay = self.overlay_manager.get_overlay(previous_overlay.library_id)
                overlay_restored = (
                    persisted_overlay.model_dump(mode="json")
                    == previous_overlay.model_dump(mode="json")
                )
                if not overlay_restored:
                    raise VerificationError("rollback_overlay")
            self._clear_journal(journal)
        # Last-resort boundary: attempt journal recovery if restore fails.
        except Exception as exc:
            diag = classify_persistence_exception(exc, stage)
            logger.warning(
                "mcp_library_save_rollback_failed stage=%s category=%s "
                "failure_type=%s cause_type=%s traceback=%s",
                diag.stage,
                diag.category,
                diag.failure_type,
                diag.cause_type or "none",
                diag.traceback,
            )
            self._recover_pending()
            return RollbackResult(
                False,
                "rollback_failure",
                build_safe_rollback_message(diag),
                stage=diag.stage,
                failure_type=diag.failure_type,
                cause_type=diag.cause_type,
                cause_category=diag.cause_category,
            )
        return RollbackResult(True)

    def _overlay_path(self, overlay: dict | None) -> Path | None:
        if not overlay or self.overlay_manager is None:
            return None
        library_id = overlay.get("library_id")
        if not library_id:
            return None
        path_method = getattr(self.overlay_manager, "_overlay_path", None)
        if callable(path_method):
            return Path(path_method(str(library_id)))
        return Path(self.overlay_manager.base_dir) / str(library_id) / "overlay.json"

    @staticmethod
    def _read_bytes(path: Path) -> bytes | None:
        try:
            return path.read_bytes() if path.is_file() else None
        except OSError:
            return None

    def _stage_journal(self, overlay: dict | None) -> dict:
        backup_dir = self.config_manager.config_dir / f".mcp-library-save-{uuid.uuid4().hex}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        settings_bytes = self._read_bytes(self.config_manager.config_path)
        overlay_path = self._overlay_path(overlay)
        overlay_bytes = self._read_bytes(overlay_path) if overlay_path else None
        if settings_bytes is not None:
            self._write_durable(backup_dir / "settings.bin", settings_bytes)
            if os.name == "posix":
                os.chmod(backup_dir / "settings.bin", 0o600)
        if overlay_bytes is not None:
            self._write_durable(backup_dir / "overlay.bin", overlay_bytes)
            if os.name == "posix":
                os.chmod(backup_dir / "overlay.bin", 0o600)
        journal = {
            "backup_dir": str(backup_dir),
            "settings_exists": settings_bytes is not None,
            "overlay_exists": overlay_bytes is not None,
            "overlay_path": str(overlay_path) if overlay_path else None,
        }
        temporary = self._journal_path.with_suffix(".tmp")
        self._write_durable(
            temporary, json.dumps(journal, separators=(",", ":")).encode("utf-8")
        )
        if os.name == "posix":
            os.chmod(backup_dir, 0o700)
            os.chmod(temporary, 0o600)
        os.replace(temporary, self._journal_path)
        self._fsync_directory(self._journal_path.parent)
        return journal

    def _read_journal(self) -> dict:
        content = self._journal_path.read_text(encoding="utf-8")
        try:
            journal: dict = json.loads(content)
            return journal
        except RecursionError as exc:
            raise ValueError("excessive journal nesting") from exc

    def _recover_pending(self) -> None:
        try:
            if not self._journal_path.is_file():
                return
            journal = self._read_journal()
            backup_dir = Path(journal["backup_dir"])
            self._restore_file(
                self.config_manager.config_path,
                backup_dir / "settings.bin",
                bool(journal.get("settings_exists")),
            )
            overlay_path = journal.get("overlay_path")
            if overlay_path:
                self._restore_file(
                    Path(overlay_path),
                    backup_dir / "overlay.bin",
                    bool(journal.get("overlay_exists")),
                )
            self._clear_journal(journal)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # Leave the intent record for the next initialization; do not expose
            # serialized settings or secret values in the diagnostic.
            diag = classify_persistence_exception(exc, "journal_recovery")
            logger.warning(
                "mcp_journal_recovery_failed stage=%s category=%s failure_type=%s traceback=%s",
                diag.stage,
                diag.category,
                diag.failure_type,
                diag.traceback,
            )
            return

    @staticmethod
    def _restore_file(target: Path, backup: Path, existed: bool) -> None:
        if existed:
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(target.suffix + ".recovery")
            ConfigManagerSettingsStore._write_durable(temporary, backup.read_bytes())
            os.replace(temporary, target)
            ConfigManagerSettingsStore._fsync_directory(target.parent)
        elif target.exists():
            target.unlink()

    @staticmethod
    def _write_durable(path: Path, content: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(content)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass

    @staticmethod
    def _fsync_directory(directory: Path) -> None:
        try:
            descriptor = os.open(directory, os.O_RDONLY)
        except OSError:
            return
        try:
            try:
                os.fsync(descriptor)
            except OSError:
                pass
        finally:
            os.close(descriptor)

    def _clear_journal(self, journal: dict | None) -> None:
        if self._journal_path.exists():
            self._journal_path.unlink()
            self._fsync_directory(self._journal_path.parent)
        if journal:
            shutil.rmtree(journal["backup_dir"], ignore_errors=True)

    def _clear_journal_best_effort(self, journal: dict | None) -> None:
        try:
            self._clear_journal(journal)
        except OSError as exc:
            diag = classify_persistence_exception(exc, "journal_recovery")
            logger.warning(
                "mcp_journal_recovery_failed stage=%s category=%s failure_type=%s traceback=%s",
                diag.stage,
                diag.category,
                diag.failure_type,
                diag.traceback,
            )


class LibraryMcpSaveTransaction:
    """Checked, no-partial-write save boundary for one library-backed row."""

    def __init__(
        self,
        *,
        store: CheckedSettingsStore,
        previous: Any,
        candidate: Any,
        overlay: dict,
        registry=None,
        registry_snapshot=None,
        overlay_manager=None,
        overlay_snapshot=None,
        metrics: MetricsTrackerProtocol | None = None,
    ):
        self.store = store
        self.previous = deepcopy(previous)
        self.candidate = deepcopy(candidate)
        self.overlay = deepcopy(overlay)
        self.registry = registry
        self.registry_snapshot = deepcopy(registry_snapshot)
        self.overlay_manager = overlay_manager
        if isinstance(overlay_snapshot, LocalLibraryOverlay):
            self.overlay_snapshot = overlay_snapshot.model_dump(mode="json")
        else:
            self.overlay_snapshot = deepcopy(overlay_snapshot)
        self._metrics = resolve_metrics(metrics)

    def commit(self) -> SaveResult:
        started_at = time.perf_counter()
        if isinstance(self.candidate, AppSettings):
            try:
                validate_candidate_app_settings(
                    self.candidate,
                    target_id=infer_changed_server_id(self.previous, self.candidate),
                )
            except ValueError:
                self._metrics.track_mcp_library_save(
                    "validation_error", time.perf_counter() - started_at
                )
                logger.warning("mcp_library_save_failed outcome=validation_error")
                raise
        result = self.store.commit(
            self.candidate,
            self.overlay,
            self.previous,
            expected_previous_overlay=self.overlay_snapshot,
        )
        if not result.committed:
            outcome = (
                "rollback_failure"
                if result.rollback_failed
                else (result.category or "persistence_failure")
            )
            self._metrics.track_mcp_library_save(
                outcome,
                time.perf_counter() - started_at,
            )
            logger.warning(
                "mcp_library_save_failed outcome=%s stage=%s category=%s "
                "failure_type=%s cause_type=%s rollback_failed=%s",
                outcome,
                result.stage or "unknown",
                result.category or "persistence_failure",
                result.failure_type or "unknown",
                result.cause_type or "none",
                "true" if result.rollback_failed else "false",
            )
            return result
        if self.overlay_manager is not None and self.overlay and not getattr(
            self.store, "handles_overlay", False
        ):
            stage = "overlay_validation"
            try:
                overlay = LocalLibraryOverlay.model_validate(self.overlay)
                stage = "overlay_save"
                self.overlay_manager.save_overlay(overlay)
                stage = "overlay_readback"
                if hasattr(self.overlay_manager, "get_overlay"):
                    persisted = self.overlay_manager.get_overlay(overlay.library_id)
                    if persisted.model_dump(mode="json") != overlay.model_dump(mode="json"):
                        raise VerificationError("overlay_readback")
            # Last-resort boundary: undo committed settings on overlay failure.
            except Exception as exc:
                diag = classify_persistence_exception(exc, stage)
                log_persistence_stage_failure(diag)
                rb = self.rollback()
                outcome = "rollback_failure" if not rb.restored else diag.category
                self._metrics.track_mcp_library_save(
                    outcome, time.perf_counter() - started_at
                )
                logger.warning(
                    "mcp_library_save_failed outcome=%s stage=%s category=%s "
                    "failure_type=%s cause_type=%s rollback_failed=%s",
                    outcome,
                    diag.stage,
                    diag.category,
                    diag.failure_type,
                    diag.cause_type or "none",
                    "true" if not rb.restored else "false",
                )
                return SaveResult(
                    committed=False,
                    category=diag.category,
                    safe_message=build_safe_persistence_message(
                        diag, rollback_result=rb if not rb.restored else None
                    ),
                    stage=diag.stage,
                    failure_type=diag.failure_type,
                    cause_type=diag.cause_type,
                    cause_category=diag.cause_category,
                    rollback_failed=not rb.restored,
                    rollback_category=rb.category if not rb.restored else "",
                    rollback_stage=rb.stage if not rb.restored else "",
                    rollback_failure_type=rb.failure_type if not rb.restored else "",
                )
        self._metrics.track_mcp_library_save(
            "commit", time.perf_counter() - started_at
        )
        logger.info("mcp_library_save_committed")
        return result

    def rollback(self) -> RollbackResult:
        started_at = time.perf_counter()
        result = self.store.restore(self.previous, self.overlay_snapshot)
        if not result.restored:
            self._metrics.track_mcp_library_save(
                "rollback_failure", time.perf_counter() - started_at
            )
            logger.warning(
                "mcp_library_save_rollback_failed stage=%s category=%s "
                "failure_type=%s cause_type=%s",
                result.stage or "rollback_settings",
                result.category or "rollback_failure",
                result.failure_type or "unknown",
                result.cause_type or "none",
            )
            return result
        stage = "rollback_overlay"
        try:
            if (
                self.overlay_manager is not None
                and self.overlay_snapshot is not None
                and not getattr(self.store, "handles_overlay", False)
            ):
                previous_overlay = LocalLibraryOverlay.model_validate(self.overlay_snapshot)
                self.overlay_manager.save_overlay(previous_overlay)
                if hasattr(self.overlay_manager, "get_overlay"):
                    persisted = self.overlay_manager.get_overlay(previous_overlay.library_id)
                    if (
                        persisted.model_dump(mode="json")
                        != previous_overlay.model_dump(mode="json")
                    ):
                        raise VerificationError("rollback_overlay")
            if self.registry is not None and self.registry_snapshot is not None:
                stage = "rollback_registry"
                self.registry.restore_snapshot(self.registry_snapshot)
        # Last-resort boundary: report incomplete rollback to the caller.
        except Exception as exc:
            diag = classify_persistence_exception(exc, stage)
            self._metrics.track_mcp_library_save(
                "rollback_failure", time.perf_counter() - started_at
            )
            logger.warning(
                "mcp_library_save_rollback_failed stage=%s category=%s "
                "failure_type=%s cause_type=%s traceback=%s",
                diag.stage,
                diag.category,
                diag.failure_type,
                diag.cause_type or "none",
                diag.traceback,
            )
            return RollbackResult(
                False,
                "rollback_failure",
                build_safe_rollback_message(diag),
                stage=diag.stage,
                failure_type=diag.failure_type,
                cause_type=diag.cause_type,
                cause_category=diag.cause_category,
            )
        self._metrics.track_mcp_library_save(
            "rollback", time.perf_counter() - started_at
        )
        logger.warning("mcp_library_save_rolled_back")
        return result
