# PYPOST-1614: Security and Secrets Handling Re-Audit Architecture

## Research

### Evolution Since PYPOST-685

The prior security and secrets handling audit
([PYPOST-685](../PYPOST-685/30-audit-report.md), summarized in
[doc/dev/security_audit.md](../../doc/dev/security_audit.md), 2026-06-12) evaluated environment
encryption at rest, hidden environment variable UI masking, history sanitization, log/error
hygiene, cURL export, inbound MCP schema/result boundaries, and HTTP transport defaults. It
produced 12 follow-up Jira Debt items (`PYPOST-703`–`PYPOST-715`, with `R-P2-008` resolved in
`PYPOST-685` Step 7) and was followed by substantial remediation work (`PYPOST-703`–`PYPOST-715`,
`PYPOST-1044`) as well as major product surface expansion across **333** Python modules under
`pypost/` (more than double the ~141-module footprint at the time of `PYPOST-685`).

| Capability Area | `PYPOST-685` Baseline (2026-06) | Current Footprint & Post-685 Additions |
| --- | --- | --- |
| At-rest secrets & settings | `EnvironmentSecretsCodec`, `key_sources/`, `EnvironmentVariablesAdapter`; plaintext `alert_webhook_auth_header` (`S-003`) | Added [settings_secrets.py](../../pypost/core/settings_secrets.py) (`PYPOST-708`), [MtimeFileCache](../../pypost/core/key_sources/file_cache.py), and [local_overlay_manager.py](../../pypost/core/local_overlay_manager.py) (`~/.pypost/libraries_data/<id>/overlay.json`) |
| Variables & masking | `Environment.hidden_keys`, `SensitiveDataMaskingPolicy` (`history.json`), `HiddenToggleLogPolicy`, `CurlGenerator` | Added [sensitive_text_sanitizer.py](../../pypost/core/sensitive_text_sanitizer.py) (`PYPOST-703`/`PYPOST-706`), collection-scoped variables & presets (`PYPOST-1407`–`PYPOST-1412`), [library_runtime_resolver.py](../../pypost/core/library_runtime_resolver.py), [variable_resolver.py](../../pypost/core/variable_resolver.py), [collection_variable_import.py](../../pypost/core/collection_variable_import.py), and hidden response fields (`PYPOST-1312`–`PYPOST-1396`: [json_selector_engine.py](../../pypost/core/json_selector_engine.py), [response_mask_controller.py](../../pypost/ui/widgets/response_mask_controller.py), [response_mask_worker.py](../../pypost/ui/widgets/response_mask_worker.py)) |
| Git synchronization | Not present | Added [git_auth.py](../../pypost/core/git_auth.py) (SSH agent, ephemeral `GIT_ASKPASS` PAT, `GIT_SSH_COMMAND` custom key), [git_service.py](../../pypost/core/git_service.py), [library_manager_service.py](../../pypost/core/library_manager_service.py), [library_connection_store.py](../../pypost/core/library_connection_store.py) (`PYPOST-1222`, `PYPOST-1529`) |
| MCP hosted, proxy & client | Single `MCPServerImpl` over thread/Starlette (`debug=True`), raw tool responses (`M-002`), unauthenticated `MetricsServer` (`0.0.0.0`) | Added [mcp_response_sanitizer.py](../../pypost/core/mcp_response_sanitizer.py) (`PYPOST-703`), `Environment.mcp_overridable_keys` (`PYPOST-1283`), multi-server [mcp_server_registry.py](../../pypost/core/mcp_server_registry.py) (`PYPOST-1044`), MCP Reverse Proxy ([mcp_proxy_server_impl.py](../../pypost/core/mcp_proxy_server_impl.py), [mcp_proxy_headers.py](../../pypost/core/mcp_proxy_headers.py), `PYPOST-1092`), process-isolated workers ([mcp_server_runner.py](../../pypost/core/mcp_server_runner.py), [mcp_process_supervisor.py](../../pypost/core/mcp_process_supervisor.py), [mcp_worker_ipc.py](../../pypost/core/mcp_worker_ipc.py), [mcp_worker_process.py](../../pypost/core/mcp_worker_process.py), `PYPOST-1439`), outbound MCP client ([mcp_client_service.py](../../pypost/core/mcp_client_service.py), [mcp_client_registry.py](../../pypost/core/mcp_client_registry.py), `PYPOST-1172`), `MetricsServer` default `127.0.0.1` (`PYPOST-704`), Starlette `debug=False` (`PYPOST-715`) |
| Headless daemon & IPC | Desktop GUI only | Added [daemon.py](../../pypost/daemon.py), [daemon_config.py](../../pypost/core/daemon_config.py), [daemon_storage.py](../../pypost/core/daemon_storage.py), [daemon_runtime.py](../../pypost/core/qt/daemon_runtime.py) (`PYPOST-1046`/`PYPOST-1269`), plus agent UI sidecar & `AF_UNIX` attach IPC ([attach_ipc.py](../../pypost/agent/attach_ipc.py), [ui_actions_mcp.py](../../pypost/agent/ui_actions_mcp.py), `PYPOST-1207`) |
| HTTP & WebSocket transport | `HTTPClient` (`requests.Session`) | Added HTTP path-segment validation (`PYPOST-1346`), transport abort ([http_transport_abort.py](../../pypost/core/http_transport_abort.py)), SSE streaming ([http_sse.py](../../pypost/core/http_sse.py)), and full WebSocket subsystem ([websocket_security_policy.py](../../pypost/core/websocket_security_policy.py), [websocket_transport.py](../../pypost/core/qt/websocket_transport.py), [websocket_session.py](../../pypost/core/qt/websocket_session.py), [websocket_stream.py](../../pypost/core/websocket_stream.py), [websocket_stream_export.py](../../pypost/core/websocket_stream_export.py), [websocket_mcp_tools.py](../../pypost/core/websocket_mcp_tools.py)) |
| Export, import & observability | `HistoryManager`, `MetricsRegistry` | Added [collection_export.py](../../pypost/core/collection_export.py), [collection_import.py](../../pypost/core/collection_import.py), [collection_import_decode.py](../../pypost/core/collection_import_decode.py), [environment_export.py](../../pypost/core/environment_export.py), [environment_import.py](../../pypost/core/environment_import.py), [export_file_writer.py](../../pypost/core/export_file_writer.py), [metrics_otel.py](../../pypost/core/metrics_otel.py), [mcp_observability.py](../../pypost/core/mcp_observability.py) |

### Authoritative Policy and Security Baselines

Every audit check evaluates runtime code, tests, and persisted formats against the documented
policies under `doc/dev/` and the `PYPOST-685` baseline:

- **Prior Audit Baseline:** [security_audit.md](../../doc/dev/security_audit.md),
  [PYPOST-685/30-audit-report.md](../PYPOST-685/30-audit-report.md), and
  [PYPOST-685/60-tech-debt.md](../PYPOST-685/60-tech-debt.md)
- **At-Rest Encryption & Key Management:**
  [environment_encryption_at_rest.md](../../doc/dev/environment_encryption_at_rest.md),
  [encryption_key_migration.md](../../doc/dev/encryption_key_migration.md),
  [environment_storage_async.md](../../doc/dev/environment_storage_async.md), and
  [collection_storage.md](../../doc/dev/collection_storage.md)
- **Variables, Masking & Export:**
  [hidden_variables.md](../../doc/dev/hidden_variables.md),
  [sensitive_data_masking_policy.md](../../doc/dev/sensitive_data_masking_policy.md),
  [hidden_response_fields.md](../../doc/dev/hidden_response_fields.md),
  [collection_scoped_variables.md](../../doc/dev/collection_scoped_variables.md),
  [library_manifest_and_overlay.md](../../doc/dev/library_manifest_and_overlay.md),
  [copy_curl.md](../../doc/dev/copy_curl.md),
  [collection_export.md](../../doc/dev/collection_export.md), and
  [collection_import.md](../../doc/dev/collection_import.md)
- **MCP Boundaries, Process Isolation & Reverse Proxy:**
  [mcp_secrets_policy.md](../../doc/dev/mcp_secrets_policy.md),
  [mcp_trust_model.md](../../doc/dev/mcp_trust_model.md),
  [mcp_integration.md](../../doc/dev/mcp_integration.md),
  [mcp_proxy.md](../../doc/dev/mcp_proxy.md),
  [mcp_process_isolation.md](../../doc/dev/mcp_process_isolation.md),
  [mcp_client_collections.md](../../doc/dev/mcp_client_collections.md), and
  [agent_ui_actions_mcp.md](../../doc/dev/agent_ui_actions_mcp.md)
- **Git, Daemon, Execution & Transport Policies:**
  [git_library_service.md](../../doc/dev/git_library_service.md),
  [daemon.md](../../doc/dev/daemon.md),
  [request_execution.md](../../doc/dev/request_execution.md),
  [http_path_segment_rejection.md](../../doc/dev/http_path_segment_rejection.md),
  [websocket_tls_security.md](../../doc/dev/websocket_tls_security.md),
  [websocket_environments_templating_and_masking.md](../../doc/dev/websocket_environments_templating_and_masking.md),
  [websocket_mcp_probe_tool.md](../../doc/dev/websocket_mcp_probe_tool.md), and
  [settings_dialog.md](../../doc/dev/settings_dialog.md)

### Operational Flows and Trust Boundaries

The audit treats PyPost as a single-operator application with four primary operational flows and
explicitly stratified trust boundaries:

1. **Interactive Desktop GUI (`pypost/main.py`):** Operator-trusted desktop UI where masked display
   controls (`********`, click-to-reveal) protect against shoulder-surfing and screen sharing while
   copy/export and request execution act on operator intent.
2. **Hosted, Proxy & Client MCP Flows (`pypost/core/mcp_*`, `pypost/agent/ui_actions_mcp.py`):**
   External AI clients/agents are lower-trust callers than the operator; schemas must omit
   execution-only secrets, agent-supplied `mcp.request.*` and `mcp_overridable_keys` inputs are
   untrusted, upstream tool responses/logs/WebSocket probes must be redacted irreversibly, and
   outbound MCP client/proxy headers must protect credentials.
3. **Git Library Synchronization (`pypost/core/git_*`, `library_*`):** Remote Git repositories,
   manifests, and collection files are untrusted external inputs; local overlay secrets must remain
   isolated from cloned Git working trees, and subprocess auth wrappers must avoid credential
   leakage or command/argument injection.
4. **Headless Local Daemon (`pypost/daemon.py`, `daemon_*`):** Non-GUI runtime executing strict
   config/storage snapshots, MCP servers, and Prometheus metrics without UI mediation; listener
   defaults, file permissions, and startup/error diagnostics must preserve secrets hygiene.

## Implementation Plan

Because `PYPOST-1614` is strictly a read-only security and secrets handling audit (`10-requirements.md`),
execution proceeds through structured static inspection, flow tracing, policy comparison, and
prioritized reporting without altering production code, tests, or build scripts:

1. **Step 2 (this document):** Lock the security subsystem inventory, trust-boundary diagram,
   `FR-1`..`FR-10` traceability matrix, read-only inspection phases, `P0`–`P3` severity rubric, and
   `PYPOST-685` delta methodology.
2. **Step 3 (Failing Repro):** `N/A — no behavioral change (audit/analysis only)` (see rationale below).
3. **Step 4 (Audit Execution):** Execute Phases 1–8 read-only across `pypost/`, `tests/`, and
   `doc/dev/`, verify quality gates via `make`, and author `ai-tasks/PYPOST-1614/30-audit-report.md`.
4. **Step 5 (Code Cleanup):** Verify zero diffs in `pypost/`, `tests/`, `scripts/`, and `doc/`,
   validate markdown formatting and internal links, and record `ai-tasks/PYPOST-1614/40-code-cleanup.md`.
5. **Step 6 (Observability):** Record observability applicability assessment in
   `ai-tasks/PYPOST-1614/50-observability.md` (runtime telemetry changes are out of scope).
6. **Step 7 (Technical Debt Analysis & Jira Follow-Ups):** Distill confirmed remediation findings into
   `ai-tasks/PYPOST-1614/60-tech-debt.md` and create prioritized follow-up Jira Debt tickets (`FR-10`,
   `AC-8`).
7. **Step 8 (Dev Docs):** Update `doc/dev/security_audit.md` with the `PYPOST-1614` baseline, delta
   summary, and cross-links (`FR-10`, `AC-8`).

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change (audit/analysis only)`.
`PYPOST-1614` is a read-only security audit and produces markdown analysis, follow-up Jira Debt
tickets, and developer documentation updates only. Modifying production code, automated test suites,
or scripts is explicitly out of scope per [10-requirements.md](10-requirements.md); every confirmed
behavioral gap will receive its own Step 3 failing repro in the follow-up Jira Debt ticket created
in Step 7.

## Architecture

### Security Surface and Trust-Boundary Map

```mermaid
flowchart TB
    subgraph PERSIST["At-Rest Persistence and Key Sources"]
        ENV_FILE["environments.json\n(hidden-key encryption)"]
        SET_FILE["settings.json\n(webhook auth encryption)"]
        COLL_FILE["collections/*.json\n(plaintext templates + mcp_clients)"]
        HIST_FILE["history.json\n(masked request fields)"]
        OVERLAY_FILE["libraries_data/*/overlay.json\n(local secrets overlay 0o600)"]
        GIT_REPO["libraries/*/\n(cloned Git working tree)"]
        KEY_SRC["key_sources/*\n(env, keyring, secret_store, file_cache)"]
    end

    subgraph CORE_SEC["Core Secret Resolution, Masking and Sanitization"]
        EVA["EnvironmentVariablesAdapter\n+ EnvironmentSecretsCodec"]
        LVR["LibraryVariableResolver\n+ LibraryRuntimeResolver"]
        TPL["TemplateService\n+ FunctionRegistry"]
        MASK_HIST["SensitiveDataMaskingPolicy"]
        SAN_TEXT["sensitive_text_sanitizer\n+ JsonSelectorEngine"]
        MCP_POL["McpSecretsPolicy\n+ McpResponseSanitizer"]
    end

    subgraph FLOWS["Operational Execution and Trust Boundaries"]
        GUI["Desktop GUI Flow\n(EnvDialog, TabsPresenter,\nResponseMaskController, CurlGenerator)"]
        MCP_SRV["Hosted & Proxy MCP Flow\n(MCPServerImpl, MCPProxyServerImpl,\nProcessServerRunner / Worker IPC,\nMetricsServer)"]
        MCP_CLI["Outbound MCP Client\n(MCPClientService, McpClientConnection)"]
        GIT_FLOW["Git Hybrid Auth Flow\n(GitLibraryService, GitAuthEnvironmentManager,\nGIT_ASKPASS / GIT_SSH_COMMAND)"]
        DAEMON["Headless Daemon Flow\n(daemon.py, DaemonRuntime,\ndaemon_config, daemon_storage)"]
        AGENT_IPC["Agent UI Sidecar & Attach IPC\n(attach_ipc AF_UNIX, ui_actions_mcp)"]
        NET_OUT["Outbound Network & Scripts\n(HTTPClient, QtWebSocketTransport,\nScriptExecutor)"]
    end

    subgraph OBS["Observability, Logs and Exports"]
        LOGS["Structured Logs & Alerts\n(HiddenToggleLogPolicy, AlertManager,\nMcpActivityLog)"]
        METRICS["Metrics & OTel\n(MetricsRegistry, OtelMetricsTracker)"]
        EXPORTS["File & Clipboard Exports\n(collection/environment_export,\nwebsocket_stream_export, Copy cURL)"]
    end

    KEY_SRC --> EVA
    KEY_SRC --> SET_FILE
    ENV_FILE --> EVA
    OVERLAY_FILE --> LVR
    COLL_FILE --> LVR

    EVA --> GUI
    EVA --> MCP_SRV
    EVA --> DAEMON
    LVR --> MCP_SRV
    LVR --> GUI

    GUI --> TPL --> NET_OUT
    GUI --> MASK_HIST --> HIST_FILE
    GUI --> SAN_TEXT
    GUI --> EXPORTS

    MCP_SRV --> MCP_POL --> SAN_TEXT
    MCP_SRV --> TPL --> NET_OUT
    MCP_SRV --> LOGS
    MCP_SRV --> METRICS

    MCP_CLI --> TPL
    GIT_FLOW --> GIT_REPO
    DAEMON --> MCP_SRV
    DAEMON --> METRICS
    AGENT_IPC -. separate sidecar boundary .-> GUI

    NET_OUT --> LOGS
    NET_OUT --> METRICS
```

### Security-Relevant Subsystems Under `pypost/`

#### 1. Encryption and Key Management (`FR-2`, `FR-6`)

- **Core codec and config:** [environment_secrets_codec.py](../../pypost/core/environment_secrets_codec.py),
  [encryption_config.py](../../pypost/core/encryption_config.py),
  [encryption_key.py](../../pypost/core/encryption_key.py),
  [key_provider.py](../../pypost/core/key_provider.py),
  [key_source_constants.py](../../pypost/core/key_source_constants.py),
  [encryption_migration.py](../../pypost/core/encryption_migration.py), and
  [settings_secrets.py](../../pypost/core/settings_secrets.py).
- **Key sources package (`pypost/core/key_sources/`):**
  [chain.py](../../pypost/core/key_sources/chain.py),
  [env.py](../../pypost/core/key_sources/env.py),
  [keyring.py](../../pypost/core/key_sources/keyring.py),
  [secret_store.py](../../pypost/core/key_sources/secret_store.py),
  [file_cache.py](../../pypost/core/key_sources/file_cache.py),
  [factory.py](../../pypost/core/key_sources/factory.py),
  [registry.py](../../pypost/core/key_sources/registry.py),
  [registry_validation.py](../../pypost/core/key_sources/registry_validation.py), and
  [protocol.py](../../pypost/core/key_sources/protocol.py).
- **Qt async workers and UI:** [environment_storage_gateway.py](../../pypost/core/qt/environment_storage_gateway.py),
  [environment_storage_worker.py](../../pypost/core/qt/environment_storage_worker.py),
  [encryption_migration_worker.py](../../pypost/core/qt/encryption_migration_worker.py),
  [encryption_config_section.py](../../pypost/ui/widgets/settings/encryption_config_section.py), and
  [encryption_migration_section.py](../../pypost/ui/widgets/settings/encryption_migration_section.py).

#### 2. Secret, Environment, Collection-Variable, and Hidden-Field Storage and Masking (`FR-2`, `FR-5`, `FR-6`)

- **Models:** [models.py](../../pypost/models/models.py) (`Environment.hidden_keys`,
  `Environment.mcp_overridable_keys`, `RequestData.hidden_response_fields`, `expose_as_mcp`),
  [collection_variable.py](../../pypost/models/collection_variable.py) (`secret`/type metadata),
  [library_manifest.py](../../pypost/models/library_manifest.py) (`LocalLibraryOverlay.secrets`).
- **Variable adapters and resolvers:** [environment_variables_adapter.py](../../pypost/core/environment_variables_adapter.py),
  [environment_variable_resolver.py](../../pypost/core/environment_variable_resolver.py),
  [env_variable_snapshot.py](../../pypost/core/env_variable_snapshot.py),
  [environment_ops.py](../../pypost/core/environment_ops.py),
  [local_overlay_manager.py](../../pypost/core/local_overlay_manager.py),
  [variable_resolver.py](../../pypost/core/variable_resolver.py),
  [library_runtime_resolver.py](../../pypost/core/library_runtime_resolver.py), and
  [variable_name_validation.py](../../pypost/core/variable_name_validation.py).
- **Masking and sanitization engines:** [sensitive_data_masking_policy.py](../../pypost/core/sensitive_data_masking_policy.py),
  [sensitive_text_sanitizer.py](../../pypost/core/sensitive_text_sanitizer.py),
  [json_selector_engine.py](../../pypost/core/json_selector_engine.py),
  [field_selector_syntax.py](../../pypost/core/field_selector_syntax.py),
  [header_selector_prefix.py](../../pypost/core/header_selector_prefix.py), and
  [websocket_stream.py](../../pypost/core/websocket_stream.py) (`build_stream_entry`).
- **UI display, hover, and click-to-reveal surfaces:**
  [env_presenter.py](../../pypost/ui/presenters/env_presenter.py),
  [env_dialog.py](../../pypost/ui/dialogs/env_dialog.py),
  [environment_variables_widget.py](../../pypost/ui/widgets/environments/environment_variables_widget.py),
  [mixins.py](../../pypost/ui/widgets/mixins.py) (`VariableHoverHelper`),
  [variable_aware_widgets.py](../../pypost/ui/widgets/variable_aware_widgets.py),
  [variable_autocomplete_line_edit.py](../../pypost/ui/widgets/variable_autocomplete_line_edit.py),
  [hidden_fields_table.py](../../pypost/ui/widgets/hidden_fields_table.py),
  [hidden_fields_table_model.py](../../pypost/ui/models/hidden_fields_table_model.py),
  [response_mask_controller.py](../../pypost/ui/widgets/response_mask_controller.py),
  [response_mask_worker.py](../../pypost/ui/widgets/response_mask_worker.py),
  [response_view.py](../../pypost/ui/widgets/response_view.py),
  [collection_variables_table_model.py](../../pypost/ui/models/collection_variables_table_model.py),
  [variable_setup_wizard_dialog.py](../../pypost/ui/variable_setup_wizard_dialog.py), and
  [websocket/stream_view.py](../../pypost/ui/widgets/websocket/stream_view.py).

#### 3. Git Hybrid Authentication and Subprocess Wrappers (`FR-3`, `FR-7`, `FR-8`)

- **Git models and services:** [git_library.py](../../pypost/models/git_library.py) (`GitAuthConfig`,
  `GitAuthMode`, `GitDiagnosticError`), [git_auth.py](../../pypost/core/git_auth.py)
  (`GitAuthEnvironmentManager`, `transient_git_auth_env`), [git_service.py](../../pypost/core/git_service.py)
  (`GitLibraryService`, `sanitize_git_url`), [cancellation.py](../../pypost/core/cancellation.py).
- **Library manager and UI workflows:** [library_manager_service.py](../../pypost/core/library_manager_service.py),
  [library_connection_store.py](../../pypost/core/library_connection_store.py),
  [library_manifest.py](../../pypost/core/library_manifest.py),
  [library_collection_import.py](../../pypost/core/library_collection_import.py),
  [library_operation_worker.py](../../pypost/core/qt/library_operation_worker.py),
  [library_presenter.py](../../pypost/ui/presenters/library_presenter.py), and
  [library_dialogs.py](../../pypost/ui/dialogs/library_dialogs.py).

#### 4. MCP Server, Proxy, Client Configuration, and Process/Worker Isolation (`FR-4`, `FR-7`, `FR-8`)

- **Local and proxy MCP servers:** [mcp_secrets_policy.py](../../pypost/core/mcp_secrets_policy.py),
  [mcp_response_sanitizer.py](../../pypost/core/mcp_response_sanitizer.py),
  [mcp_server_impl.py](../../pypost/core/mcp_server_impl.py),
  [mcp_tool_contract.py](../../pypost/core/mcp_tool_contract.py),
  [mcp_tools_overview.py](../../pypost/core/mcp_tools_overview.py),
  [mcp_proxy_server_impl.py](../../pypost/core/mcp_proxy_server_impl.py),
  [mcp_proxy_headers.py](../../pypost/core/mcp_proxy_headers.py),
  [mcp_proxy_error_classifier.py](../../pypost/core/mcp_proxy_error_classifier.py), and
  [websocket_mcp_tools.py](../../pypost/core/websocket_mcp_tools.py).
- **Registry, process supervisor, and worker IPC:** [mcp_server_registry.py](../../pypost/core/mcp_server_registry.py),
  [mcp_server_runner.py](../../pypost/core/mcp_server_runner.py),
  [mcp_process_supervisor.py](../../pypost/core/mcp_process_supervisor.py),
  [mcp_worker_ipc.py](../../pypost/core/mcp_worker_ipc.py),
  [mcp_worker_process.py](../../pypost/core/mcp_worker_process.py),
  [core/qt/mcp_server.py](../../pypost/core/qt/mcp_server.py),
  [mcp_server_controller.py](../../pypost/ui/mcp_server_controller.py),
  [mcp_servers_dialog.py](../../pypost/ui/dialogs/mcp_servers_dialog.py), and
  [mcp_server_headers_table.py](../../pypost/ui/widgets/mcp_server_headers_table.py).
- **Outbound MCP client:** [models/mcp_client.py](../../pypost/models/mcp_client.py)
  (`McpClientConnection` including `url`, `headers`, `command`, `args`, `env`),
  [mcp_client_service.py](../../pypost/core/mcp_client_service.py),
  [mcp_client_registry.py](../../pypost/core/mcp_client_registry.py),
  [mcp_client_persisted_fields.py](../../pypost/core/mcp_client_persisted_fields.py),
  [mcp_client_migration.py](../../pypost/core/mcp_client_migration.py),
  [mcp_client_arg_schema.py](../../pypost/core/mcp_client_arg_schema.py),
  [mcp_client_presenter.py](../../pypost/ui/presenters/mcp_client_presenter.py), and
  [mcp_client/headers_table.py](../../pypost/ui/widgets/mcp_client/headers_table.py).

#### 5. Headless Local Daemon, Listener Bind, and Agent Attach IPC (`FR-4`, `FR-8`)

- **Headless daemon:** [daemon.py](../../pypost/daemon.py),
  [daemon_config.py](../../pypost/core/daemon_config.py),
  [daemon_storage.py](../../pypost/core/daemon_storage.py), and
  [daemon_runtime.py](../../pypost/core/qt/daemon_runtime.py).
- **HTTP/SSE listener and bind controls:** [mcp_streamable_http.py](../../pypost/core/mcp_streamable_http.py),
  [mcp_legacy_sse.py](../../pypost/core/mcp_legacy_sse.py),
  [mcp_transport_routes.py](../../pypost/core/mcp_transport_routes.py),
  [bind_address_validation.py](../../pypost/core/bind_address_validation.py),
  [server_bind.py](../../pypost/core/server_bind.py),
  [mcp_port_validation.py](../../pypost/ui/mcp_port_validation.py),
  [metrics_server.py](../../pypost/core/metrics_server.py), and
  [server_bind_section.py](../../pypost/ui/widgets/settings/server_bind_section.py).
- **Agent UI sidecar and attach IPC:** [attach_ipc.py](../../pypost/agent/attach_ipc.py),
  [ui_actions_mcp.py](../../pypost/agent/ui_actions_mcp.py),
  [ui_actions.py](../../pypost/agent/ui_actions.py),
  [lifecycle.py](../../pypost/agent/lifecycle.py), and
  [seed_loader.py](../../pypost/agent/seed_loader.py).

#### 6. Logging, Metrics, Alerts, and Observability Scrubbers (`FR-5`)

- **Logging policies and activity logs:** [hidden_toggle_log_policy.py](../../pypost/core/hidden_toggle_log_policy.py),
  [mcp_activity_log.py](../../pypost/core/mcp_activity_log.py),
  [mcp_observability.py](../../pypost/core/mcp_observability.py),
  [mcp_activity_dialog.py](../../pypost/ui/dialogs/mcp_activity_dialog.py), and
  [alert_manager.py](../../pypost/core/alert_manager.py).
- **Metrics and OTel:** [metrics_registry.py](../../pypost/core/metrics_registry.py),
  [metrics_otel.py](../../pypost/core/metrics_otel.py),
  [metrics_protocol.py](../../pypost/core/metrics_protocol.py),
  [core/qt/metrics.py](../../pypost/core/qt/metrics.py),
  [metrics_lifecycle.py](../../pypost/core/qt/metrics_lifecycle.py),
  [metrics_tracking.py](../../pypost/core/qt/metrics_tracking.py), and
  [metrics_websocket.py](../../pypost/core/qt/metrics_websocket.py).
- **Diagnostic exception/log emitters in execution flows:** [http_client.py](../../pypost/core/http_client.py),
  [request_service.py](../../pypost/core/request_service.py),
  [git_service.py](../../pypost/core/git_service.py),
  [mcp_client_service.py](../../pypost/core/mcp_client_service.py), and
  [websocket_session.py](../../pypost/core/qt/websocket_session.py).

#### 7. Export, Import, Persistence, Configuration, and State Files (`FR-6`, `FR-8`)

- **Storage and state:** [storage.py](../../pypost/core/storage.py),
  [storage_interface.py](../../pypost/core/storage_interface.py),
  [config_manager.py](../../pypost/core/config_manager.py),
  [state_manager.py](../../pypost/core/qt/state_manager.py),
  [history_manager.py](../../pypost/core/history_manager.py),
  [request_persisted_fields.py](../../pypost/core/request_persisted_fields.py),
  [websocket_persisted_fields.py](../../pypost/core/websocket_persisted_fields.py), and
  [settings.py](../../pypost/models/settings.py).
- **Export and import:** [export_file_writer.py](../../pypost/core/export_file_writer.py),
  [json_export_root.py](../../pypost/core/json_export_root.py),
  [collection_export.py](../../pypost/core/collection_export.py),
  [collection_import.py](../../pypost/core/collection_import.py),
  [collection_import_decode.py](../../pypost/core/collection_import_decode.py),
  [collection_import_apply.py](../../pypost/core/collection_import_apply.py),
  [collection_variable_import.py](../../pypost/core/collection_variable_import.py),
  [environment_export.py](../../pypost/core/environment_export.py),
  [environment_import.py](../../pypost/core/environment_import.py),
  [curl_generator.py](../../pypost/core/curl_generator.py),
  [websocket_stream_export.py](../../pypost/core/websocket_stream_export.py), and
  [websocket_stream_export_worker.py](../../pypost/core/qt/websocket_stream_export_worker.py).

#### 8. HTTP/WebSocket Transport, TLS, URL Validation, Templates, and Scripts (`FR-5`, `FR-8`)

- **HTTP transport and URL checks:** [http_client.py](../../pypost/core/http_client.py),
  [http_transport_abort.py](../../pypost/core/http_transport_abort.py),
  [http_response_body_reader.py](../../pypost/core/http_response_body_reader.py),
  [http_sse.py](../../pypost/core/http_sse.py), and
  [request_service.py](../../pypost/core/request_service.py).
- **WebSocket transport and TLS:** [websocket_security_policy.py](../../pypost/core/websocket_security_policy.py),
  [websocket_transport_protocol.py](../../pypost/core/websocket_transport_protocol.py),
  [websocket_session_policy.py](../../pypost/core/websocket_session_policy.py),
  [websocket_transport.py](../../pypost/core/qt/websocket_transport.py),
  [websocket_session.py](../../pypost/core/qt/websocket_session.py),
  [websocket_probe.py](../../pypost/core/websocket_probe.py),
  [websocket_probe_runner.py](../../pypost/core/qt/websocket_probe_runner.py),
  [websocket_sequence.py](../../pypost/core/websocket_sequence.py),
  [websocket_sequence_runner.py](../../pypost/core/qt/websocket_sequence_runner.py), and
  [websocket_presenter.py](../../pypost/ui/presenters/websocket_presenter.py).
- **Templating and script execution:** [template_service.py](../../pypost/core/template_service.py),
  [template_service_render.py](../../pypost/core/template_service_render.py),
  [function_registry.py](../../pypost/core/function_registry.py),
  [function_expression_resolver.py](../../pypost/core/function_expression_resolver.py),
  [template_expression_parser.py](../../pypost/core/template_expression_parser.py), and
  [script_executor.py](../../pypost/core/script_executor.py).

### Requirements Traceability Matrix (`FR-1`..`FR-10`)

| FR | Requirement Summary | Audit Phase(s) | Primary Target Modules | Verification Evidence |
| --- | --- | --- | --- | --- |
| **FR-1** | Baseline delta tracking against `PYPOST-685` (`security_audit.md`) | Phase 1, Phase 8 | [security_audit.md](../../doc/dev/security_audit.md), [PYPOST-685/30-audit-report.md](../PYPOST-685/30-audit-report.md), all post-685 remediated modules | Disposition matrix (`S-*`, `E-*`, `M-*`, `T-*`, `C-*`, `P-*` + `PYPOST-703`..`715` / `1044`) with code/test evidence |
| **FR-2** | Secret lifecycle across environments, collection-scoped variables, overlays, and hidden response fields | Phase 1, Phase 2, Phase 3 | `environment_secrets_codec`, `environment_variables_adapter`, `key_sources/*`, `local_overlay_manager`, `variable_resolver`, `library_runtime_resolver`, `sensitive_data_masking_policy`, `sensitive_text_sanitizer`, `json_selector_engine`, `response_mask_controller`, `env_dialog`, `mixins` | End-to-end trace from define -> persist -> display -> resolve -> mask -> copy/history + existing test assertions |
| **FR-3** | Git hybrid auth acquisition, persistence, passing, and redaction | Phase 1, Phase 4 | `git_auth`, `git_service`, `models/git_library`, `library_manager_service`, `library_connection_store`, `library_operation_worker`, `library_dialogs` | Call-site trace for SSH agent, PAT `GIT_ASKPASS`, custom SSH key, URL sanitization, and error diagnostics |
| **FR-4** | MCP config storage, display, sanitization, and operator-vs-agent boundary across hosted, proxy, client, and worker modes | Phase 1, Phase 4, Phase 5 | `mcp_secrets_policy`, `mcp_response_sanitizer`, `mcp_server_impl`, `mcp_proxy_server_impl`, `mcp_proxy_headers`, `mcp_server_registry`, `mcp_process_supervisor`, `mcp_worker_ipc`, `mcp_worker_process`, `mcp_client_service`, `mcp_client_registry`, `models/mcp_client`, `websocket_mcp_tools`, `agent/ui_actions_mcp` | Schema filter, execution merge, response/log redaction, proxy header resolution, IPC envelope, and client profile inspection |
| **FR-5** | Secret/PII leakage in structured logs, traces, metrics, alerts, and error messages across GUI, MCP, Git, and daemon | Phase 1, Phase 6, Phase 7 | `hidden_toggle_log_policy`, `mcp_activity_log`, `mcp_observability`, `alert_manager`, `metrics_registry`, `metrics_otel`, `http_client`, `request_service`, `git_service`, `mcp_client_service`, `script_executor`, `websocket_session` | AST/regex log-call inventory classifying every `logger.*` / exception detail / metric label in secret-touching paths |
| **FR-6** | Plaintext secrets/PII in persisted state and user-triggered exports/imports | Phase 1, Phase 2, Phase 3, Phase 7 | `storage`, `config_manager`, `settings_secrets`, `state_manager`, `history_manager`, `collection_export`, `collection_import*`, `collection_variable_import`, `environment_export`, `environment_import`, `export_file_writer`, `curl_generator`, `websocket_stream_export`, `local_overlay_manager`, `library_connection_store` | On-disk schema/permission check (`0o600`/`0o700`), export/import payload inspection, and history/state persistence trace |
| **FR-7** | Subprocess execution safety (command/arg injection, `shell=True`, env-var inheritance/leakage) | Phase 1, Phase 4, Phase 5 | `git_service`, `git_auth`, `mcp_process_supervisor`, `mcp_worker_process`, `mcp_client_service`, `models/mcp_client`, `script_executor` (exec/sandbox check), `agent/lifecycle` | AST scan for `subprocess.*`, `os.system`, `os.popen`, `multiprocessing`, `exec`/`eval`, plus env/arg inspection |
| **FR-8** | Transport defaults (TLS, host bind, auth) and input validation across Git, HTTP/WebSocket, MCP, and daemon | Phase 1, Phase 5, Phase 6 | `http_client`, `websocket_security_policy`, `websocket_transport`, `websocket_session`, `mcp_streamable_http`, `mcp_legacy_sse`, `bind_address_validation`, `metrics_server`, `daemon`, `daemon_config`, `daemon_storage`, `attach_ipc`, `collection_import_decode`, `template_service`, `function_registry` | TLS/SSL/redirect flags, bind defaults, path traversal & YAML/JSON decode bounds, Jinja2/script sandbox posture, and socket permissions |
| **FR-9** | Policy-to-behavior alignment against `doc/dev/` security, masking, encryption, and trust docs | Phase 8 | All security docs in `doc/dev/` (see Authoritative Policy and Security Baselines) | Policy-by-policy comparison matrix flagging alignment vs drift or stale documentation |
| **FR-10** | Severity classification, impact/remediation reporting, Step 7 Jira Debt tickets, Step 8 `doc/dev/` update | Phase 8 + Steps 7–8 | `ai-tasks/PYPOST-1614/30-audit-report.md`, `60-tech-debt.md`, [doc/dev/security_audit.md](../../doc/dev/security_audit.md) | Complete finding cards (`P0`–`P3`), linked Step 7 Jira Debt issues, and updated Step 8 `doc/dev/` summary |

### Concrete Read-Only Audit Phases

```mermaid
flowchart LR
    P1["Phase 1\nAST, Pattern & Make Gates"] --> P2["Phase 2\nEncryption & Key Mgmt"]
    P2 --> P3["Phase 3\nVars, Overlays & Response Masking"]
    P3 --> P4["Phase 4\nGit Auth & Subprocess Safety"]
    P4 --> P5["Phase 5\nMCP Server, Proxy & Client"]
    P5 --> P6["Phase 6\nDaemon, Bind, IPC & Transport"]
    P6 --> P7["Phase 7\nLogs, Metrics, Errors & Exports"]
    P7 --> P8["Phase 8\nPYPOST-685 Delta & Policy Alignment"]
    P8 --> RPT["30-audit-report.md"]
```

#### Phase 1 — Automated Read-Only AST, Pattern, and Quality-Gate Scans

Run read-only in-memory `python3 -c` AST/regex scans (never modifying `pypost/`, `tests/`, or
`scripts/`) and repository `make` gates wrapped with `td-log`:

1. **Subprocess, dynamic execution, and deserialization AST scan across `pypost/`:**
   - Locate every call to `subprocess.*`, `os.system`, `os.popen`, `os.spawn*`, `multiprocessing.*`,
     `asyncio.create_subprocess_*`, `eval`, `exec`, `compile`, `pickle`, `yaml.load` /
     `yaml.unsafe_load`, and `tempfile.mktemp`.
2. **TLS, SSL, redirect, and listener-bind AST/pattern scan across `pypost/`:**
   - Search for `verify=False`, `ssl._create_unverified_context`, `VerifyNone`, `ignoreSslErrors`,
     `StrictHostKeyChecking`, `allow_redirects`, `0.0.0.0`, `debug=True`, `CORSMiddleware`, and
     `chmod` / file-permission calls.
3. **Secret-touching logging and serialization pattern scan across `pypost/`:**
   - Inventory `logger.` calls inside secret-handling modules (encryption, key sources, git auth,
     HTTP/WebSocket transport, MCP server/proxy/client, daemon, overlays, exports).
   - Grep `hidden_keys`, `hidden_response_fields`, `mcp_overridable_keys`, `HIDDEN_MASK`,
     `HIDDEN_PLACEHOLDER`, `expose_as_mcp`, `sanitize_text`, `sanitize_headers`, `model_dump`.
4. **Make quality gates (read-only baseline):**
   - Run `td-log run test --task PYPOST-1614 -- make verify-ai-tasks`, `make lint`,
     `make typecheck`, and targeted security test verification via `make test`.

#### Phase 2 — Encryption, Key Management, and At-Rest Secrets (`FR-2`, `FR-6`)

1. Trace `StorageManager` + `EnvironmentVariablesAdapter` + `EnvironmentSecretsCodec` +
   `EnvironmentStorageGateway` on encrypted load/save/re-encrypt/migration paths (`environments.json`):
   verify envelope reuse, failure fallback behavior (plaintext vs fail-closed), and error logs.
2. Inspect `pypost/core/key_sources/` (`chain`, `env`, `keyring`, `secret_store`, `file_cache`,
   `registry`, `registry_validation`): verify Vault/HTTP token handling, cache digest hygiene, file
   permissions, and whether key material or secret paths appear in exceptions/logs.
3. Audit `settings_secrets.py` (`PYPOST-708`): verify `alert_webhook_auth_header` encryption failure
   fallback (does `EnvironmentEncryptionError` silently fall back to plaintext on disk?) and
   check `AppSettings` / `McpServerConfiguration` / `McpClientConnection` for any other persisted
   credentials (`headers`, `env`, `command`, `args`, `upstream_url`).

#### Phase 3 — Variable Lifecycle, Collection-Scoped Variables, Overlays, and Hidden Response Fields (`FR-2`, `FR-6`)

1. Trace workspace environment and collection-scoped variable resolution across
   `LibraryVariableResolver`, `LibraryRuntimeResolver`, `LocalOverlayManager`, and
   `collection_variable_import.py`:
   - Verify `CollectionVariable.secret` (`secret`) propagation when importing collection variables
     into workspace `Environment.hidden_keys`.
   - Verify `LocalOverlayManager` storage isolation (`~/.pypost/libraries_data/<id>/overlay.json`),
     POSIX permissions (`0o600`/`0o700`), and non-exposure in Git working trees or collection exports.
2. Trace `hidden_response_fields` across GUI (`ResponseMaskController`, `ResponseMaskWorker`,
   `ResponseView` click-to-reveal, copy actions, `HiddenFieldsTable`), `HistoryManager` /
   `SensitiveDataMaskingPolicy` (`sensitive_text_sanitizer.sanitize_headers`), and MCP
   (`McpResponseSanitizer`: `sanitize_text`, `sanitize_body`, `sanitize_logs`, alongside
   `sensitive_text_sanitizer.sanitize_headers` coverage):
   - Check JSON vs non-JSON response bodies, header selector prefixes, copy-to-clipboard, "Set as
     variable...", and raw `ResponseData` retention in memory.
3. Audit `EnvironmentDialog`, `VariableHoverHelper` (`mixins.py`), `VariableAwareLineEdit`, and
   `McpToolsOverviewDialog` for UI masking bypasses, clipboard leaks, or `DisplayRole`/`UserRole`
   mishandling.

#### Phase 4 — Git Hybrid Auth and Subprocess Execution Boundaries (`FR-3`, `FR-7`, `FR-8`)

1. Audit `GitAuthEnvironmentManager` (`git_auth.py`) and `GitLibraryService` (`git_service.py`):
   - Inspect `PAT` mode (`GIT_ASKPASS` temp script generation, `python_bin` / shebang quoting,
     `PYPOST_GIT_ASKPASS_TOKEN` env inheritance, temp dir cleanup on exception/cancellation).
   - Inspect `CUSTOM_SSH_KEY` mode (`GIT_SSH_COMMAND` string construction, path quoting/injection via
     `key_path`, `strict_host_checking=False` option, passphrase handling).
   - Inspect `SSH_AGENT` mode and `os.environ` inheritance (`dict(os.environ)` inheriting PyPost
     secrets such as encryption keys, `VAULT_TOKEN`, or proxy tokens into `git` child processes).
   - Inspect `git` argument construction (`--` separator before remote URLs/branch names/refs to
     prevent option injection like `--upload-pack=...` or `-c ...`), `sanitize_git_url`, and
     `GitDiagnosticError` message sanitization.
2. Audit `LibraryConnectionStore` and `library_manifest.py` for path traversal in manifest
   `collections` relative paths or `library_id` directory resolution.
3. Audit `McpProcessSupervisor` / `ProcessServerRunner` / `mcp_worker_process.py` and `McpClientConnection`
   (`command`/`args`/`env` stdio fields if used or persisted) for argument/env isolation and
   cancellation/zombie process cleanup.

#### Phase 5 — MCP Server, Reverse Proxy, MCP Client, and Agent Trust Boundaries (`FR-4`, `FR-7`, `FR-8`)

1. Audit `MCPServerImpl` and `McpSecretsPolicy`:
   - Verify `list_tools` schema filtering for `hidden_keys`, `mcp_overridable_keys` ("hidden always
     wins"), collection-scoped variables, and `mcp_params`.
   - Verify `call_tool` execution merge, `McpResponseSanitizer` coverage (response body, headers,
     `script_logs`, WebSocket probe frames in `websocket_mcp_tools.py`), and `hidden_keys` forwarding
     status (`PYPOST-714` check).
   - Verify multi-server isolation in `MCPServerRegistry` (`PYPOST-1044`) and process-mode IPC
     serialization (`mcp_worker_ipc.py` — do IPC messages/logs pass secrets cleanly, and are worker
     updates synchronized?).
2. Audit `MCPProxyServerImpl` and `mcp_proxy_headers.py`:
   - Verify header resolution (`env(...)` access to arbitrary OS env vars!), fail-fast undefined
     variable behavior, `sanitize_proxy_headers`, `classify_proxy_exception`, and upstream TLS/URL
     validation.
   - Check whether upstream proxy `call_tool` responses, `read_resource` payloads, or `get_prompt`
     outputs bypass `McpResponseSanitizer` or leak operator-configured secrets.
3. Audit outbound MCP Client (`models/mcp_client.py`, `mcp_client_service.py`,
   `mcp_client_persisted_fields.py`, `mcp_client_registry.py`):
   - Check whether `McpClientConnection.headers` (e.g., Bearer tokens) or `env`/`command` persist in
     plaintext inside `collections/*.json`, whether headers/URLs are logged in `mcp_client_service.py`,
     and whether `httpx` client creation enforces TLS defaults.
4. Audit `MetricsServer` (`metrics_server.py`) and `pypost/agent/ui_actions_mcp.py` separation from
   product MCP catalogs (`doc/dev/mcp_trust_model.md`).

#### Phase 6 — Headless Daemon, Bind/Listener Posture, IPC, and Transport/Input Validation (`FR-8`)

1. Audit `daemon.py`, `daemon_config.py`, `daemon_storage.py`, and `DaemonRuntime`:
   - Check CLI/env config path resolution, strict JSON loading errors, unauthenticated listeners,
     and error/log output on startup or failure.
2. Audit inbound HTTP/SSE listeners (`mcp_streamable_http.py`, `mcp_legacy_sse.py`,
   `bind_address_validation.py`, `server_bind.py`, `metrics_server.py`):
   - Verify default bind hosts, non-loopback warnings (`metrics` vs `mcp_servers`), absence of
     inbound auth, Starlette debug flag (`PYPOST-715`), DNS-rebinding/Host-header/CORS posture, and
     request size/timeout bounds.
3. Audit `agent/attach_ipc.py` (`AF_UNIX` socket creation, directory/file permissions in
   `XDG_RUNTIME_DIR` vs `/tmp`, newline-delimited JSON bounds, auth/peer UID verification, and
   `PYPOST_AGENT_UI_ATTACH_ENDPOINT` override).
4. Audit outbound HTTP & WebSocket transport & input validation:
   - `HTTPClient`: TLS defaults, redirect behavior (`allow_redirects` forwarding `Authorization`
     headers cross-origin?), `_assert_no_dot_path_segments`, response size caps, SSE truncation.
   - WebSocket (`websocket_security_policy.py`, `websocket_transport.py`, `websocket_session.py`):
     `VerifyPeer` default, ephemeral TLS override reset semantics, zero `ignoreSslErrors()`,
     loopback classification, inbound literal non-templating invariant, and frame/memory ceilings.
   - Parsers & templating: `collection_import_decode.py` (depth/size/YAML alias limits),
     `TemplateService` / `FunctionRegistry` (Jinja2 SSTI risk via `Environment()` without
     `SandboxedEnvironment`, `env(...)` function exposure to untrusted templates/collections), and
     `ScriptExecutor` (`exec()` capabilities on imported/shared collections).

#### Phase 7 — Logs, Metrics, Error Messages, and Export/Import Hygiene (`FR-5`, `FR-6`)

1. Classify every `logger.*` call and exception/detail string in secret-touching modules across GUI,
   MCP, Git, and daemon flows (confirm `PYPOST-709` in `http_client.py`, check `mcp_client_service.py`,
   `git_service.py`, `websocket_session.py`, `alert_manager.py`, `mcp_activity_log.py`).
2. Audit `MetricsRegistry` and `OtelMetricsTracker` labels/attributes for dynamic URLs, collection names,
   key names, or PII.
3. Trace all export/import and clipboard paths:
   - `environment_export.py` (`export_includes_hidden` warning vs plaintext JSON output),
     `environment_import.py`, `collection_export.py`, `collection_import.py`,
     `websocket_stream_export.py`, `StreamDetailPane` copy, and `CurlGenerator` (`generate` vs
     `generate_from_history`).
   - Check `history.json`, `settings.json`, `StateManager`, and `environments.json` for unintended
     plaintext secret/PII retention.

#### Phase 8 — `PYPOST-685` Delta, Policy Alignment, and Report Assembly (`FR-1`, `FR-9`, `FR-10`)

1. Re-verify every `PYPOST-685` finding (`S-001`..`S-005`, `E-001`..`E-008`, `M-001`..`M-007`,
   `T-001`..`T-005`, `C-001`..`C-003`, `P-001`..`P-003`) and follow-up ticket (`PYPOST-703`–`PYPOST-715`,
   `PYPOST-1044`) against live code and tests.
2. Compare all observed controls against `doc/dev/` policy documents to surface stale policies,
   undocumented trust assumptions, or policy-to-runtime drift.
3. Assemble `ai-tasks/PYPOST-1614/30-audit-report.md` with clear, non-prescriptive remediation
   directions ready for Step 7 Debt ticketing and Step 8 `doc/dev/security_audit.md` update.

### Severity Rubric (`P0`–`P3`)

| Severity | Criteria | Concrete Examples | Expected Action |
| --- | --- | --- | --- |
| **P0 — Critical** | Unauthenticated remote secret disclosure or code/command execution, active bypass of MCP agent secret isolation exposing operator credentials/keys, or arbitrary command injection via untrusted input (imported collection, Git metadata, MCP args). | External MCP agent reads hidden env/overlay secret; command injection from untrusted repo/MCP arg to subprocess; unauthenticated non-loopback default listener exposing execution with secrets. | Immediate blocker follow-up Debt ticket (`Highest`/`High`) and explicit operator mitigation note. |
| **P1 — High** | Secret values or sensitive credentials leaked to disk in plaintext contrary to policy, emitted in logs/errors/metrics/MCP results, bypass of `hidden_response_fields` or `GIT_ASKPASS` credential isolation, unsafe TLS bypass persisted or defaulted, or cross-boundary privilege escalation on local IPC/subprocess. | Plaintext token/header persisted when encryption expected; `HTTPClient`/MCP/Git logs emitting Bearer/PAT tokens; `Authorization` header forwarded across cross-origin redirect; weak IPC socket permissions in shared `/tmp`. | High-priority follow-up Debt ticket in next sprint. |
| **P2 — Medium** | Partial masking or sanitization gap on a secondary surface, inherited parent env vars passed to child subprocesses without allowlisting, unredacted `env(...)` template power in imported collections, missing opt-in hardening on localhost services, or material policy-to-code drift in `doc/dev/`. | `git` subprocess inheriting unrelated `os.environ` secrets; MCP proxy lacking response sanitization parity with local MCP; non-hidden secret UX or export warning gap; stale `doc/dev/` security policy. | Scheduled follow-up Debt ticket. |
| **P3 — Low** | Documented trust assumption with low exposure likelihood, latent architectural footgun with no active leak path today, minor key-name visibility edge case, or defensive-depth improvement. | Latent missing parameter on an inactive code path; minor error-detail verbosity on local loopback; low-likelihood edge case in non-JSON masking. | Low-priority Debt ticket or documented accepted risk. |

### `PYPOST-685` Delta Comparison Methodology

Every prior `PYPOST-685` finding (`S-*`, `E-*`, `M-*`, `T-*`, `C-*`, `P-*`) and follow-up ticket
(`PYPOST-703`–`PYPOST-715`, `PYPOST-1044`) is evaluated in `30-audit-report.md` using a uniform
six-state disposition classification:

| Disposition | Meaning | Evidence Required |
| --- | --- | --- |
| **Remediated & Holding** | Prior gap fixed in code/docs and verified intact across current callers and new surfaces. | Exact module/line evidence plus regression test reference. |
| **Partially Remediated** | Prior fix addressed the original path, but gaps remain or new sibling surfaces bypass it. | Original fix reference plus remaining/sibling gap evidence. |
| **Unchanged / Still Open** | Prior finding persists with essentially the same behavior and exposure. | Current code/doc location confirming persistence. |
| **Regressed** | Previously passing or remediated control was weakened or bypassed by subsequent changes. | Comparison of `PYPOST-685` baseline vs current code path. |
| **Superseded** | Architectural evolution replaced the audited mechanism (e.g., `C-001`/`C-002` via `PYPOST-1044`). | New mechanism reference and whether new risks apply. |
| **Net-New Finding** | Risk introduced in post-`PYPOST-685` capabilities not covered by the 2026-06 audit. | New surface/module evidence and severity classification. |

### Target `30-audit-report.md` Structure

Step 4 will deliver `ai-tasks/PYPOST-1614/30-audit-report.md` aligned with `AC-1` through `AC-8`:

1. **Executive Summary (`AC-1`):** Audit date, scope metrics, overall security posture verdict, and
   top-priority findings (`P0`–`P3`).
2. **Scope, Non-Goals, Trust Model, and Methodology (`AC-1`):** Reviewed subsystems, explicit
   exclusions, trust assumptions across GUI/MCP/Git/daemon, and exact read-only commands/gates run.
3. **`PYPOST-685` Delta Assessment (`AC-2`):** Full disposition table mapping `S-001`..`P-003` and
   `PYPOST-703`..`PYPOST-715` / `PYPOST-1044` to live behavior.
4. **Secret & Credential Lifecycle Findings (`AC-3`):** Environments, encryption/key sources,
   collection-scoped variables, local overlays, hidden response fields, Git hybrid auth, and MCP
   server/proxy/client configurations.
5. **Operational Leakage Findings (`AC-4`):** Structured logs, diagnostic errors, metrics/OTel,
   alerts, persisted state/history/settings, and user-triggered exports/imports/clipboard.
6. **Subprocess, Transport & Input Validation Boundaries (`AC-5`):** Git & MCP subprocesses,
   HTTP/WebSocket TLS & redirects, inbound MCP/metrics/daemon bind & auth, agent attach IPC,
   import decoders, and template/script execution boundaries.
7. **Policy-to-Runtime Alignment (`AC-6`):** Comparison matrix across `doc/dev/` security, masking,
   encryption, and trust documents identifying alignment and drift.
8. **Prioritized Findings Register & Remediation Directions (`AC-7`, `AC-8`):** Consolidated table
   plus detailed finding cards (`ID`, `Severity`, `Delta Status`, `Affected Surface`, `Evidence`,
   `Exposure Impact`, `High-Level Remediation Direction`, and Step 7 Jira Debt placeholder/link).

## Q&A

| Question | Answer |
| --- | --- |
| Why is Step 3 marked `N/A — no behavioral change (audit/analysis only)`? | `PYPOST-1614` is a read-only audit; no production code, tests, or scripts change here, so there is no behavioral bug to reproduce with a failing test before fixing. Remediation tickets created in Step 7 will each run their own Step 3 failing repro. |
| How does this re-audit avoid simply repeating `PYPOST-685`? | Phase 8 verifies whether `PYPOST-685` controls and `PYPOST-703`–`PYPOST-715` / `PYPOST-1044` fixes held, while Phases 2–7 concentrate on newly introduced boundaries: collection-scoped variables, local overlays, hidden response fields, Git hybrid auth, MCP proxy/client/process isolation, WebSocket TLS/masking, headless daemon, and agent attach IPC. |
| Does `20-architecture.md` contain audit findings? | No. Per Top-Down Step 2 discipline, this document fixes the subsystem map, inspection checklists, severity rubric, and delta methodology; verified findings and evidence go into `30-audit-report.md` in Step 4. |
| Why are findings forbidden from prescribing low-level code designs? | Per `10-requirements.md` (`Zero-Implementation-Prescription Discipline`), findings state the observed risk, affected boundary, exposure impact, and required security outcome so follow-up Jira Debt owners can design clean fixes in their own Step 2. |
| Which `make` gates are used during the audit? | Read-only quality gates `make verify-ai-tasks`, `make lint`, `make typecheck`, and `make test` (wrapped with `td-log run test --task PYPOST-1614 -- make ...`), verifying zero working-tree diffs in `pypost/`, `tests/`, `scripts/`, and `doc/` during Steps 2–7. |
