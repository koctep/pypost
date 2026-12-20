"""Independent lifecycle owner for persisted MCP server configurations."""
from __future__ import annotations

import logging
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Callable, Literal
from uuid import uuid4

from PySide6.QtCore import QObject, Signal

from pypost.core.safe_traceback import safe_traceback
from pypost.core.builtin_collections import BuiltinCollectionView
from pypost.core.mcp_activity_log import McpActivityEntry, McpActivityLog
from pypost.core.mcp_instance_operations import InstanceOperationGate
from pypost.core.mcp_process_supervisor import McpProcessSupervisor
from pypost.core.mcp_server_runner import (
    ProcessServerRunner,
    ServerStartSpec,
    ThreadServerRunner,
)
from pypost.core.metrics_protocol import MetricsTrackerProtocol
from pypost.core.predefined_library import PredefinedLibraryService
from pypost.core.qt.mcp_server import MCPServerManager
from pypost.core.server_bind import (
    detect_address_family,
    validate_host_and_port,
)
from pypost.core.template_service import TemplateService
from pypost.models.library_manager import LibraryConnectionRecord
from pypost.models.models import Collection, Environment
from pypost.models.settings import (
    McpHeartbeatPolicy,
    McpResourceLimitsPolicy,
    McpServerConfiguration,
    McpWorkerRestartPolicy,
)

logger = logging.getLogger(__name__)

ServerState = Literal["stopped", "starting", "running", "failed"]


@dataclass(frozen=True)
class McpServerStatus:
    """Current state of one MCP server instance."""

    id: str
    state: ServerState
    message: str = ""


@dataclass(frozen=True)
class _PendingReconfiguration:
    """Replacement state retained until its asynchronous bind succeeds."""

    previous_configuration: McpServerConfiguration
    replacement: McpServerConfiguration
    previous_manager: MCPServerManager
    candidate_manager: MCPServerManager


class _BundledLibraryAdapter:
    """Minimal library service adapter exposing the authoritative shipped bundle."""

    def __init__(self, builtin_view: BuiltinCollectionView) -> None:
        self._view = builtin_view
        self._predefined = builtin_view._predefined
        self.overlay_manager = None

    def get_connection(self, library_id: str) -> LibraryConnectionRecord | None:
        if library_id != PredefinedLibraryService.DEFAULT_LIBRARY_ID:
            return None
        return self._predefined.discover()

    def resolve_path(self, record: Any) -> Path | None:
        local_path = getattr(record, "local_path", None)
        return Path(local_path) if local_path else None


class MCPServerRegistry(QObject):
    """Own one ``MCPServerManager`` per configured MCP endpoint.

    Collection requests and environment data are copied before they reach a
    manager, preventing a UI selection or a later mutable collection edit from
    changing another endpoint's tool map or credentials.
    """

    status_changed = Signal(str, str, str)  # instance id, state, message
    reconfiguration_finished = Signal(str, bool)  # instance id, committed

    def __init__(
        self,
        *,
        collection_lookup: Callable[[str], Collection | None] | None = None,
        environment_lookup: Callable[[str], Environment | None] | None = None,
        metrics: MetricsTrackerProtocol | None = None,
        template_service: TemplateService | None = None,
        library_service=None,
        builtin_view: BuiltinCollectionView | None = None,
        execution_mode: Literal["thread", "process"] = "thread",
        restart_policy: McpWorkerRestartPolicy | None = None,
        resource_limits: McpResourceLimitsPolicy | None = None,
        heartbeat_policy: McpHeartbeatPolicy | None = None,
    ) -> None:
        super().__init__()
        if execution_mode not in ("thread", "process"):
            raise ValueError(
                f"Unsupported MCP execution_mode: {execution_mode!r}"
            )
        self._collection_lookup = collection_lookup or (lambda _id: None)
        self._environment_lookup = environment_lookup or (lambda _id: None)
        self._metrics = metrics
        self._template_service = template_service
        self.library_service = library_service
        self._builtin_view = builtin_view or BuiltinCollectionView()
        self._bundled_adapter = _BundledLibraryAdapter(self._builtin_view)
        self._execution_mode = execution_mode
        self._restart_policy = (
            restart_policy.model_copy()
            if restart_policy is not None
            else None
        )
        self._resource_limits = (
            resource_limits.model_copy()
            if resource_limits is not None
            else McpResourceLimitsPolicy()
        )
        self._heartbeat_policy = (
            heartbeat_policy.model_copy()
            if heartbeat_policy is not None
            else None
        )
        self._configurations: dict[str, McpServerConfiguration] = {}
        self._managers: dict[str, MCPServerManager] = {}
        self._runners: dict[str, ThreadServerRunner | ProcessServerRunner] = {}
        self._process_cleanup: dict[str, list[ProcessServerRunner]] = {}
        self._statuses: dict[str, McpServerStatus] = {}
        self._process_activity_logs: dict[str, McpActivityLog] = {}
        self._activity_lock = threading.Lock()
        self._pending_reconfigurations: dict[str, _PendingReconfiguration] = {}
        self._reconfiguration_lock = threading.RLock()
        # Per-instance lifecycle serialization; L2 guards only state (PYPOST-1647).
        self._operations = InstanceOperationGate(self._reconfiguration_lock)
        # Worker id -> instance id for every process runner generation (gate key of callbacks).
        self._worker_instances: dict[str, str] = {}
        self._process_supervisor: McpProcessSupervisor | None = None
        logger.info(
            "mcp_registry_execution_mode_selected execution_mode=%s",
            execution_mode,
        )
        if execution_mode == "process":
            self._process_supervisor = McpProcessSupervisor(
                on_unexpected_exit=self._on_worker_unexpected_exit,
                on_worker_restarting=self._on_worker_restarting,
                on_worker_restarted=self._on_worker_restarted,
                on_activity=self._on_worker_activity,
                restart_policy=self._restart_policy,
                resource_limits=self._resource_limits,
                heartbeat_policy=self._heartbeat_policy,
            )

    @property
    def restart_policy(self) -> McpWorkerRestartPolicy | None:
        return self._restart_policy

    @property
    def resource_limits(self) -> McpResourceLimitsPolicy | None:
        return self._resource_limits

    @property
    def heartbeat_policy(self) -> McpHeartbeatPolicy | None:
        return self._heartbeat_policy

    def get(self, instance_id: str) -> McpServerConfiguration | None:
        """Return the configuration for instance_id, or None if not found."""
        return self._configurations.get(instance_id)

    def get_config(self, instance_id: str) -> McpServerConfiguration | None:
        """Return the configuration for instance_id, or None if not found (alias for get)."""
        return self.get(instance_id)

    def upsert(self, configuration: McpServerConfiguration) -> None:
        """Persist an in-memory configuration after globally checking its port."""
        self._validate_available_port(configuration)
        self._configurations[configuration.id] = configuration.model_copy(deep=True)
        self._statuses.setdefault(
            configuration.id, McpServerStatus(configuration.id, "stopped")
        )
        self._publish_instance_metrics()

    def install(self, configuration: McpServerConfiguration) -> None:
        """Install a validated configuration through the normal registry lifecycle."""
        self.upsert(configuration)

    def configuration(self, instance_id: str) -> McpServerConfiguration | None:
        """Return an independent copy of a configured row."""
        value = self._configurations.get(instance_id)
        return value.model_copy(deep=True) if value is not None else None

    def clear(self) -> None:
        """Drop registry state before loading a fresh persisted configuration."""
        self.stop_all()
        with self._reconfiguration_lock:
            self._require_process_cleanup_complete()
            self._configurations.clear()
            self._statuses.clear()
            self._managers.clear()
            self._runners.clear()

    def snapshot(self) -> dict[str, McpServerConfiguration]:
        """Return an isolated configuration snapshot for a higher-level transaction."""
        return {key: value.model_copy(deep=True) for key, value in self._configurations.items()}

    def restore_snapshot(self, snapshot: dict[str, McpServerConfiguration]) -> None:
        """Restore configuration state without sharing it with another registry."""
        self.stop_all()
        with self._reconfiguration_lock:
            self._require_process_cleanup_complete()
            self._configurations = {
                key: value.model_copy(deep=True) for key, value in snapshot.items()
            }
            self._statuses = {
                key: McpServerStatus(key, "stopped") for key in self._configurations
            }
            self._managers.clear()
            self._runners.clear()

    def _require_process_cleanup_complete(self) -> None:
        if self._process_cleanup or any(
            isinstance(runner, ProcessServerRunner) and runner.worker_is_alive()
            for runner in self._runners.values()
        ):
            raise RuntimeError("MCP worker cleanup remains pending")

    def install_library_candidate(
        self, candidate: McpServerConfiguration, candidate_overlay=None
    ) -> None:
        """Validate and install a library-backed configuration atomically."""
        self.validate_library_candidate(candidate, candidate_overlay=candidate_overlay)
        self.upsert(candidate)

    def validate_library_candidate(
        self, candidate: McpServerConfiguration, candidate_overlay=None
    ) -> None:
        """Preflight a library row without changing registry state."""
        from pypost.core.library_runtime_resolver import LibraryRuntimeResolver

        selection = candidate.library_selection
        if selection is None:
            raise ValueError("library_invalid: candidate has no library identity")
        LibraryRuntimeResolver(
            library_service=self.library_service,
            environment_lookup=self._environment_lookup,
        ).resolve(
            selection, candidate.environment_id, candidate_overlay=candidate_overlay
        )
        self._validate_available_port(candidate)

    def start_enabled(self) -> None:
        """Best-effort startup: one broken row never blocks another endpoint."""
        for configuration in tuple(self._configurations.values()):
            if configuration.enabled:
                self.start(configuration.id)

    def start(self, instance_id: str) -> None:
        configuration = self._configuration(instance_id)
        logger.info(
            "mcp_registry_start_requested instance_id=%s port=%d environment_id=%s "
            "standalone=%s execution_mode=%s",
            instance_id,
            configuration.port,
            configuration.environment_id,
            configuration.environment_id is None,
            self._execution_mode,
        )
        runtime = self._runtime_inputs(configuration)
        if runtime is None:
            missing = self._missing_reference(configuration)
            self._set_status(
                instance_id,
                "failed",
                f"{instance_id} cannot start: missing {missing} for port {configuration.port}",
            )
            return

        if self._execution_mode == "process":
            with self._operations.operation(instance_id):
                self._start_process_runner(instance_id, configuration, runtime)
            return

        manager = self._managers.get(instance_id)
        if manager is None:
            manager = self._new_manager(instance_id, configuration.port)
            self._managers[instance_id] = manager
            self._runners[instance_id] = ThreadServerRunner(manager)
        if manager.is_running():
            return

        self._set_status(instance_id, "starting")
        self._start_manager(manager, configuration, runtime)

    def stop(self, instance_id: str) -> None:
        if self._execution_mode == "process":
            with self._operations.operation(instance_id):
                self._stop_process_runners(instance_id)
            return
        if (
            instance_id not in self._configurations
            and instance_id not in self._managers
            and instance_id not in self._runners
            and instance_id not in self._pending_reconfigurations
        ):
            raise KeyError(f"Unknown MCP server instance: {instance_id}")
        configuration = self._configurations.get(instance_id)
        port = configuration.port if configuration is not None else 0
        logger.info(
            "mcp_registry_stop_requested instance_id=%s port=%d",
            instance_id,
            port,
        )
        # A candidate is not registered as active until its bind succeeds.
        # Stop must cancel it too, otherwise a late worker signal could commit
        # a replacement after the user explicitly stopped this row.
        with self._operations.operation(instance_id):
            pending, manager, runner = self._claim_stop(instance_id)
            self._set_status(instance_id, "stopped")

        stopped_exc: BaseException | None = None
        if pending is not None:
            try:
                pending.candidate_manager.stop_server()
            # Last-resort boundary: continue stopping the active server.
            except Exception as exc:
                logger.error(
                    "mcp_registry_candidate_stop_error instance_id=%s error=%s",
                    instance_id,
                    exc,
                    exc_info=True,
                )
                stopped_exc = exc
        if (
            self._execution_mode == "process"
            and isinstance(runner, ProcessServerRunner)
        ):
            try:
                runner.stop()
            # Last-resort boundary: record worker stop failure before raising.
            except Exception as exc:
                logger.error(
                    "mcp_registry_runner_stop_error instance_id=%s error=%s",
                    instance_id,
                    exc,
                    exc_info=True,
                )
                stopped_exc = exc
        elif manager is not None:
            try:
                manager.stop_server()
            # Last-resort boundary: preserve the first teardown failure.
            except Exception as exc:
                logger.error(
                    "mcp_registry_manager_stop_error instance_id=%s error=%s",
                    instance_id,
                    exc,
                    exc_info=True,
                )
                if stopped_exc is None:
                    stopped_exc = exc

        if stopped_exc is not None:
            raise stopped_exc

    def _claim_stop(
        self, instance_id: str
    ) -> tuple[_PendingReconfiguration | None, MCPServerManager | None, Any]:
        """Claim a thread-mode stop under L2: cancel the pending candidate (FR-R3)."""
        with self._reconfiguration_lock:
            pending = self._pending_reconfigurations.pop(instance_id, None)
            return pending, self._managers.get(instance_id), self._runners.get(instance_id)

    def _stop_process_runners(self, instance_id: str) -> None:
        """Stop the current and leftover process runners; the caller owns the instance."""
        runners = self._process_runners_to_stop(instance_id)
        remaining = [runner for runner in runners if not runner.stop()]
        if self._store_process_cleanup(instance_id, remaining):
            self._set_status(instance_id, "failed", "Worker cleanup deadline exceeded")
            raise RuntimeError("MCP worker cleanup deadline exceeded")
        self._set_status(instance_id, "stopped")

    def _process_runners_to_stop(self, instance_id: str) -> list[ProcessServerRunner]:
        """Leftover cleanup runners plus the current one, read under L2."""
        with self._reconfiguration_lock:
            if instance_id not in self._process_cleanup and instance_id not in self._runners:
                self._configuration(instance_id)
            runners = self._process_cleanup.get(instance_id, []).copy()
            current = self._runners.get(instance_id)
            if isinstance(current, ProcessServerRunner):
                runners.append(current)
            return runners

    def _store_process_cleanup(
        self, instance_id: str, remaining: list[ProcessServerRunner]
    ) -> bool:
        """Record runners that missed the cleanup deadline; ``True`` if any remain."""
        with self._reconfiguration_lock:
            if remaining:
                self._process_cleanup[instance_id] = remaining
                return True
            self._process_cleanup.pop(instance_id, None)
            return False

    def stop_all(
        self,
        *,
        timeout: float = 10.0,
        max_workers: int | None = None,
    ) -> None:
        """Concurrently stop all registered and pending MCP server instances.

        Args:
            timeout: Maximum aggregate seconds to await worker thread joins.
            max_workers: Maximum parallel worker threads. Defaults to
                min(len(instances), 16).
        """
        with self._reconfiguration_lock:
            target_ids = tuple(
                dict.fromkeys(
                    list(self._managers.keys())
                    + list(self._runners.keys())
                    + list(self._pending_reconfigurations.keys())
                    + list(self._configurations.keys())
                    + list(self._process_cleanup.keys())
                )
            )

        if not target_ids:
            return

        worker_count = (
            min(len(target_ids), 16) if max_workers is None else max(1, max_workers)
        )
        worker_count = max(1, worker_count)

        logger.info(
            "mcp_registry_concurrent_teardown_started count=%d max_workers=%d timeout=%.1f",
            len(target_ids),
            worker_count,
            timeout,
        )

        errors: dict[str, Exception] = {}
        errors_lock = threading.Lock()

        def _worker_stop(instance_id: str) -> None:
            logger.debug(
                "mcp_registry_concurrent_teardown_worker_started instance_id=%s",
                instance_id,
            )
            try:
                self.stop(instance_id)
                logger.debug(
                    "mcp_registry_concurrent_teardown_worker_completed instance_id=%s",
                    instance_id,
                )
            # Last-resort boundary: collect independent shutdown errors.
            except Exception as exc:
                with errors_lock:
                    errors[instance_id] = exc
                logger.error(
                    "mcp_registry_concurrent_teardown_error instance_id=%s error=%s",
                    instance_id,
                    exc,
                    exc_info=True,
                )

        # Instances this thread owns (stop_all from a slot on one of its own operation's
        # emits) are stopped inline, re-entrantly, after the others are submitted: a pool
        # thread would wait on this thread's gate until the timeout (PYPOST-1647 K5).
        owned = self._operations.owned_by_current_thread()
        executor = ThreadPoolExecutor(max_workers=worker_count)
        try:
            futures = [
                executor.submit(_worker_stop, inst_id)
                for inst_id in target_ids
                if inst_id not in owned
            ]
            for inst_id in target_ids:
                if inst_id in owned:
                    _worker_stop(inst_id)
            done, not_done = wait(futures, timeout=timeout)
            if not_done:
                logger.warning(
                    "mcp_registry_concurrent_teardown_timed_out pending_count=%d timeout=%.1f",
                    len(not_done),
                    timeout,
                )
                executor.shutdown(wait=False, cancel_futures=True)
            else:
                executor.shutdown(wait=True)
        # Last-resort boundary: cancel outstanding jobs before re-raising.
        except Exception:
            executor.shutdown(wait=False, cancel_futures=True)
            raise

        logger.info(
            "mcp_registry_concurrent_teardown_finished count=%d errors_count=%d",
            len(target_ids),
            len(errors),
        )

    def reconfigure(self, instance_id: str, configuration: McpServerConfiguration) -> None:
        """Replace an endpoint, serializing process decisions with its lifecycle."""
        if self._execution_mode == "process":
            with self._operations.operation(instance_id):
                self._reconfigure(instance_id, configuration)
            return
        self._reconfigure(instance_id, configuration)

    def _reconfigure(self, instance_id: str, configuration: McpServerConfiguration) -> None:
        """Replace only the selected endpoint; neighbours keep their managers.

        Validate the replacement before disturbing a running manager.  In
        particular, a duplicate port must leave the current endpoint serving
        clients, rather than turning an invalid edit into downtime.
        """
        if instance_id != configuration.id:
            raise ValueError("MCP server configuration id cannot change")
        self._configuration(instance_id)
        previous = self._configuration(instance_id)
        replacement = McpServerConfiguration.model_validate(configuration.model_dump())
        self._validate_available_port(replacement)
        self._validate_replacement_references(instance_id, replacement)
        if (replacement.host, replacement.port) != (previous.host, previous.port):
            self._validate_os_port(replacement.host, replacement.port)
        runner = self._runners.get(instance_id)
        was_active = self.is_running(instance_id) or (
            isinstance(runner, ProcessServerRunner) and runner.is_restarting()
        )
        if not was_active:
            self._configurations[instance_id] = replacement.model_copy(deep=True)
            self._managers.pop(instance_id, None)
            return

        runtime = self._runtime_inputs(replacement)
        if runtime is None:  # Defensive: references were validated immediately above.
            raise ValueError(
                f"MCP server {instance_id} references a missing "
                f"{self._missing_reference(replacement)}"
            )
        if self._execution_mode == "process":
            self._reconfigure_process(instance_id, replacement, runtime)
            return
        previous_manager = self._managers[instance_id]
        candidate = MCPServerManager(
            metrics=self._metrics, template_service=self._template_service
        )
        pending = _PendingReconfiguration(
            previous_configuration=previous.model_copy(deep=True),
            replacement=replacement.model_copy(deep=True),
            previous_manager=previous_manager,
            candidate_manager=candidate,
        )
        with self._reconfiguration_lock:
            self._pending_reconfigurations[instance_id] = pending
        candidate.status_changed.connect(
            lambda running: self._complete_reconfiguration(instance_id, candidate)
            if running
            else None
        )
        candidate.start_failed.connect(
            lambda message: self._rollback_reconfiguration(instance_id, candidate, message)
        )

        # A candidate with a new endpoint can bind while the old one stays
        # live. For the same endpoint, release it only after all validation;
        # the original manager remains available for rollback on a bind race.
        if (replacement.host, replacement.port) == (previous.host, previous.port):
            previous_manager.stop_server()
        self._set_status(instance_id, "starting")
        self._start_manager(candidate, replacement, runtime)
        threading.Thread(
            target=self._watch_reconfiguration,
            args=(instance_id, candidate),
            daemon=True,
        ).start()

    def _matches_collection(
        self, configuration: McpServerConfiguration, collection_id: str
    ) -> bool:
        if configuration.server_type == "proxy":
            return False
        if configuration.collection_id == collection_id:
            return True
        if configuration.library_id and configuration.library_collection_path:
            col_path = Path(configuration.library_collection_path)
            return (
                configuration.library_collection_path == collection_id
                or col_path.stem == collection_id
                or col_path.name == collection_id
            )
        return False

    @staticmethod
    def _merge_workspace_variables(
        collection: Collection, environment: Environment | None
    ) -> tuple[dict[str, str], set[str], set[str]]:
        vars_dict = {
            v.name: str(v.default)
            for v in (getattr(collection, "variables", None) or ())
            if v.default is not None
        }
        hidden_set = {
            v.name
            for v in (getattr(collection, "variables", None) or ())
            if getattr(v, "secret", False)
        }
        overridable_set: set[str] = set()
        if environment is not None:
            vars_dict.update(environment.variables)
            hidden_set |= set(environment.hidden_keys)
            overridable_set = set(environment.mcp_overridable_keys)
        return vars_dict, hidden_set, overridable_set

    def refresh_collection(self, collection_id: str) -> None:
        """Refresh tools and collection variables for servers bound to ``collection_id``."""
        instance_ids = tuple(
            instance_id
            for instance_id, configuration in self._configurations.items()
            if self._matches_collection(configuration, collection_id)
        )
        for instance_id in instance_ids:
            configuration = self._configuration(instance_id)
            if configuration.library_id:
                runtime = self._runtime_inputs(configuration)
                if runtime is None:
                    missing = self._missing_reference(configuration)
                    self._set_status(
                        instance_id,
                        "failed",
                        f"{instance_id} cannot refresh: missing {missing} "
                        f"for port {configuration.port}",
                    )
                    continue
                tools, vars_dict, hidden_set, overridable_set = runtime
                has_variables = True
            else:
                collection = self._collection_lookup(collection_id)
                if collection is None:
                    self._set_status(
                        instance_id,
                        "failed",
                        f"{instance_id} cannot refresh: missing collection "
                        f"for port {configuration.port}",
                    )
                    continue
                tools = [req.model_copy(deep=True) for req in collection.requests]
                env = (
                    self._environment_lookup(configuration.environment_id)
                    if configuration.environment_id
                    else None
                )
                vars_dict, hidden_set, overridable_set = (
                    self._merge_workspace_variables(collection, env)
                )
                has_variables = bool(getattr(collection, "variables", None)) or (
                    env is not None
                )

            runner = self._runners.get(instance_id)
            if isinstance(runner, ProcessServerRunner):
                status = self._statuses.get(instance_id)
                if status is not None and status.state == "stopped":
                    continue
                if not runner.worker_is_alive() or not runner.update_tools(tools):
                    detail = (
                        runner.last_start_error
                        or "worker unavailable during collection refresh"
                    )
                    logger.error(
                        "mcp_registry_refresh_collection_worker_failed "
                        "instance_id=%s port=%d error=%s",
                        instance_id,
                        configuration.port,
                        detail,
                    )
                    runner.mark_failed(detail)
                    self._set_status(
                        instance_id,
                        "failed",
                        f"{instance_id} on port {configuration.port}: {detail}",
                    )
                    continue
                if has_variables:
                    try:
                        runner.update_variables(
                            vars_dict, hidden_set, overridable_set
                        )
                    # Last-resort boundary: continue refreshing other servers.
                    except Exception as exc:
                        err = type(exc).__name__
                        logger.error(
                            "mcp_registry_refresh_collection_variables_failed "
                            "instance_id=%s port=%d error=%s traceback=%s",
                            instance_id,
                            configuration.port,
                            err,
                            safe_traceback(exc),
                        )
                        runner.mark_failed(err)
                        self._set_status(
                            instance_id,
                            "failed",
                            f"{instance_id} on port {configuration.port}: {err}",
                        )
                        continue
                logger.info(
                    "mcp_registry_collection_refreshed instance_id=%s "
                    "collection_id=%s execution_mode=%s tool_count=%d "
                    "variable_count=%d hidden_key_count=%d",
                    instance_id,
                    collection_id,
                    self._execution_mode,
                    len(tools),
                    len(vars_dict),
                    len(hidden_set),
                )
                continue

            manager = self._managers.get(instance_id)
            if manager is None:
                continue
            if has_variables:
                def supply_vars(
                    snapshot: dict[str, str] = vars_dict,
                ) -> dict[str, str]:
                    return dict(snapshot)

                def supply_hidden(
                    snapshot: set[str] = hidden_set,
                ) -> set[str]:
                    return set(snapshot)

                def supply_overridable(
                    snapshot: set[str] = overridable_set,
                ) -> set[str]:
                    return set(snapshot)

                manager.set_variable_supplier(supply_vars)
                manager.set_hidden_keys_supplier(supply_hidden)
                manager.set_overridable_keys_supplier(supply_overridable)
            manager.update_tools(tools)
            logger.info(
                "mcp_registry_collection_refreshed instance_id=%s "
                "collection_id=%s execution_mode=%s tool_count=%d "
                "variable_count=%d hidden_key_count=%d",
                instance_id,
                collection_id,
                self._execution_mode,
                len(tools),
                len(vars_dict),
                len(hidden_set),
            )

    def reconcile_references(
        self,
        valid_collection_ids: set[str] | None = None,
        valid_environment_ids: set[str] | None = None,
    ) -> bool:
        """Stop and mark only endpoints whose persisted inputs were removed.

        Collection and environment presenters can no longer name a deleted
        record, so refreshing each remaining record alone would leave an
        endpoint serving its last copied tool or variable snapshot.  Reconcile
        every persisted row after those source lists change instead.
        """
        changed = False
        for instance_id, configuration in self._configurations.items():
            missing = self._unresolved_reference(
                instance_id, configuration, valid_collection_ids, valid_environment_ids
            )
            if missing is None:
                continue
            self._fail_unresolved_reference(instance_id, configuration, missing)
            changed = True
        return changed

    def _unresolved_reference(
        self,
        instance_id: str,
        configuration: McpServerConfiguration,
        valid_collection_ids: set[str] | None,
        valid_environment_ids: set[str] | None,
    ) -> str | None:
        """Return the missing reference label for one row, or None to keep it."""
        if configuration.server_type == "proxy":
            return self._proxy_unresolved_reference(configuration, valid_environment_ids)
        if configuration.bundled_library:
            return self._bundled_unresolved_reference(
                instance_id, configuration, valid_environment_ids
            )
        if configuration.library_id:
            return self._library_unresolved_reference(
                instance_id, configuration, valid_environment_ids
            )
        return self._workspace_unresolved_reference(
            configuration, valid_collection_ids, valid_environment_ids
        )

    def _proxy_unresolved_reference(
        self,
        configuration: McpServerConfiguration,
        valid_environment_ids: set[str] | None,
    ) -> str | None:
        """Check a proxy row: only its optional environment is checked."""
        if self._optional_environment_resolves(configuration, valid_environment_ids):
            return None
        return "environment"

    def _bundled_unresolved_reference(
        self,
        instance_id: str,
        configuration: McpServerConfiguration,
        valid_environment_ids: set[str] | None,
    ) -> str | None:
        """Check a bundled-library row: optional environment and curated collection."""
        if configuration.environment_id is None:
            logger.debug(
                "mcp_registry_reconcile_standalone_bundled_server instance_id=%s "
                "skipping_environment_check=True",
                instance_id,
            )
        env_valid = self._optional_environment_resolves(configuration, valid_environment_ids)
        curated_paths = {
            entry.collection_path for entry in self._builtin_view.list_entries()
        }
        coll_valid = configuration.library_collection_path in curated_paths
        if coll_valid and env_valid:
            return None
        return "built-in collection" if not coll_valid else "environment"

    def _library_unresolved_reference(
        self,
        instance_id: str,
        configuration: McpServerConfiguration,
        valid_environment_ids: set[str] | None,
    ) -> str | None:
        """Check an ordinary library row: environment, connection, then collection."""
        if configuration.environment_id is None:
            logger.debug(
                "mcp_registry_reconcile_standalone_library_server instance_id=%s "
                "library_id=%s skipping_environment_check=True",
                instance_id,
                configuration.library_id,
            )
        env_valid = self._optional_environment_resolves(configuration, valid_environment_ids)
        lib_valid = self._library_connection_resolves(configuration)
        coll_valid = False
        if lib_valid:
            coll_valid = self._ordinary_library_collection_resolves(configuration)
        if lib_valid and coll_valid and env_valid:
            return None
        if not lib_valid:
            return "library"
        if not coll_valid:
            logger.debug(
                "mcp_registry_ordinary_library_collection_unresolved "
                "instance_id=%s library_id=%s",
                instance_id,
                configuration.library_id,
            )
            return "library collection"
        return "environment"

    def _workspace_unresolved_reference(
        self,
        configuration: McpServerConfiguration,
        valid_collection_ids: set[str] | None,
        valid_environment_ids: set[str] | None,
    ) -> str | None:
        """Check a workspace row: collection and environment are both required."""
        coll_valid = self._required_reference_resolves(
            configuration.collection_id, valid_collection_ids, self._collection_lookup
        )
        env_valid = self._required_reference_resolves(
            configuration.environment_id, valid_environment_ids, self._environment_lookup
        )
        if coll_valid and env_valid:
            return None
        return "collection" if not coll_valid else "environment"

    def _optional_environment_resolves(
        self,
        configuration: McpServerConfiguration,
        valid_environment_ids: set[str] | None,
    ) -> bool:
        """Return True when an optional environment is absent or still resolves."""
        environment_id = configuration.environment_id
        if not environment_id:
            return True
        if valid_environment_ids is not None:
            return environment_id in valid_environment_ids
        return self._environment_lookup(environment_id) is not None

    @staticmethod
    def _required_reference_resolves(
        reference_id: str | None,
        valid_ids: set[str] | None,
        lookup: Callable[[str], object],
    ) -> bool:
        """Return True when a required reference is set and still resolves."""
        if reference_id is None:
            return False
        if valid_ids is not None:
            return reference_id in valid_ids
        return lookup(reference_id) is not None

    def _library_connection_resolves(self, configuration: McpServerConfiguration) -> bool:
        """Return True when the library service still knows the row's library."""
        if self.library_service is None:
            return False
        get_connection = getattr(self.library_service, "get_connection", None)
        if not callable(get_connection):
            return False
        return get_connection(configuration.library_id) is not None

    def _fail_unresolved_reference(
        self,
        instance_id: str,
        configuration: McpServerConfiguration,
        missing: str,
    ) -> None:
        """Stop the row's endpoint and mark it failed for the missing reference."""
        self.stop(instance_id)
        self._set_status(
            instance_id,
            "failed",
            f"{instance_id} cannot run: missing {missing} for port "
            f"{configuration.port}",
        )

    def refresh_environment(self, environment_id: str) -> None:
        """Replace environment snapshots only for servers selecting that ID."""
        environment = self._environment_lookup(environment_id)
        instance_ids = tuple(
            instance_id
            for instance_id, configuration in self._configurations.items()
            if configuration.environment_id == environment_id
        )
        if environment is None:
            for instance_id in instance_ids:
                self._set_status(
                    instance_id,
                    "failed",
                    f"{instance_id} cannot refresh: missing environment for "
                    f"port {self._configuration(instance_id).port}",
                )
            return

        from pypost.core.library_runtime_resolver import LibraryRuntimeResolver
        from pypost.models.library_manifest import LocalLibraryOverlay

        for instance_id in instance_ids:
            configuration = self._configuration(instance_id)
            if configuration.library_id:
                selection = configuration.library_selection
                if selection is None:
                    continue
                if configuration.bundled_library:
                    service = self._bundled_adapter
                    candidate_overlay = LocalLibraryOverlay(
                        library_id=PredefinedLibraryService.DEFAULT_LIBRARY_ID
                    )
                else:
                    service = self.library_service
                    candidate_overlay = None
                try:
                    resolved = LibraryRuntimeResolver(
                        library_service=service,
                        environment_lookup=self._environment_lookup,
                    ).resolve(
                        selection,
                        environment_id=environment_id,
                        candidate_overlay=candidate_overlay,
                    )
                except ValueError as exc:
                    logger.warning(
                        "mcp_registry_refresh_library_environment_failed "
                        "instance_id=%s library_id=%s bundled_library=%s error=%s",
                        instance_id,
                        configuration.library_id,
                        configuration.bundled_library,
                        exc,
                    )
                    continue
                logger.debug(
                    "mcp_registry_refresh_library_environment "
                    "instance_id=%s library_id=%s bundled_library=%s "
                    "variable_count=%d",
                    instance_id,
                    configuration.library_id,
                    configuration.bundled_library,
                    len(resolved.environment),
                )
                vars_dict = dict(resolved.environment)
                hidden_set = set(resolved.hidden_keys)
                overridable_set = set(resolved.overridable_keys)
            else:
                collection = (
                    self._collection_lookup(configuration.collection_id)
                    if configuration.collection_id
                    else None
                )
                if collection is not None:
                    vars_dict, hidden_set, overridable_set = (
                        self._merge_workspace_variables(collection, environment)
                    )
                else:
                    vars_dict = dict(environment.variables)
                    hidden_set = set(environment.hidden_keys)
                    overridable_set = set(environment.mcp_overridable_keys)

            runner = self._runners.get(instance_id)
            if isinstance(runner, ProcessServerRunner):
                runner.update_variables(vars_dict, hidden_set, overridable_set)
                continue

            manager = self._managers.get(instance_id)
            if manager is None:
                continue

            def supply_variables(snapshot: dict[str, str] = vars_dict) -> dict[str, str]:
                return dict(snapshot)

            def supply_hidden_keys(snapshot: set[str] = hidden_set) -> set[str]:
                return set(snapshot)

            def supply_overridable_keys(snapshot: set[str] = overridable_set) -> set[str]:
                return set(snapshot)

            manager.set_variable_supplier(supply_variables)
            manager.set_hidden_keys_supplier(supply_hidden_keys)
            manager.set_overridable_keys_supplier(supply_overridable_keys)

    def remove(self, instance_id: str) -> None:
        with self._operations.operation(instance_id):
            with self._reconfiguration_lock:
                pending = self._pending_reconfigurations.pop(instance_id, None)
            if pending is not None:
                pending.candidate_manager.stop_server()
            self.stop(instance_id)
            self._forget_instance(instance_id)

    def _forget_instance(self, instance_id: str) -> None:
        """Drop the removed instance's registry state under L2; the caller owns it."""
        with self._reconfiguration_lock:
            self._managers.pop(instance_id, None)
            self._runners.pop(instance_id, None)
            self._configurations.pop(instance_id, None)
            self._statuses.pop(instance_id, None)
            self._publish_instance_metrics()

    def is_running(self, instance_id: str) -> bool:
        if self._execution_mode == "process":
            runner = self._runners.get(instance_id)
            return runner is not None and runner.is_running()
        manager = self._managers.get(instance_id)
        return manager is not None and manager.is_running()

    def manager_for(self, instance_id: str) -> MCPServerManager:
        return self._managers[instance_id]

    def _on_worker_activity(self, instance_id: str, entry: McpActivityEntry) -> None:
        with self._activity_lock:
            log = self._process_activity_logs.get(instance_id)
            if log is None:
                log = McpActivityLog()
                self._process_activity_logs[instance_id] = log
        log.append(entry)

    def activity_entries(self, instance_id: str) -> list[McpActivityEntry]:
        """Return recorded activity entries for *instance_id* across execution modes."""
        if self._execution_mode == "process":
            with self._activity_lock:
                log = self._process_activity_logs.get(instance_id)
            if log is None:
                return []
            return log.get_entries()
        manager = self._managers.get(instance_id)
        if manager is None:
            return []
        return manager.activity_log.get_entries()

    def runner_for(
        self, instance_id: str
    ) -> ThreadServerRunner | ProcessServerRunner:
        """Return the lifecycle runner for ``instance_id``."""
        return self._runners[instance_id]

    def status(self, instance_id: str) -> McpServerStatus:
        self._refresh_async_failure(instance_id)
        if self._execution_mode == "process":
            runner = self._runners.get(instance_id)
            if runner is not None and runner.is_running():
                current = self._statuses[instance_id]
                if current.state == "starting":
                    self._set_status(instance_id, "running")
            return self._statuses[instance_id]
        manager = self._managers.get(instance_id)
        if manager is not None and manager.is_running():
            current = self._statuses[instance_id]
            if current.state == "starting":
                self._set_status(instance_id, "running")
        return self._statuses[instance_id]

    def list_statuses(self) -> list[McpServerStatus]:
        return [self._statuses[key] for key in self._configurations]

    def list_configurations(self) -> list[McpServerConfiguration]:
        """Return independent configuration copies in their persisted order."""
        return [
            configuration.model_copy(deep=True)
            for configuration in self._configurations.values()
        ]

    def wait_for_state(self, instance_id: str, state: ServerState, timeout: float) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.status(instance_id).state == state:
                return True
            time.sleep(0.02)
        return self.status(instance_id).state == state

    def _refresh_async_failure(self, instance_id: str) -> None:
        if self._execution_mode == "process":
            runner = self._runners.get(instance_id)
            if runner is None or runner.last_start_error is None:
                return
            configuration = self._configuration(instance_id)
            current = self._statuses[instance_id]
            if current.state not in ("stopped", "failed"):
                self._set_status(
                    instance_id,
                    "failed",
                    f"{instance_id} on port {configuration.port}: "
                    f"{runner.last_start_error}",
                )
            return
        manager = self._managers.get(instance_id)
        if manager is None or manager.last_start_error is None:
            return
        configuration = self._configuration(instance_id)
        current = self._statuses[instance_id]
        # An explicit Stop wins over a stale worker error from the cancelled
        # startup/reconfiguration attempt.
        if current.state != "stopped":
            self._set_status(
                instance_id,
                "failed",
                f"{instance_id} on port {configuration.port}: {manager.last_start_error}",
            )

    def _configuration(self, instance_id: str) -> McpServerConfiguration:
        try:
            return self._configurations[instance_id]
        except KeyError as exc:
            raise KeyError(f"Unknown MCP server instance: {instance_id}") from exc

    def _runtime_inputs(
        self, configuration: McpServerConfiguration
    ) -> tuple[list, dict[str, str], set[str], set[str]] | None:
        if configuration.server_type == "proxy":
            env_vars = {}
            hidden_keys = set()
            overridable_keys = set()
            if configuration.environment_id:
                environment = self._environment_lookup(configuration.environment_id)
                if environment is not None:
                    env_vars = dict(environment.variables)
                    hidden_keys = set(environment.hidden_keys)
                    overridable_keys = set(environment.mcp_overridable_keys)
            return ([], env_vars, hidden_keys, overridable_keys)

        if configuration.library_id:
            from pypost.core.library_runtime_resolver import LibraryRuntimeResolver
            from pypost.models.library_manifest import LocalLibraryOverlay

            selection = configuration.library_selection
            if selection is None:
                return None

            if configuration.bundled_library:
                curated_paths = {
                    entry.collection_path for entry in self._builtin_view.list_entries()
                }
                if configuration.library_collection_path not in curated_paths:
                    return None
                service = self._bundled_adapter
                candidate_overlay = LocalLibraryOverlay(
                    library_id=PredefinedLibraryService.DEFAULT_LIBRARY_ID
                )
            else:
                service = self.library_service
                candidate_overlay = None

            try:
                runtime = LibraryRuntimeResolver(
                    library_service=service,
                    environment_lookup=self._environment_lookup,
                ).resolve(
                    selection,
                    environment_id=configuration.environment_id,
                    candidate_overlay=candidate_overlay,
                )
            except ValueError:
                return None
            return (
                runtime.collection_requests,
                runtime.environment,
                runtime.hidden_keys,
                runtime.overridable_keys,
            )
        if not configuration.collection_id or not configuration.environment_id:
            return None
        collection = self._collection_lookup(configuration.collection_id)
        environment = self._environment_lookup(configuration.environment_id)
        if collection is None or environment is None:
            return None
        vars_dict, hidden_set, overridable_set = self._merge_workspace_variables(
            collection, environment
        )
        return (
            [request.model_copy(deep=True) for request in collection.requests],
            vars_dict,
            hidden_set,
            overridable_set,
        )

    def _ordinary_library_collection_resolves(
        self, configuration: McpServerConfiguration
    ) -> bool:
        """Return True when the ordinary library collection still resolves.

        Mirrors ``LibraryRuntimeResolver`` collection-readability checks
        (connected library, manifest path membership, readable file) without
        running variable-layer resolution.
        """
        from pypost.core.collection_serializer import (
            CollectionSerializationError, read_collection_file,
        )
        from pypost.models.library_manifest import ManifestDiagnosticError
        from pypost.core.library_manifest import (
            find_and_read_manifest,
            validate_manifest_collections,
        )

        selection = configuration.library_selection
        if selection is None or self.library_service is None:
            return False
        get_connection = getattr(self.library_service, "get_connection", None)
        if not callable(get_connection):
            return False
        record = get_connection(configuration.library_id)
        if record is None:
            return False
        path_method = getattr(self.library_service, "resolve_path", None)
        if callable(path_method):
            root = path_method(record)
        else:
            root = getattr(record, "local_path", None)
        if root is None:
            return False
        root_path = Path(root)
        try:
            manifest, _ = find_and_read_manifest(root_path)
        except (ManifestDiagnosticError, OSError, ValueError):
            return False
        if manifest.id != selection.get("manifest_id"):
            return False
        if validate_manifest_collections(manifest, manifest_dir=root_path):
            return False
        relative = str(selection.get("path") or "")
        if relative not in manifest.collections:
            return False
        try:
            read_collection_file(root_path / relative)
        except (CollectionSerializationError, ValueError):
            return False
        return True

    def _missing_reference(self, configuration: McpServerConfiguration) -> str:
        if configuration.server_type == "proxy":
            return "environment"
        if configuration.bundled_library:
            return "built-in collection"
        if configuration.library_id:
            return "library, manifest, collection, or profile"
        if (
            not configuration.collection_id
            or self._collection_lookup(configuration.collection_id) is None
        ):
            return "collection"
        return "environment"

    @staticmethod
    def _start_manager(
        manager: MCPServerManager,
        configuration: McpServerConfiguration,
        runtime: tuple[list, dict[str, str], set[str], set[str]],
    ) -> None:
        tools, variables, hidden_keys, overridable_keys = runtime
        manager.set_variable_supplier(lambda: dict(variables))
        manager.set_hidden_keys_supplier(lambda: set(hidden_keys))
        manager.set_overridable_keys_supplier(lambda: set(overridable_keys))
        logger.debug(
            "mcp_registry_manager_starting instance_id=%s server_type=%s "
            "standalone=%s tool_count=%d",
            configuration.id,
            configuration.server_type,
            configuration.environment_id is None,
            len(tools),
        )
        if configuration.server_type == "proxy":
            manager.start_proxy_server(
                port=configuration.port,
                upstream_url=configuration.upstream_url or "",
                upstream_transport=configuration.upstream_transport,
                headers=configuration.headers,
                host=configuration.host,
                name=configuration.name or configuration.id,
                timeout=configuration.timeout,
            )
        else:
            manager.start_server(configuration.port, tools, configuration.host)

    def _complete_reconfiguration(
        self, instance_id: str, candidate: MCPServerManager
    ) -> None:
        with self._operations.operation(instance_id):
            pending = self._claim_pending_candidate(instance_id, candidate, commit=True)
            if pending is None:
                return
            pending.previous_manager.stop_server()
            self._set_status(instance_id, "running")
            self.reconfiguration_finished.emit(instance_id, True)

    def _claim_pending_candidate(
        self, instance_id: str, candidate: MCPServerManager, *, commit: bool
    ) -> _PendingReconfiguration | None:
        """Claim the pending candidate once under L2 (FR-R3); commit or restore its row."""
        with self._reconfiguration_lock:
            pending = self._pending_reconfigurations.get(instance_id)
            if pending is None or pending.candidate_manager is not candidate:
                return None
            self._pending_reconfigurations.pop(instance_id)
            if commit:
                self._configurations[instance_id] = pending.replacement
                self._managers[instance_id] = candidate
            else:
                self._configurations[instance_id] = pending.previous_configuration
                self._managers[instance_id] = pending.previous_manager
            return pending

    def _watch_reconfiguration(
        self, instance_id: str, candidate: MCPServerManager
    ) -> None:
        """Finish or roll back a candidate when Qt has no running event loop.

        Normal desktop operation delivers the manager signals through Qt. The
        watcher provides the same state transition in headless callers and
        tests, where those cross-thread queued signals otherwise remain
        undispatched.
        """
        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if candidate.is_listening:
                self._complete_reconfiguration(instance_id, candidate)
                return
            if candidate.last_start_error is not None:
                self._rollback_reconfiguration(
                    instance_id, candidate, candidate.last_start_error
                )
                return
            time.sleep(0.02)
        self._rollback_reconfiguration(
            instance_id,
            candidate,
            "replacement startup timed out before the endpoint became available",
        )

    def _rollback_reconfiguration(
        self, instance_id: str, candidate: MCPServerManager, message: str
    ) -> None:
        with self._operations.operation(instance_id):
            pending = self._claim_pending_candidate(instance_id, candidate, commit=False)
            if pending is None:
                return
            candidate.stop_server()
            logger.warning(
                "mcp_registry_reconfigure_rolled_back instance_id=%s port=%d reason=%s",
                instance_id,
                pending.replacement.port,
                message,
            )
            self._restore_previous_manager(instance_id, pending)
            self.reconfiguration_finished.emit(instance_id, False)

    def _restore_previous_manager(
        self, instance_id: str, pending: _PendingReconfiguration
    ) -> None:
        """Report, or restart, the previous endpoint after a rolled-back candidate."""
        if pending.previous_manager.is_running():
            self._set_status(
                instance_id,
                "running",
                "Replacement failed; the previous endpoint remains available.",
            )
            return
        runtime = self._runtime_inputs(pending.previous_configuration)
        if runtime is None:
            self._set_status(
                instance_id,
                "failed",
                f"{instance_id} rollback failed: missing "
                f"{self._missing_reference(pending.previous_configuration)}",
            )
            return
        self._set_status(instance_id, "starting")
        self._start_manager(pending.previous_manager, pending.previous_configuration, runtime)

    def _validate_available_port(self, configuration: McpServerConfiguration) -> None:
        """Reject a globally reserved port without changing registry state."""
        for instance_id, existing in self._configurations.items():
            if instance_id != configuration.id and existing.port == configuration.port:
                raise ValueError(
                    f"MCP server port {configuration.port} is already used by {instance_id}"
                )

    def _validate_replacement_references(
        self, instance_id: str, configuration: McpServerConfiguration
    ) -> None:
        if configuration.server_type == "local":
            if configuration.bundled_library:
                curated_paths = {
                    entry.collection_path for entry in self._builtin_view.list_entries()
                }
                if configuration.library_collection_path not in curated_paths:
                    raise ValueError(
                        f"MCP server {instance_id} references a missing built-in collection"
                    )
            elif configuration.library_id:
                if self.library_service is not None:
                    get_connection = getattr(self.library_service, "get_connection", None)
                    if callable(get_connection) and (
                        get_connection(configuration.library_id) is None
                    ):
                        raise ValueError(f"MCP server {instance_id} references a missing library")
                    if not self._ordinary_library_collection_resolves(configuration):
                        raise ValueError(
                            f"MCP server {instance_id} references a missing library collection"
                        )
            elif (
                not configuration.collection_id
                or self._collection_lookup(configuration.collection_id) is None
            ):
                raise ValueError(f"MCP server {instance_id} references a missing collection")
        if (
            configuration.environment_id
            and self._environment_lookup(configuration.environment_id) is None
        ):
            raise ValueError(f"MCP server {instance_id} references a missing environment")

    @staticmethod
    def _detect_address_family(host: str) -> socket.AddressFamily:
        return detect_address_family(host)

    @staticmethod
    def _validate_os_port(host: str, port: int) -> None:
        """Preflight an external bind conflict before stopping a live endpoint."""
        try:
            validate_host_and_port(host, port)
        except ValueError as exc:
            logger.warning(
                "mcp_server_registry_port_validation_failed host=%s port=%d error=%s",
                host,
                port,
                exc,
            )
            raise

    def _reconfigure_process(
        self,
        instance_id: str,
        replacement: McpServerConfiguration,
        runtime: tuple[list, dict[str, str], set[str], set[str]],
    ) -> None:
        """Replace a process worker; the caller owns the instance, L2 is held only for state."""
        previous = self._active_process_runner(instance_id, replacement)
        if previous is None:
            return
        old_spec = previous.start_snapshot
        candidate = self._new_process_runner(instance_id, previous.supervisor)
        tools, variables, hidden, overridable = runtime
        spec = ServerStartSpec(replacement, tools, variables, hidden, overridable)
        same_endpoint = (
            replacement.host, replacement.port
        ) == (old_spec.configuration.host, old_spec.configuration.port)
        phase = "previous_stop"
        self._set_status(instance_id, "starting")
        try:
            if same_endpoint and not previous.stop():
                raise RuntimeError("previous worker not reclaimed")
            phase = "candidate_start"
            candidate.start(spec)
            if not candidate.is_running():
                raise RuntimeError("candidate not running")
            phase = "previous_stop"
            if not same_endpoint and not previous.stop():
                raise RuntimeError("previous worker not reclaimed")
            phase = "candidate_liveness"
            if not candidate.is_running():
                raise RuntimeError("candidate exited before commit")
        # Last-resort boundary: reclaim the candidate and restore service.
        except Exception as exc:
            logger.warning(
                "mcp_registry_reconfigure_failed instance_id=%s phase=%s traceback=%s",
                instance_id, phase, safe_traceback(exc),
            )
            cleaned = self._reclaim_process_candidate(instance_id, candidate)
            restored = previous.is_running()
            if cleaned and not restored and not previous.worker_is_alive():
                phase = "restore"
                recovery = self._new_process_runner(instance_id, previous.supervisor)
                try:
                    recovery.start(old_spec)
                    restored = recovery.is_running()
                # Last-resort boundary: clean up even a failed recovery.
                except Exception as restore_error:
                    logger.warning(
                        "mcp_registry_restore_failed instance_id=%s traceback=%s",
                        instance_id, safe_traceback(restore_error),
                    )
                    restored = False
                if restored:
                    self._commit_process_runner(instance_id, recovery)
                else:
                    self._reclaim_process_candidate(instance_id, recovery)
            message = f"Process reconfiguration rejected ({phase})"
            if not cleaned or not restored:
                message += "; service restoration or cleanup failed"
            self._set_status(
                instance_id, "running" if cleaned and restored else "failed", message
            )
            logger.warning(
                "mcp_registry_process_reconfigure_rejected instance_id=%s phase=%s "
                "restored=%s cleaned=%s", instance_id, phase, restored, cleaned,
            )
            self.reconfiguration_finished.emit(instance_id, False)
            return
        self._commit_process_runner(instance_id, candidate, replacement)
        self._set_status(instance_id, "running")
        logger.info("mcp_registry_process_reconfigured instance_id=%s", instance_id)
        self.reconfiguration_finished.emit(instance_id, True)

    def _active_process_runner(
        self, instance_id: str, replacement: McpServerConfiguration
    ) -> ProcessServerRunner | None:
        """Return the live runner to replace, or commit ``replacement`` for an idle row.

        Liveness is read with L2 released: supervisor readers may wait for a pending reap.
        The caller owns the instance, so the runner cannot change in between.
        """
        with self._reconfiguration_lock:
            previous = self._runners.get(instance_id)
        if isinstance(previous, ProcessServerRunner) and (
            previous.is_running() or previous.is_restarting()
        ):
            return previous
        with self._reconfiguration_lock:
            self._configurations[instance_id] = replacement.model_copy(deep=True)
        return None

    def _new_process_runner(
        self, instance_id: str, supervisor: McpProcessSupervisor
    ) -> ProcessServerRunner:
        """Create a new-generation runner and map its worker id to ``instance_id``."""
        runner = ProcessServerRunner(f"{instance_id}:{uuid4().hex}", supervisor=supervisor)
        with self._reconfiguration_lock:
            self._worker_instances[runner.worker_id] = instance_id
        return runner

    def _commit_process_runner(
        self,
        instance_id: str,
        runner: ProcessServerRunner,
        configuration: McpServerConfiguration | None = None,
    ) -> None:
        """Make ``runner`` (and ``configuration``, when given) current under L2."""
        with self._reconfiguration_lock:
            self._runners[instance_id] = runner
            if configuration is not None:
                self._configurations[instance_id] = configuration.model_copy(deep=True)

    def _reclaim_process_candidate(
        self, instance_id: str, runner: ProcessServerRunner
    ) -> bool:
        try:
            if runner.stop():
                return True
        # Last-resort boundary: retain the runner for later cleanup.
        except Exception as exc:
            logger.warning(
                "mcp_registry_reclaim_failed instance_id=%s traceback=%s",
                instance_id, safe_traceback(exc),
            )
        with self._reconfiguration_lock:
            self._process_cleanup.setdefault(instance_id, []).append(runner)
        return False

    def _start_process_runner(
        self,
        instance_id: str,
        configuration: McpServerConfiguration,
        runtime: tuple[list, dict[str, str], set[str], set[str]],
    ) -> None:
        """Start a process worker; the caller owns the instance, L2 is held only for state."""
        tools, variables, hidden_keys, overridable_keys = runtime
        runner = self._install_process_runner(instance_id)
        if runner is None:
            return
        self._set_status(instance_id, "starting")
        spec = ServerStartSpec(
            configuration=configuration,
            tools=list(tools),
            variables=dict(variables),
            hidden_keys=set(hidden_keys),
            overridable_keys=set(overridable_keys),
        )
        try:
            runner.start(spec)
        # Last-resort boundary: mark the failed server before returning.
        except Exception as exc:
            logger.warning(
                "mcp_registry_process_start_failed instance_id=%s traceback=%s",
                instance_id, safe_traceback(exc),
            )
            self._set_status(
                instance_id,
                "failed",
                f"{instance_id} on port {configuration.port}: {exc}",
            )
            return
        self._set_status(instance_id, "running")

    def _install_process_runner(self, instance_id: str) -> ProcessServerRunner | None:
        """Install a new current runner under L2; ``None`` if one is already running.

        Liveness is read with L2 released: supervisor readers may wait for a pending reap.
        The caller owns the instance, so the runner cannot change in between.
        """
        with self._reconfiguration_lock:
            runner = self._runners.get(instance_id)
        if isinstance(runner, ProcessServerRunner) and runner.is_running():
            return None
        with self._reconfiguration_lock:
            if self._process_supervisor is None:
                self._process_supervisor = McpProcessSupervisor(
                    on_unexpected_exit=self._on_worker_unexpected_exit,
                    on_worker_restarting=self._on_worker_restarting,
                    on_worker_restarted=self._on_worker_restarted,
                    on_activity=self._on_worker_activity,
                    restart_policy=self._restart_policy,
                    resource_limits=self._resource_limits,
                    heartbeat_policy=self._heartbeat_policy,
                )
            runner = ProcessServerRunner(instance_id, supervisor=self._process_supervisor)
            self._runners[instance_id] = runner
            self._worker_instances[runner.worker_id] = instance_id
            return runner

    # Supervisor callbacks run on the monitor / restart threads. They never wait for an
    # operation: while another thread owns the instance the event is deferred and applied
    # by that thread when its operation finishes (PYPOST-1647 FR-R5).

    def _on_worker_unexpected_exit(
        self, worker_id: str, exitcode: int | None
    ) -> None:
        self._operations.run_or_defer(
            self._instance_for_worker(worker_id),
            partial(self._handle_worker_unexpected_exit, worker_id, exitcode),
        )

    def _on_worker_restarting(
        self, worker_id: str, attempt: int, delay_s: float, exitcode: int | None
    ) -> None:
        self._operations.run_or_defer(
            self._instance_for_worker(worker_id),
            partial(self._handle_worker_restarting, worker_id, attempt, delay_s, exitcode),
        )

    def _instance_for_worker(self, worker_id: str) -> str | None:
        """Instance of any runner generation that used ``worker_id`` (the gate key)."""
        with self._reconfiguration_lock:
            return self._worker_instances.get(worker_id)

    def _current_instance_for_worker(self, worker_id: str) -> str | None:
        """Instance whose current runner is ``worker_id``: the generation filter."""
        with self._reconfiguration_lock:
            return next(
                (
                    key
                    for key, runner in self._runners.items()
                    if isinstance(runner, ProcessServerRunner) and runner.worker_id == worker_id
                ),
                None,
            )

    def _handle_worker_restarting(
        self, worker_id: str, attempt: int, delay_s: float, exitcode: int | None
    ) -> None:
        instance_id = self._current_instance_for_worker(worker_id)
        if instance_id is None:
            return
        configuration = self._configurations.get(instance_id)
        port = configuration.port if configuration is not None else 0
        current = self._statuses.get(instance_id)
        if current is not None and current.state == "stopped":
            return
        max_retries = (
            self._restart_policy.max_retries
            if self._restart_policy is not None
            else 3
        )
        logger.info(
            "mcp_registry_worker_restarting instance_id=%s port=%d attempt=%d "
            "max_retries=%d delay_s=%.2f exitcode=%s",
            instance_id,
            port,
            attempt,
            max_retries,
            delay_s,
            exitcode,
        )
        message = (
            f"Restarting after unexpected exit "
            f"(attempt {attempt}/{max_retries}, delay {delay_s:.1f}s)"
        )
        self._set_status(instance_id, "starting", message)

    def _on_worker_restarted(self, worker_id: str, attempt: int) -> None:
        self._operations.run_or_defer(
            self._instance_for_worker(worker_id),
            partial(self._handle_worker_restarted, worker_id, attempt),
        )

    def _handle_worker_restarted(self, worker_id: str, attempt: int) -> None:
        instance_id = self._current_instance_for_worker(worker_id)
        if instance_id is None:
            return
        current = self._statuses.get(instance_id)
        if current is not None and current.state == "stopped":
            return
        logger.info(
            "mcp_registry_worker_restarted instance_id=%s attempt=%d",
            instance_id,
            attempt,
        )
        self._set_status(instance_id, "running")

    def _handle_worker_unexpected_exit(
        self, worker_id: str, exitcode: int | None
    ) -> None:
        # Retired/candidate events cannot mutate the currently accepted generation.
        instance_id = self._current_instance_for_worker(worker_id)
        if instance_id is None:
            return
        configuration = self._configurations.get(instance_id)
        port = configuration.port if configuration is not None else 0
        current = self._statuses.get(instance_id)
        logger.error(
            "mcp_registry_unexpected_child_exit instance_id=%s port=%d "
            "exitcode=%s prior_state=%s",
            instance_id,
            port,
            exitcode,
            None if current is None else current.state,
        )
        runner = self._runners.get(instance_id)
        last_error = None
        if isinstance(runner, ProcessServerRunner):
            last_error = runner.supervisor.last_error(runner.worker_id)
            err_msg = last_error or f"unexpected worker exit (exitcode={exitcode})"
            runner.mark_failed(err_msg)
        if current is not None and current.state == "stopped":
            return
        failure_msg = (
            f"{instance_id} on port {port}: {last_error}"
            if last_error
            else f"{instance_id} on port {port}: unexpected worker exit (exitcode={exitcode})"
        )
        self._set_status(
            instance_id,
            "failed",
            failure_msg,
        )

    def _new_manager(self, instance_id: str, port: int) -> MCPServerManager:
        manager = MCPServerManager(metrics=self._metrics, template_service=self._template_service)

        def on_status_changed(running: bool) -> None:
            """Keep an asynchronous startup failure from becoming ``stopped``.

            ``MCPServerManager`` emits ``start_failed`` and then its legacy
            ``status_changed(False)`` signal.  The registry's lifecycle gauge
            must retain the failed state immediately, rather than relying on a
            later UI status read to restore it.
            """
            if running:
                self._set_status(instance_id, "running")
                return
            message = manager.last_start_error
            if message is not None:
                self._set_status(
                    instance_id,
                    "failed",
                    f"{instance_id} on port {port}: {message}",
                )
                return
            self._set_status(instance_id, "stopped")

        manager.status_changed.connect(on_status_changed)
        manager.start_failed.connect(
            lambda message: self._set_status(
                instance_id, "failed", f"{instance_id} on port {port}: {message}"
            )
        )
        return manager

    def _set_status(self, instance_id: str, state: ServerState, message: str = "") -> None:
        status = McpServerStatus(instance_id, state, message)
        self._statuses[instance_id] = status
        logger.info(
            "mcp_registry_status instance_id=%s state=%s message_present=%s",
            instance_id,
            state,
            bool(message),
        )
        self._publish_instance_metrics()
        self.status_changed.emit(instance_id, state, message)

    def _publish_instance_metrics(self) -> None:
        if self._metrics is None:
            return
        # A snapshot: other instances' operations write statuses concurrently now.
        statuses = tuple(self._statuses.values())
        counts = {
            state: sum(status.state == state for status in statuses)
            for state in ("stopped", "starting", "running", "failed")
        }
        self._metrics.set_mcp_server_instance_counts(counts)
