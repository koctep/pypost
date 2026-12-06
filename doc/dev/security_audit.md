# Security and Secrets Handling Audit

This document summarizes the PyPost security and secrets handling audits: the current
**PYPOST-1614** re-audit (2026-12-06) and the prior **PYPOST-685** baseline (2026-06-12).
The audit verifies environment and settings encryption at rest, UI and response masking,
Git hybrid authentication and library manifest/overlay containment, MCP server/proxy/client/worker
boundaries, agent attach IPC, template and script execution, transport and bind posture, and
execution/history/log sanitization across 333 Python modules under `pypost/`.

It complements the policy and subsystem docs in
[mcp_secrets_policy.md](mcp_secrets_policy.md),
[mcp_trust_model.md](mcp_trust_model.md),
[sensitive_data_masking_policy.md](sensitive_data_masking_policy.md),
[environment_encryption_at_rest.md](environment_encryption_at_rest.md),
[hidden_variables.md](hidden_variables.md),
[hidden_response_fields.md](hidden_response_fields.md),
[collection_storage.md](collection_storage.md),
[git_library_service.md](git_library_service.md),
[library_manifest_and_overlay.md](library_manifest_and_overlay.md),
[mcp_proxy.md](mcp_proxy.md),
[websocket_tls_security.md](websocket_tls_security.md),
[daemon.md](daemon.md), and
[agent_ui_actions_mcp.md](agent_ui_actions_mcp.md).

## Audit Reports

- **Current audit (PYPOST-1614):**
  [ai-tasks/PYPOST-1614/30-audit-report.md](../../ai-tasks/PYPOST-1614/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1614/60-tech-debt.md](../../ai-tasks/PYPOST-1614/60-tech-debt.md)
- **Historical baseline (PYPOST-685):**
  [ai-tasks/PYPOST-685/30-audit-report.md](../../ai-tasks/PYPOST-685/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-685/60-tech-debt.md](../../ai-tasks/PYPOST-685/60-tech-debt.md)

**Current Date:** 2026-12-06 | **Scope:** 333 Python modules under `pypost/`, `doc/dev/` security
specifications, and 19 security regression test files (vs `PYPOST-685` baseline on 2026-06-12)

## Executive Summary (PYPOST-1614)

- **Active Credentials in Tracked Files (`P0` Secret Leak): NONE (0 found).** Regex and AST
  scanning across `git ls-files` and all 333 `pypost/` modules confirmed zero live API keys,
  private keys, bearer tokens, or passwords committed to git, and zero occurrences of
  `shell=True`, `eval`, `compile`, `pickle`, `yaml.unsafe_load`, `tempfile.mktemp`, `os.system`,
  or `os.popen`.
- **Verified Positive Controls:** **16** core controls hold (at-rest `hidden_keys` encryption,
  key provider chain without hardcoded fallback keys, HTTP MCP `list_tools` schema filtering,
  standalone `MCPServerImpl` response/log sanitization, count-only MCP activity logs, `127.0.0.1`
  bind defaults with Starlette `debug=False`, per-collection MCP isolation, outbound TLS defaults,
  allowlisted Agent UI attach actions, bounded JSON / `yaml.SafeLoader` import decoding,
  environment export secret warning, `HiddenToggleLogPolicy`, SSE probe truncation & body-free
  history, single `HistoryManager.append` write path, `CollectionVariable.secret` -> `hidden_keys`
  propagation, and `spawn`-based `McpProcessSupervisor` IPC isolation).
- **Finding Breakdown (`1 P0`, `7 P1`, `8 P2`, `3 P3` — 19 total findings):**
  - **1 P0 (Critical — `F-P0-001`):** `TemplateService` uses an unsandboxed Jinja2
    `Environment()` while `lex_template_expressions` skips `{% ... %}` statement tags (confirmed
    read-only PoC executing Python object traversal); combined with `FunctionRegistry._env`
    reading arbitrary `os.environ` secrets and `collection_import.py` / Git libraries importing
    `post_script` (`ScriptExecutor` `exec()`) without stripping or operator consent.
  - **7 P1 (High — `F-P1-001`–`F-P1-007`):** Unquoted `key_path` in `GIT_SSH_COMMAND` and missing
    `--` option separator in `GitService`; `../` path traversal in library manifest `collections`
    and `LocalOverlayManager` `library_id`; unhardened desktop `AgentUiAttachHost` `AF_UNIX`
    socket (`0o600`, `SO_PEERCRED`, bounded reads); `HTTPClient._error_log_url` missing
    `hidden_keys` redaction and leaking raw `str(exc)` URLs; `SensitiveDataMaskingPolicy` skipping
    `sanitize_headers` heuristics whenever `hidden_keys` is non-empty; `MCPProxyServerImpl`
    returning unsanitized upstream responses/errors and omitting `extra_secrets` in proxy activity
    headers; and unwired `LocalOverlayManager(secrets_codec=None)` with silent plaintext fallback.
  - **8 P2 (Medium — `F-P2-001`–`F-P2-008`):** Unauthenticated local MCP & `/metrics` endpoints
    (`T-004` / `M-007`); `VariableHoverResolver` secret exposure via nested chains and function
    expressions; `GitAuthEnvironmentManager` full `os.environ` inheritance, `StrictHostKeyChecking=no`,
    missing `-F /dev/null`, and raw `GitDiagnosticError` args/logs; `settings_secrets.py` plaintext
    fallback plus plaintext `McpServerConfiguration.headers` and `McpClientConnection`; `DEBUG` URL
    and script-output logging in `CurlGenerator`, `MCPClientService`, and `TabsPresenter` worker
    handlers; standalone `MCPServerImpl` raw exception text and WebSocket MCP
    schema/override/`hidden_response_fields` gaps; `ResponseView` dropping `hidden_response_fields`
    masking above 102,400 chars, on formatter fallback, or on non-JSON payloads; and default umask
    file permissions on `environments.json`, backups, `settings.json`, `history.json`, and
    `library_connections.json`.
  - **3 P3 (Low — `F-P3-001`–`F-P3-003`):** `doc/dev/` security spec drift; dormant
    `McpClientConnection` stdio fields (`command`, `args`, `env`) without execution guardrails;
    and unstripped template `request.url` in `RequestService` alerts and `MetricsRegistry`
    `/metrics` labels.

Severity rubric for `PYPOST-1614`: **P0** (critical exploitable RCE / secret compromise),
**P1** (high-impact secret exposure, injection, traversal, or local IPC gap), **P2** (medium
boundary, masking, logging, or hardening gap), and **P3** (low / defense-in-depth or spec drift).

## Positive Controls Verified (PYPOST-1614)

All **16** positive controls verified holding across runtime inspection and security test runs:

| Control Area | Verified Runtime Behavior | Primary Source Modules |
| --- | --- | --- |
| Environment At-Rest Encryption | Encrypts `Environment.hidden_keys` via `EnvironmentSecretsCodec`; atomic save without logging secret values | `environment_secrets_codec.py`, `environment_variables_adapter.py`, `qt/environment_storage_gateway.py` |
| Multi-Source Key Provider Chain | Explicit precedence (`env`, `keyring`, `secret_store`, `file_cache`) with zero hardcoded fallback master keys | `key_sources/{chain,env,keyring,secret_store,file_cache}.py`, `key_provider.py` |
| MCP `list_tools` Schema & Override Filtering | `McpSecretsPolicy.filter_agent_param_specs` and `validate_environment_overrides` block hidden/env-only secrets from HTTP `inputSchema` and overrides | `mcp_secrets_policy.py`, `mcp_server_impl.py`, `mcp_worker_process.py` |
| MCP Standalone Response & Log Sanitization | `McpResponseSanitizer` redacts response payloads and `post_script` logs on `MCPServerImpl`; `hidden_keys` passed to execution | `mcp_response_sanitizer.py`, `mcp_server_impl.py` |
| MCP Activity Log Count-Only Recording | `McpActivityEntry` records argument counts (`mcp_arg_count`) without keys or values | `mcp_activity_log.py`, `mcp_server_impl.py` |
| Bind Defaults & Starlette `debug=False` | `mcp_host` and `metrics_host` default to `127.0.0.1` with non-loopback `WARNING` logs; Starlette MCP app uses `debug=False` | `models/settings.py`, `bind_address_validation.py`, `mcp_server_impl.py` |
| Per-Collection MCP Isolation | `MCPServerRegistry` and `DaemonRuntime` isolate endpoints per collection via `McpServerConfiguration.enabled` | `mcp_server_registry.py`, `qt/daemon_runtime.py`, `models/settings.py` |
| Outbound HTTP & WebSocket TLS Defaults | Zero `verify=False` calls in `pypost/`; `WebSocketSecurityPolicy` enforces WSS TLS checks unless explicitly disabled per profile | `http_client.py`, `websocket_security_policy.py`, `qt/websocket_transport.py` |
| Agent UI Attach Action Gate | `AgentUiActionsMcpServer` restricts UI automation to allowlisted actions with secret-free payload serialization | `agent/ui_actions_mcp.py` |
| Import YAML/JSON Safety | `collection_import_decode.py` uses iterative bounded JSON scanning and `yaml.SafeLoader` | `collection_import_decode.py`, `collection_import.py` |
| Environment Export Secrets Warning | `EnvironmentListWidget.export_environments()` checks `export_includes_hidden()` and requires confirmation before exporting `hidden_keys` | `ui/widgets/environments/environment_list_widget.py`, `ui/collection_item_dialogs.py`, `environment_export.py` |
| Hidden-Flag Toggle Log Policy | `HiddenToggleLogPolicy` suppresses variable key names (`********`) unless `AppSettings.log_hidden_key_names` is enabled | `hidden_toggle_log_policy.py` |
| SSE Probe Truncation & No Body History | `HistoryEntry` omits response bodies; SSE probes truncate summaries | `http_client.py`, `models/models.py` |
| Single History Write Path | Only `RequestService` calls `HistoryManager.append` through `SensitiveDataMaskingPolicy` | `request_service.py`, `history_manager.py` |
| Collection Variable Secret Propagation | `import_collection_variables_to_environment` propagates `CollectionVariable.secret` to `hidden_keys` and strips from `mcp_overridable_keys` | `collection_variable_import.py` |
| MCP Process-Mode Worker & IPC Isolation | `McpProcessSupervisor` uses `spawn` over duplex `Pipe` with `MSG_V = 1` validation, omits `os.environ`/`TemplateService` from IPC payloads, gates debug IPC with `PYPOST_MCP_ALLOW_DEBUG_IPC=1`, and escalates `STOP` -> `SIGTERM` -> `SIGKILL` | `mcp_process_supervisor.py`, `mcp_worker_process.py`, `mcp_worker_ipc.py` |

## Key Findings & Tracked Follow-ups (PYPOST-1614)

All 19 findings from [30-audit-report.md](../../ai-tasks/PYPOST-1614/30-audit-report.md) are
accounted for in [60-tech-debt.md](../../ai-tasks/PYPOST-1614/60-tech-debt.md) across **8**
consolidated Jira `Debt` issues (`PYPOST-1627`–`PYPOST-1634`) and sibling cross-references:

| ID | Severity | Finding | Primary Location(s) | Follow-up Jira |
| --- | --- | --- | --- | --- |
| `F-P0-001` | **P0** | Unsandboxed Jinja2 `Environment()` `{% ... %}` SSTI bypass + `env()` arbitrary `os.environ` read + unconsented imported `post_script` `exec()` | `template_service.py`, `template_expression_tokenizer.py`, `function_registry.py`, `script_executor.py`, `collection_import.py` | [PYPOST-1627](https://pypost.atlassian.net/browse/PYPOST-1627) (`TD-1`) |
| `F-P1-001` | **P1** | Unquoted `key_path` in `GIT_SSH_COMMAND` and missing `--` option separator in `GitLibraryService` | `git_auth.py`, `git_service.py` | [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628) (`TD-2`) |
| `F-P1-002` | **P1** | Path traversal (`../`) in library manifest `collections` paths and `LocalOverlayManager` `library_id` | `library_manifest.py`, `library_manager_service.py`, `library_runtime_resolver.py`, `local_overlay_manager.py` | [PYPOST-1629](https://pypost.atlassian.net/browse/PYPOST-1629) (`TD-3`) |
| `F-P1-003` | **P1** | Desktop `AgentUiAttachHost` `AF_UNIX` socket auto-started without `0o600` mode, `SO_PEERCRED` UID check, or bounded `_recv_line` | `main.py`, `agent/attach_ipc.py` | [PYPOST-1630](https://pypost.atlassian.net/browse/PYPOST-1630) (`TD-4`) |
| `F-P1-004` | **P1** | `HTTPClient._error_log_url` omits `hidden_keys` redaction and propagates raw `str(exc)` URLs to logs/UI errors | `http_client.py`, `ui/presenters/tabs_presenter_worker.py` | [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) (`TD-6`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |
| `F-P1-005` | **P1** | `SensitiveDataMaskingPolicy.build_history_safe_fields` skips `sanitize_headers` heuristic redaction when `hidden_keys` is non-empty | `sensitive_data_masking_policy.py` | [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) (`TD-6`) |
| `F-P1-006` | **P1** | `MCPProxyServerImpl` forwards upstream payloads unsanitized, leaks raw exceptions, and omits `extra_secrets` in activity headers | `mcp_proxy_server_impl.py`, `mcp_proxy_headers.py` | [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631) (`TD-5`), coord. [PYPOST-1575](https://pypost.atlassian.net/browse/PYPOST-1575), [PYPOST-1576](https://pypost.atlassian.net/browse/PYPOST-1576) |
| `F-P1-007` | **P1** | `LocalOverlayManager` instantiated with `secrets_codec=None` in production and falls back silently to plaintext on error | `library_manager_service.py`, `ui/presenters/library_presenter.py`, `local_overlay_manager.py` | [PYPOST-1629](https://pypost.atlassian.net/browse/PYPOST-1629) (`TD-3`), coord. [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) |
| `F-P2-001` | **P2** | Unauthenticated local MCP HTTP/SSE endpoints and Prometheus `/metrics` listener (`PYPOST-685` `T-004` / `M-007`) | `mcp_streamable_http.py`, `mcp_legacy_sse.py`, `mcp_server_registry.py`, `metrics_server.py` | [PYPOST-1630](https://pypost.atlassian.net/browse/PYPOST-1630) (`TD-4`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |
| `F-P2-002` | **P2** | `VariableHoverResolver` exposes `hidden_keys` in GUI tooltips via nested chains and function expressions | `ui/widgets/mixins.py` | [PYPOST-1634](https://pypost.atlassian.net/browse/PYPOST-1634) (`TD-7`) |
| `F-P2-003` | **P2** | `GitAuthEnvironmentManager` copies full `os.environ`, permits `StrictHostKeyChecking=no`, omits `-F /dev/null`; `GitLibraryService` logs raw args/output | `git_auth.py`, `git_service.py`, `models/git_library.py` | [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628) (`TD-2`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |
| `F-P2-004` | **P2** | `settings_secrets.py` plaintext webhook fallback; plaintext `McpServerConfiguration.headers` and `McpClientConnection` credentials | `settings_secrets.py`, `models/settings.py`, `models/mcp_client.py` | [PYPOST-1633](https://pypost.atlassian.net/browse/PYPOST-1633) (`TD-8`), coord. [PYPOST-1573](https://pypost.atlassian.net/browse/PYPOST-1573) |
| `F-P2-005` | **P2** | `CurlGenerator`, `MCPClientService`, and `TabsPresenter` worker log resolved URLs, raw exceptions, and unredacted script output | `curl_generator.py`, `mcp_client_service.py`, `ui/presenters/tabs_presenter_worker.py` | [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) (`TD-6`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |
| `F-P2-006` | **P2** | Standalone `MCPServerImpl` returns raw `str(e)` on error; WebSocket MCP omits non-hidden filtering, override checks, and `hidden_response_fields` | `mcp_server_impl.py`, `websocket_mcp_tools.py`, `core/qt/websocket_probe_runner.py` | [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631) (`TD-5`), coord. [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) |
| `F-P2-007` | **P2** | `ResponseView` drops `hidden_response_fields` masking above 102,400 chars, on formatter fallback, and on non-JSON payloads | `ui/widgets/response_view.py`, `ui/widgets/response_mask_controller.py` | [PYPOST-1634](https://pypost.atlassian.net/browse/PYPOST-1634) (`TD-7`) |
| `F-P2-008` | **P2** | `environments.json`, backups, `settings.json`, `history.json`, and `library_connections.json` written with default umask instead of `0o600`/`0o700` | `storage.py`, `config_manager.py`, `history_manager.py`, `library_connection_store.py` | [PYPOST-1633](https://pypost.atlassian.net/browse/PYPOST-1633) (`TD-8`) |
| `F-P3-001` | **P3** | Documentation-to-runtime drift across `doc/dev/` security specs (`git_library_service.md`, `library_manifest_and_overlay.md`, `mcp_proxy.md`, `mcp_trust_model.md`) | `doc/dev/*.md` | Cross-ref [PYPOST-1619](https://pypost.atlassian.net/browse/PYPOST-1619) (and `TD-2`/`TD-3`/`TD-5`) |
| `F-P3-002` | **P3** | Dormant stdio fields (`command`, `args`, `env`) in `McpClientConnection` persisted without import/execution guardrails | `models/mcp_client.py`, `collection_import.py` | [PYPOST-1633](https://pypost.atlassian.net/browse/PYPOST-1633) (`TD-8`) |
| `F-P3-003` | **P3** | `RequestService` exhaustion alerts and `MetricsRegistry` `/metrics` `endpoint` label emit unstripped template `request.url` | `request_service.py`, `metrics_registry.py` | [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) (`TD-6`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |

### Consolidated Follow-up Debt Items (`PYPOST-1627`–`PYPOST-1634`) & Cross-References

- **[PYPOST-1627](https://pypost.atlassian.net/browse/PYPOST-1627) (`TD-1`, Highest):** Sandbox
  `TemplateService` Jinja2 evaluation and block `{% ... %}` tags, restrict `FunctionRegistry._env`
  OS environment access, and gate imported/cloned `post_script` execution (`F-P0-001`).
- **[PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628) (`TD-2`, High):** Quote
  `key_path` in `GIT_SSH_COMMAND`, enforce `--` end-of-options separation in `GitLibraryService`,
  use a minimal child env allowlist, enforce `-F /dev/null`, restrict `StrictHostKeyChecking=no`,
  and scrub `GitDiagnosticError` / logs (`F-P1-001`, `F-P2-003`).
- **[PYPOST-1629](https://pypost.atlassian.net/browse/PYPOST-1629) (`TD-3`, High):** Enforce
  `resolve().is_relative_to()` containment on library manifest `collections` and `manifest.id`,
  wire `EnvironmentSecretsCodec` into production `LocalOverlayManager` instances, and fail closed
  on overlay encryption errors (`F-P1-002`, `F-P1-007`).
- **[PYPOST-1630](https://pypost.atlassian.net/browse/PYPOST-1630) (`TD-4`, High):** Harden
  `AgentUiAttachHost` `AF_UNIX` permissions (`0o600`/`0o700`), `SO_PEERCRED` peer UID verification,
  bounded `_recv_line`, and opt-in startup; add local bearer-token auth and Host/Origin checks to
  MCP HTTP/SSE and `/metrics` listeners (`F-P1-003`, `F-P2-001`).
- **[PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631) (`TD-5`, High):** Enforce
  `McpResponseSanitizer` (`hidden_keys` + `extra_secrets`) and error sanitization on
  `MCPProxyServerImpl` and `MCPServerImpl` exceptions, and bring WebSocket MCP schemas/probes to
  parity with `McpSecretsPolicy` and `hidden_response_fields` (`F-P1-006`, `F-P2-006`).
- **[PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) (`TD-6`, High):** Propagate
  `hidden_keys` and `str(exc)` sanitization in `HTTPClient` / worker errors, fix
  `SensitiveDataMaskingPolicy` header heuristics when `hidden_keys` is non-empty, sanitize
  `CurlGenerator` / `MCPClientService` / worker logs, and strip query/userinfo from alert and
  metric URLs (`F-P1-004`, `F-P1-005`, `F-P2-005`, `F-P3-003`).
- **[PYPOST-1633](https://pypost.atlassian.net/browse/PYPOST-1633) (`TD-8`, Medium):** Remove
  silent plaintext fallback in `settings_secrets.py`, encrypt/protect `McpServerConfiguration.headers`
  and `McpClientConnection.headers`, enforce `0o600`/`0o700` POSIX permissions on core storage
  files, and guard dormant `McpClientConnection` stdio fields (`F-P2-004`, `F-P2-008`, `F-P3-002`).
- **[PYPOST-1634](https://pypost.atlassian.net/browse/PYPOST-1634) (`TD-7`, Medium):** Mask
  `hidden_keys` before evaluating nested/function expressions in `VariableHoverResolver` and
  prevent unmasked fallback in `ResponseView` above 102,400 chars, on formatter fallback, or on
  non-JSON payloads (`F-P2-002`, `F-P2-007`).
- **Cross-referenced Code Audit & Open Backlog Coordination:**
  - [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (`Audit: observability and logging`)
    — log-sink hygiene, `DEBUG` log policy, `MetricsRegistry` label hygiene, and `/metrics`
    posture (`F-P1-004`, `F-P2-003`, `F-P2-005`, `F-P3-003`, `F-P2-001`).
  - [PYPOST-1619](https://pypost.atlassian.net/browse/PYPOST-1619) (`Audit: documentation and ADR alignment`)
    — broader `doc/dev/` drift reconciliation (`F-P3-001`).
  - Adjacent open backlog Debt tickets coordinated with `TD-3`/`TD-5`/`TD-8`:
    [PYPOST-1573](https://pypost.atlassian.net/browse/PYPOST-1573) (strict MCP config mutations),
    [PYPOST-1575](https://pypost.atlassian.net/browse/PYPOST-1575) &
    [PYPOST-1576](https://pypost.atlassian.net/browse/PYPOST-1576) (proxy `_connect_upstream`
    `extra_secrets` refactor & tests),
    [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (decoupling
    `websocket_mcp_tools.py` from `PySide6`), and
    [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) (centralizing
    `LibraryManagerService` in `compose_app()`).

## Delta from PYPOST-685 (2026-06-12) to PYPOST-1614 (2026-12-06)

Every finding ID from [PYPOST-685/30-audit-report.md](../../ai-tasks/PYPOST-685/30-audit-report.md)
is reconciled below:

| Baseline ID | Baseline Finding (2026-06-12) | Historical Jira Ref | PYPOST-1614 Status | Observed Current State & Cross-Ref |
| --- | --- | --- | --- | --- |
| `S-001` | Hidden-var encryption at rest works as documented | — | **Remediated & Holding** | `EnvironmentSecretsCodec` + `EnvironmentVariablesAdapter` holding |
| `S-002` | Non-hidden env values plaintext on disk | [PYPOST-707](https://pypost.atlassian.net/browse/PYPOST-707) | **Unchanged / Still Open** | Intended scope per `environment_encryption_at_rest.md` |
| `S-003` | Settings webhook auth header plaintext | [PYPOST-708](https://pypost.atlassian.net/browse/PYPOST-708) | **Partially Remediated** | `settings_secrets.py` encrypts when key available; plaintext fallback (`F-P2-004` / `PYPOST-1633`) |
| `S-004` | Hidden-variable UI masking aligned | — | **Regressed** | Env table holds, but `VariableHoverResolver` exposes indirect/function expressions (`F-P2-002` / `PYPOST-1634`) |
| `S-005` | Collections persisted as plaintext JSON | [PYPOST-713](https://pypost.atlassian.net/browse/PYPOST-713) | **Unchanged / Still Open** | Plaintext JSON by design; documented in [collection_storage.md](collection_storage.md#security-operator-guidance) |
| `E-001` | History masking limited to `hidden_keys` | [PYPOST-706](https://pypost.atlassian.net/browse/PYPOST-706) | **Partially Remediated** | Heuristics added, but `build_history_safe_fields` skips `sanitize_headers` when `hidden_keys` non-empty (`F-P1-005` / `PYPOST-1632`) |
| `E-002` | Single history write path with masking hook | — | **Remediated & Holding** | Sole `HistoryManager.append` path via `RequestService` |
| `E-003` | `HTTPClient` error logs emit resolved URLs | [PYPOST-709](https://pypost.atlassian.net/browse/PYPOST-709) | **Partially Remediated** | `_error_log_url` added, but omits `hidden_keys` & raw `str(exc)` (`F-P1-004` / `PYPOST-1632`) |
| `E-004` | History observability logs masked URL at DEBUG | — | **Remediated & Holding** | `RequestService` logs post-masking URL (`F-P1-005` caveat applies on headers) |
| `E-005` | Retry/alert paths use template URL | — | **Remediated & Holding** | Template URL preserved (`F-P3-003` notes hardcoded query/userinfo risk) |
| `E-006` | Hidden toggle log policy aligned | — | **Remediated & Holding** | `HiddenToggleLogPolicy` enforced |
| `E-007` | Copy cURL behavior matches documented intent | — | **Remediated & Holding** | Active vs history split intact (`F-P2-005` notes DEBUG log of `final_url`) |
| `E-008` | Response bodies not persisted in history | — | **Remediated & Holding** | `HistoryEntry` excludes response bodies |
| `M-001` | `list_tools` schema filtering aligned | — | **Remediated & Holding** | `McpSecretsPolicy` filters HTTP schemas (`F-P2-006` tracks WebSocket sibling gap) |
| `M-002` | Full upstream response body returned to MCP agents | [PYPOST-703](https://pypost.atlassian.net/browse/PYPOST-703) | **Partially Remediated** | Fixed on `MCPServerImpl` (`McpResponseSanitizer`), missing on `MCPProxyServerImpl` (`F-P1-006` / `PYPOST-1631`) |
| `M-003` | Post-script logs exposed to MCP agents | [PYPOST-710](https://pypost.atlassian.net/browse/PYPOST-710) | **Remediated & Holding** | `McpResponseSanitizer.sanitize_logs` enforced on `MCPServerImpl` |
| `M-004` | MCP activity log excludes argument values | — | **Remediated & Holding** | Stores `mcp_arg_count` only |
| `M-005` | MCP execution omits `hidden_keys` (latent) | [PYPOST-714](https://pypost.atlassian.net/browse/PYPOST-714) | **Remediated & Holding** | `mcp_server_impl.py:341` now passes `hidden_keys` |
| `M-006` | Tool descriptions operator static text | — | **Remediated & Holding** | Static text contract preserved |
| `M-007` | Metrics MCP surface unauthenticated | [PYPOST-712](https://pypost.atlassian.net/browse/PYPOST-712) | **Unchanged / Still Open** | Still unauthenticated (`F-P2-001` / `PYPOST-1630`) |
| `T-001` | Outbound HTTP uses requests TLS defaults | — | **Remediated & Holding** | Zero `verify=False` across `pypost/` |
| `T-002` | Metrics server defaults to `0.0.0.0` | [PYPOST-704](https://pypost.atlassian.net/browse/PYPOST-704) | **Remediated & Holding** | `metrics_host` defaults to `127.0.0.1` + non-loopback `WARNING` |
| `T-003` | Collection MCP defaults to localhost | — | **Remediated & Holding** | Loopback default intact (`bind_address_validation.py`) |
| `T-004` | Inbound MCP has no authentication | [PYPOST-705](https://pypost.atlassian.net/browse/PYPOST-705) | **Unchanged / Still Open** | No auth middleware on HTTP/SSE MCP transports (`F-P2-001` / `PYPOST-1630`) |
| `T-005` | Starlette `debug=True` on MCP app | [PYPOST-715](https://pypost.atlassian.net/browse/PYPOST-715) | **Remediated & Holding** | `debug=False` enforced (`mcp_server_impl.py`) |
| `C-001` | MCP tools span all loaded collections | [PYPOST-711](https://pypost.atlassian.net/browse/PYPOST-711) | **Remediated & Holding** | Per-collection MCP server isolation via `MCPServerRegistry` (`PYPOST-1044`) |
| `C-002` | `enable_mcp` env-level gate | — | **Superseded** | `McpServerConfiguration.enabled` replaced `Environment.enable_mcp` for `MCPServerRegistry` and `DaemonRuntime` (retained only for legacy fallback/migration) |
| `C-003` | No role-based or multi-user ACL | — | **Superseded** | Out of single-user local client scope (documented) |
| `P-001` | Third-party PII in MCP tool results | [PYPOST-703](https://pypost.atlassian.net/browse/PYPOST-703) | **Partially Remediated** | Fixed on `MCPServerImpl`, open on `MCPProxyServerImpl` (`F-P1-006` / `PYPOST-1631`) |
| `P-002` | Request-side PII in history when not hidden | [PYPOST-706](https://pypost.atlassian.net/browse/PYPOST-706) | **Partially Remediated** | Heuristics added, `F-P1-005` header bypass remains (`PYPOST-1632`) |
| `P-003` | SSE probe truncates event data | — | **Remediated & Holding** | Truncated probe summaries holding |

**Net-New Findings Since `PYPOST-685`:** `F-P0-001` (`TemplateService` SSTI / `env()` / `post_script`),
`F-P1-001` (`git_auth` / `git_service`), `F-P1-002` (library manifest/overlay traversal),
`F-P1-003` (desktop `attach_ipc`), `F-P1-006` (`MCPProxyServerImpl`), `F-P1-007` (overlay
encryption unwired), `F-P2-002` (hover expressions), `F-P2-003` (git env / `StrictHostKeyChecking`
/ diagnostics), `F-P2-005` (`CurlGenerator` / `MCPClientService` / worker logs), `F-P2-006`
(WebSocket MCP & standalone MCP error path), `F-P2-007` (`ResponseView` >100 KB masking bypass),
`F-P2-008` (file permissions), `F-P3-001`, and `F-P3-002`.

## Historical Baseline Context (PYPOST-685, 2026-06-12)

The `PYPOST-685` baseline established the initial single-user local security posture and tracked
twelve prioritized remediation items (`3 P1`, `8 P2`, `3 P3`) in
[ai-tasks/PYPOST-685/60-tech-debt.md](../../ai-tasks/PYPOST-685/60-tech-debt.md). The
accepted design boundaries below remain unchanged in `PYPOST-1614`:

### Storage and UI

- **`S-002` ([PYPOST-707](https://pypost.atlassian.net/browse/PYPOST-707)):** Non-hidden environment
  values persist in plaintext by design; operators must mark sensitive variables as hidden.
- **`S-005` ([PYPOST-713](https://pypost.atlassian.net/browse/PYPOST-713)):** Collections persist
  as plaintext JSON — see [collection_storage.md](collection_storage.md#security-operator-guidance)
  for operator guidance (note: imported/cloned untrusted `post_script` execution is separately
  addressed by `F-P0-001` / [PYPOST-1627](https://pypost.atlassian.net/browse/PYPOST-1627)).
- **`M-006` & `C-003`:** Tool descriptions remain operator-controlled static text, and multi-user
  RBAC remains out of scope for the single-user local API client (`PYPOST-1630` addresses local
  IPC/endpoint hardening on shared hosts).

## Documentation and Policy Alignment (Phase 8)

| `doc/dev/` Policy / Spec Document | Documented Security Contract | Observed Runtime Alignment (2026-12-06) | Discrepancy / Finding |
| --- | --- | --- | --- |
| `mcp_secrets_policy.md` | Filter env-only/hidden vars from MCP schemas; merge at call time | Aligned on HTTP `MCPServerImpl`; partial on WebSocket MCP | `F-P2-006` |
| `mcp_trust_model.md` | Single-user local trust boundary; response sanitization; per-collection endpoints | Standalone server aligned; proxy server lacks response sanitization | `F-P1-006`, `F-P2-001` |
| `sensitive_data_masking_policy.md` | Mask `hidden_keys` and sensitive headers/tokens in history & error paths | Header heuristic skipped when `hidden_keys` non-empty; `HTTPClient` omits `hidden_keys` | `F-P1-004`, `F-P1-005` |
| `environment_encryption_at_rest.md` | Encrypt `hidden_keys` in `environments.json` via configured key source | Fully aligned | Positive control (`S-001`) |
| `hidden_variables.md` | Mask hidden vars in Env UI, hover previews, and toggle logs | Hover indirect/function evaluation exposes hidden values | `F-P2-002` |
| `hidden_response_fields.md` | Mask configured response selectors in GUI and MCP responses | GUI `ResponseView` drops masking >102,400 chars or non-JSON; WebSocket probe ignores | `F-P2-006`, `F-P2-007` |
| `git_library_service.md` | Hybrid Git auth, SSH key isolation (`-F /dev/null`), safe diagnostics | Missing `-F /dev/null`, unquoted `key_path`, missing `--`, raw error args, `os.environ` inherited | `F-P1-001`, `F-P2-003`, `F-P3-001` |
| `library_manifest_and_overlay.md` | Local overlay secrets encrypted at rest; manifest containment | `LocalOverlayManager` instantiated with `secrets_codec=None` + traversal gaps | `F-P1-002`, `F-P1-007`, `F-P3-001` |
| `mcp_proxy.md` | Header redaction (`extra_secrets`) and upstream error classification | `call_tool`/`get_prompt`/`read_resource` unsanitized; `_record_proxy_activity` omits `extra_secrets` | `F-P1-006` |
| `websocket_tls_security.md` | Secure TLS verification defaults for `wss://` unless explicitly disabled | Aligned in `websocket_security_policy.py` & `qt/websocket_transport.py` | Positive control |
| `daemon.md` | Headless daemon loopback defaults and isolated storage/runtime | Aligned on loopback default; shares unauthenticated HTTP MCP surface | `F-P2-001` |
| `agent_ui_actions_mcp.md` | Allowlisted UI actions via attach IPC | `AF_UNIX` socket lacks `0o600`, `SO_PEERCRED`, and bounded line reads | `F-P1-003` |

## Related

- [MCP Secrets Policy](mcp_secrets_policy.md)
- [Inbound MCP Trust Model](mcp_trust_model.md)
- [Sensitive Data Masking Policy](sensitive_data_masking_policy.md)
- [Environment Encryption at Rest](environment_encryption_at_rest.md)
- [Hidden Variables](hidden_variables.md)
- [Hidden Response Fields](hidden_response_fields.md)
- [MCP Integration](mcp_integration.md)
- [MCP Reverse Proxy](mcp_proxy.md)
- [Request Execution](request_execution.md)
- [Collection Storage](collection_storage.md) — plaintext persistence and operator security
  guidance (`S-005` / `PYPOST-713`)
- [Git Library Service](git_library_service.md)
- [Library Manifest and Local Secrets Overlay Manager](library_manifest_and_overlay.md)
- [WebSocket TLS and Connection-Security Policy](websocket_tls_security.md)
- [Dual Runtime Distribution Modes and Headless Daemon](daemon.md)
- [Agent UI Actions MCP](agent_ui_actions_mcp.md)

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686)](test_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687)](maintainability_audit.md)
- [Observability and Logging Audit (PYPOST-688)](observability_audit.md)
- [Performance and Scalability Audit (PYPOST-689)](performance_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690)](documentation_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)
