"""MCP endpoint composition, persistence and lifecycle control (PYPOST-1071).

Extracted from ``MainWindow``: PYPOST-1044 placed multi-server registry construction,
persisted-configuration mutation and endpoint lifecycle commands into the composition
root, which is neither its documented responsibility nor a testable seam. The window now
composes this controller and keeps only the startup readiness gate.
"""
from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any, Callable

from pypost.core.config_manager import ConfigManager
from pypost.core.mcp_activity_log import McpActivityEntry
from pypost.core.mcp_server_registry import MCPServerRegistry, McpServerStatus
from pypost.core.metrics_protocol import MetricsTrackerProtocol, resolve_metrics
from pypost.core.qt.mcp_server import MCPServerManager
from pypost.core.template_service import TemplateService
from pypost.models.library_manifest import LocalLibraryOverlay
from pypost.models.models import Collection, Environment
from pypost.models.settings import AppSettings, McpServerConfiguration
from pypost.ui.mcp_persistence_transaction import (
    CheckedSettingsStore,
    ConfigManagerSettingsStore,
    LibraryMcpSaveTransaction,
    McpPersistenceError,
    PersistenceDiagnostic,
    RollbackResult,
    SaveResult,
    classify_persistence_exception,
    raise_persistence_error_from_save_result,
)
from pypost.ui.mcp_port_validation import validate_app_settings_payload

logger = logging.getLogger(__name__)

__all__ = [
    "CheckedSettingsStore",
    "ConfigManagerSettingsStore",
    "LibraryMcpSaveTransaction",
    "McpPersistenceError",
    "McpServerSettingsController",
    "PersistenceDiagnostic",
    "RollbackResult",
    "SaveResult",
    "classify_persistence_exception",
]


class McpServerSettingsController:
    """Owns MCP composition, persisted endpoint rows, and per-instance lifecycle.

    ``settings_provider`` is a callable rather than a stored value because the composition
    root replaces its ``AppSettings`` instance whenever the settings dialog commits.
    """
    def __init__(
        self,
        *,
        settings_provider: Callable[[], AppSettings] | None = None,
        config_manager: ConfigManager | None = None,
        collection_lookup: Callable[[str], Collection | None] | None = None,
        environment_lookup: Callable[[str], Environment | None] | None = None,
        metrics: MetricsTrackerProtocol | None = None,
        template_service: TemplateService | None = None,
        mcp_manager: MCPServerManager | None = None,
        registry: MCPServerRegistry | None = None,
        library_service=None,
    ) -> None:
        if library_service is None:
            from pypost.core.library_manager_service import LibraryManagerService

            library_service = LibraryManagerService()
        self._config_manager = config_manager
        self._metrics = resolve_metrics(metrics)
        self._standalone_settings = (
            config_manager.load_config()
            if config_manager is not None and hasattr(config_manager, "load_config")
            else AppSettings()
        )
        self._settings_provider = settings_provider or (lambda: self._standalone_settings)
        if mcp_manager is not None:
            logger.debug("mcp_manager_source source=injected")
            self.manager = mcp_manager
        else:
            logger.debug("mcp_manager_source source=new")
            self.manager = MCPServerManager(
                metrics=metrics, template_service=template_service
            )
        if registry is not None:
            logger.debug("mcp_registry_source source=injected")
            self.registry = registry
            if getattr(self.registry, "library_service", None) is None:
                self.registry.library_service = library_service
            if environment_lookup is not None:
                self.registry._environment_lookup = environment_lookup
        else:
            logger.debug("mcp_registry_source source=new")
            self.registry = MCPServerRegistry(
                collection_lookup=collection_lookup or (lambda _id: None),
                environment_lookup=environment_lookup or (lambda _id: None),
                metrics=metrics,
                template_service=template_service,
                library_service=library_service,
                execution_mode=self._settings_provider().mcp_execution_mode,
                restart_policy=self._settings_provider().mcp_restart_policy,
                resource_limits=self._settings_provider().mcp_resource_limits,
                heartbeat_policy=self._settings_provider().mcp_heartbeat_policy,
            )
        self.registry.reconfiguration_finished.connect(
            self._on_mcp_server_reconfiguration_finished
        )
        self._load_persisted_mcp_servers()

    def save_library_server(self, configuration, selection, handoff) -> None:
        """Validate and install a library row while preserving stable identity."""
        from pypost.core.library_runtime_resolver import LibraryRuntimeResolver

        resolver = LibraryRuntimeResolver(
            library_service=self.registry.library_service,
            environment_lookup=getattr(self.registry, "_environment_lookup", None),
            metrics=self._metrics,
        )
        overlay_manager = getattr(self.registry.library_service, "overlay_manager", None)
        library_id = str(selection.get("library_id") or "")
        overlay_snapshot = (
            overlay_manager.get_overlay(library_id)
            if overlay_manager is not None and library_id
            else None
        )
        overlay_candidate = self._overlay_candidate(
            handoff, overlay_snapshot, library_id
        )
        candidate_overlay = LocalLibraryOverlay.model_validate(overlay_candidate)
        resolver.resolve(
            selection, configuration.environment_id, candidate_overlay=candidate_overlay
        )
        configuration = configuration.model_copy(
            update={
                "library_id": selection["library_id"],
                "manifest_id": selection["manifest_id"],
                "library_collection_path": selection["path"],
                "library_collection_index": selection.get("index"),
            }
        )
        previous_settings = deepcopy(self._settings)
        candidate, updated_rows = self._build_validated_candidate(
            previous_settings, configuration
        )
        previous_registry = self.registry.snapshot()
        store = self._checked_store(overlay_manager=overlay_manager)
        transaction = LibraryMcpSaveTransaction(
            store=store, previous=previous_settings, candidate=candidate,
            overlay=overlay_candidate,
            registry=self.registry, registry_snapshot=previous_registry,
            overlay_manager=overlay_manager, overlay_snapshot=overlay_snapshot,
            metrics=self._metrics,
        )
        self.registry.validate_library_candidate(
            configuration, candidate_overlay=candidate_overlay
        )
        result = transaction.commit()
        if not result.committed:
            raise_persistence_error_from_save_result(result)
        try:
            self.registry.install_library_candidate(
                configuration, candidate_overlay=candidate_overlay
            )
        except Exception as error:
            rollback = transaction.rollback()
            logger.warning(
                "mcp_library_registry_install_failed server_id=%s "
                "failure_type=%s rollback_restored=%s",
                configuration.id,
                type(error).__name__,
                "true" if rollback.restored else "false",
            )
            if not rollback.restored:
                msg = rollback.safe_message or "MCP library state could not be restored"
                if not msg.startswith("rollback_failure:"):
                    msg = f"rollback_failure: {msg}"
                raise McpPersistenceError(
                    msg,
                    category="rollback_failure",
                    stage=rollback.stage or "rollback_settings",
                    failure_type=rollback.failure_type,
                    rollback_failed=True,
                ) from error
            self.registry.restore_snapshot(previous_registry)
            raise
        self._settings.mcp_servers = updated_rows

    @staticmethod
    def _overlay_candidate(handoff, current, library_id: str) -> dict[str, Any]:
        """Turn picker handoff data into a complete persisted overlay snapshot."""
        base = current.model_dump(mode="json") if isinstance(current, LocalLibraryOverlay) else {}
        payload = handoff
        if isinstance(handoff, dict) and isinstance(handoff.get("overlay"), dict):
            payload = handoff["overlay"]
        elif hasattr(handoff, "overlay"):
            payload = getattr(handoff, "overlay")
        if isinstance(payload, LocalLibraryOverlay):
            payload = payload.model_dump(mode="json")
        if isinstance(payload, dict) and any(
            key in payload for key in ("active_profile", "secrets", "overrides")
        ):
            base.update(deepcopy(payload))
        base["library_id"] = library_id
        return LocalLibraryOverlay.model_validate(base).model_dump(mode="json")

    def reload_mcp_servers(self) -> list[McpServerConfiguration]:
        if self._config_manager is not None and hasattr(self._config_manager, "load_config_strict"):
            loaded = self._config_manager.load_config_strict()
            self._settings.mcp_servers = loaded.mcp_servers
            self.registry.clear()
            self._load_persisted_mcp_servers()
        return self.mcp_server_configurations()

    def _checked_store(self, *, overlay_manager=None):
        if self._config_manager is not None and hasattr(self._config_manager, "load_config_strict"):
            return ConfigManagerSettingsStore(self._config_manager, overlay_manager)
        return CheckedSettingsStore()

    # -- readiness gate and shutdown, driven by the composition root ------------------

    def start_enabled(self) -> None:
        """Start every enabled endpoint.

        The registry intentionally starts only after both stable ID sources are
        populated, so the composition root owns the call site. A missing collection or
        environment row fails independently inside the registry.
        """
        self.registry.start_enabled()

    def stop_all(self) -> None:
        self.registry.stop_all()

    # -- McpServerController protocol -------------------------------------------------

    def mcp_server_configurations(self) -> list[McpServerConfiguration]:
        """Return independent server rows from persisted application settings."""
        return [
            configuration.model_copy(deep=True)
            for configuration in self._settings.mcp_servers
        ]

    def mcp_server_count(self) -> int:
        """Return the number of configured server rows without copying them."""
        return len(self._settings.mcp_servers)

    def mcp_server_status(self, instance_id: str) -> McpServerStatus:
        """Return the current status for one configured endpoint."""
        return self.registry.status(instance_id)

    def mcp_server_activity(self, instance_id: str) -> list[McpActivityEntry]:
        """Return activity for only the requested instance, if it has started."""
        try:
            manager = self.registry.manager_for(instance_id)
        except KeyError:
            # An empty activity list otherwise looks identical to "endpoint never
            # started", which is the first question asked about a silent endpoint.
            logger.debug("mcp_server_activity_unavailable instance_id=%s", instance_id)
            return []
        return manager.activity_log.get_entries()

    def upsert_mcp_server(self, configuration: McpServerConfiguration) -> None:
        """Save one endpoint configuration without disturbing other endpoints."""
        if configuration.bundled_library:
            curated_paths = {
                entry.collection_path for entry in self.registry._builtin_view.list_entries()
            }
            if configuration.library_collection_path not in curated_paths:
                raise ValueError(
                    f"builtin_invalid: uncurated built-in collection path "
                    f"'{configuration.library_collection_path}'"
                )
            selection = configuration.library_selection
            if selection is None:
                raise ValueError("builtin_invalid: built-in identity is incomplete")
            from pypost.core.library_runtime_resolver import LibraryRuntimeResolver
            from pypost.core.predefined_library import PredefinedLibraryService
            from pypost.models.library_manifest import LocalLibraryOverlay

            LibraryRuntimeResolver(
                library_service=self.registry._bundled_adapter,
                environment_lookup=getattr(self.registry, "_environment_lookup", None),
                metrics=self._metrics,
            ).resolve(
                selection,
                configuration.environment_id,
                candidate_overlay=LocalLibraryOverlay(
                    library_id=PredefinedLibraryService.DEFAULT_LIBRARY_ID
                ),
            )
            self._upsert_persisted_configuration(configuration)
            return

        if configuration.library_id:
            selection = configuration.library_selection
            if selection is None:
                raise ValueError("library_invalid: library identity is incomplete")
            from pypost.core.library_runtime_resolver import LibraryRuntimeResolver
            handoff = LibraryRuntimeResolver(
                library_service=self.registry.library_service,
                environment_lookup=getattr(self.registry, "_environment_lookup", None),
            ).resolve(selection, configuration.environment_id)
            self.save_library_server(configuration, selection, handoff)
            return
        self._upsert_persisted_configuration(configuration)

    def remove_mcp_server(self, instance_id: str) -> None:
        """Stop and remove exactly one persisted endpoint."""
        self.registry.remove(instance_id)
        self._settings.mcp_servers = [
            configuration
            for configuration in self._settings.mcp_servers
            if configuration.id != instance_id
        ]
        self._save_mcp_server_configurations("remove")

    def start_mcp_server(self, instance_id: str) -> None:
        """Explicitly enable and launch one endpoint for this and future sessions."""
        configuration = self._mcp_server_configuration(instance_id)
        enabled = configuration.model_copy(update={"enabled": True})
        self.registry.upsert(enabled)
        self._replace_mcp_server_configuration(enabled, "start")
        self.registry.start(instance_id)

    def stop_mcp_server(self, instance_id: str) -> None:
        """Explicitly disable and stop one endpoint without touching its peers."""
        configuration = self._mcp_server_configuration(instance_id)
        disabled = configuration.model_copy(update={"enabled": False})
        self.registry.upsert(disabled)
        self._replace_mcp_server_configuration(disabled, "stop")
        self.registry.stop(instance_id)

    # -- internals --------------------------------------------------------------------

    @property
    def _settings(self) -> AppSettings:
        return self._settings_provider()

    def _on_mcp_server_reconfiguration_finished(
        self, instance_id: str, committed: bool
    ) -> None:
        """Persist a running-row edit only after its replacement endpoint binds."""
        # The registry already logs its own rollback; this line records the persistence
        # consequence, i.e. whether the user's edit survives the next restart.
        logger.info(
            "mcp_server_reconfigure_finished instance_id=%s committed=%s",
            instance_id,
            "true" if committed else "false",
        )
        if not committed:
            return
        configuration = next(
            (
                item
                for item in self.registry.list_configurations()
                if item.id == instance_id
            ),
            None,
        )
        if configuration is not None:
            self._replace_mcp_server_configuration(configuration, "reconfigure")

    def _load_persisted_mcp_servers(self) -> None:
        configurations = self._settings.mcp_servers
        for configuration in configurations:
            self.registry.upsert(configuration)
        # Counts only: ids, hosts and ports of individual endpoints stay out of the log.
        # This is the only startup evidence that persisted rows were restored at all,
        # and it separates "no endpoints configured" from "the readiness gate never ran".
        logger.info(
            "mcp_persisted_servers_loaded count=%d enabled_count=%d",
            len(configurations),
            sum(1 for configuration in configurations if configuration.enabled),
        )

    def _mcp_server_configuration(self, instance_id: str) -> McpServerConfiguration:
        for configuration in self._settings.mcp_servers:
            if configuration.id == instance_id:
                return configuration
        raise KeyError(f"Unknown MCP server instance: {instance_id}")

    def _build_validated_candidate(
        self,
        previous_settings: AppSettings,
        configuration: McpServerConfiguration,
    ) -> tuple[AppSettings, list[McpServerConfiguration]]:
        configurations = {
            existing.id: existing.model_copy(deep=True)
            for existing in previous_settings.mcp_servers
        }
        configurations[configuration.id] = configuration.model_copy(deep=True)
        updated_rows = list(configurations.values())
        payload = previous_settings.model_dump()
        payload["mcp_servers"] = [row.model_dump() for row in updated_rows]
        candidate = validate_app_settings_payload(
            payload,
            rows=updated_rows,
            target_id=configuration.id,
        )
        return candidate, [row.model_copy(deep=True) for row in candidate.mcp_servers]

    def _upsert_persisted_configuration(
        self, configuration: McpServerConfiguration
    ) -> None:
        try:
            previous = self._mcp_server_configuration(configuration.id)
        except KeyError:
            previous = None
        previous_settings = deepcopy(self._settings)
        candidate, updated_rows = self._build_validated_candidate(
            previous_settings, configuration
        )
        if previous is not None and self.registry.is_running(configuration.id):
            # A running row must use the registry's transactional replacement
            # path; merely persisting it would leave the old endpoint live.
            self.registry.reconfigure(configuration.id, configuration)
            return
        reason = "update" if previous is not None else "create"
        previous_registry = self.registry.snapshot()
        store = self._checked_store()
        result = LibraryMcpSaveTransaction(
            store=store, previous=previous_settings, candidate=candidate, overlay={}
        ).commit()
        if not result.committed:
            raise_persistence_error_from_save_result(result)
        try:
            self.registry.upsert(configuration)
        except Exception as error:
            rollback = store.restore(previous_settings)
            logger.warning(
                "mcp_server_registry_upsert_failed server_id=%s "
                "failure_type=%s rollback_restored=%s",
                configuration.id,
                type(error).__name__,
                "true" if rollback.restored else "false",
            )
            if not rollback.restored:
                try:
                    self.registry.restore_snapshot(previous_registry)
                except Exception:
                    pass
                msg = rollback.safe_message or "Previous MCP settings could not be restored"
                if not msg.startswith("rollback_failure:"):
                    msg = f"rollback_failure: {msg}"
                raise McpPersistenceError(
                    msg,
                    category="rollback_failure",
                    stage=rollback.stage or "rollback_settings",
                    failure_type=rollback.failure_type,
                    rollback_failed=True,
                ) from error
            self.registry.restore_snapshot(previous_registry)
            raise
        self._settings.mcp_servers = updated_rows
        if not isinstance(store, ConfigManagerSettingsStore):
            self._save_mcp_server_configurations(reason)

    def _replace_mcp_server_configuration(
        self, configuration: McpServerConfiguration, reason: str
    ) -> None:
        _candidate, updated_rows = self._build_validated_candidate(
            self._settings, configuration
        )
        self._settings.mcp_servers = updated_rows
        self._save_mcp_server_configurations(reason)

    def _save_mcp_server_configurations(self, reason: str) -> None:
        """Persist the endpoint rows; ``reason`` names the mutation for operators.

        Logged before the write because ``ConfigManager.save_config`` swallows failures
        and reports them as its own ``config_save_failed`` ERROR — pairing the two lines
        is what identifies *which* MCP mutation was lost.
        """
        logger.info(
            "mcp_servers_persist_requested reason=%s count=%d",
            reason,
            len(self._settings.mcp_servers),
        )
        if self._config_manager is not None:
            self._config_manager.save_config(self._settings)
