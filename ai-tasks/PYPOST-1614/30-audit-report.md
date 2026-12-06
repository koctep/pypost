# PYPOST-1614: Security and Secrets Handling Audit Report

**Task:** PYPOST-1614 — Audit: security and secrets handling
**Audit Type:** Read-Only Security & Secrets Audit (Step 4 Execution)
**Baseline Reference:** [PYPOST-685 Audit Report](../PYPOST-685/30-audit-report.md) & [Security Audit Doc](../../doc/dev/security_audit.md)
**Requirements & Architecture:** [10-requirements.md](10-requirements.md) (`FR-1`..`FR-10`, `AC-1`..`AC-8`), [20-architecture.md](20-architecture.md) (Phases 1–8)
**Repository Posture:** Zero production, test, script, or documentation edits (`git diff --stat pypost/ tests/ scripts/ doc/` empty)

---

## 1. Executive Summary & Verdict

### Key Security Callout (Active Credentials vs. Exploitable Vulnerabilities)

- **Active/Live Credentials in Tracked Files (`P0` Secret Leak): NONE (0 found).** Full scanning across `git ls-files` confirmed zero live API keys, private keys, bearer tokens, passwords, or service credentials committed anywhere in the repository. Only a synthetic documentation placeholder (`ghp_exampleToken1234567890` in `doc/dev/git_library_service.md:190`) and a policy prohibition example (`ai-tasks/PYPOST-1368/50-observability.md:120`) matched token patterns.
- **High-Risk Exploitable Vulnerability (`P0`): 1 CONFIRMED (`F-P0-001`).** `TemplateService` constructs an unsandboxed Jinja2 `Environment()` (`pypost/core/template_service.py:38`), while expression validation (`lex_template_expressions`) inspects only `{{ ... }}` tokens and returns `ValidationResult.valid()` for Jinja2 `{% ... %}` statement tags. Read-only verification confirmed `TemplateService().render_string("{% print(().__class__.__base__.__subclasses__()|length > 0) %}", {})` executes Python object traversal and returns `'True'`. Combined with `env()` (`function_registry.py:48-54`) reading arbitrary `os.environ` secrets and `CollectionImport` importing `post_script` (`script_executor.py:92` `exec()`) without stripping or operator consent, opening/rendering untrusted imported collections or cloned Git library templates leads to arbitrary code execution and `os.environ` secret exfiltration.

### Finding Severity Summary

| Severity | Count | Finding IDs | Summary Theme |
| --- | --- | --- | --- |
| **P0 (Critical)** | **1** | `F-P0-001` | Unsandboxed Jinja2 `Environment()` `{% ... %}` SSTI bypass + `env()` OS env read + unconsented imported `post_script` `exec()` (0 live credentials in git) |
| **P1 (High)** | **7** | `F-P1-001`..`F-P1-007` | Unquoted `key_path` in `GIT_SSH_COMMAND` & missing `--` in `git`; library manifest/overlay `../` path traversal; unhardened desktop `AF_UNIX` socket; `HTTPClient` error URL/exc redaction gaps; `SensitiveDataMaskingPolicy` header redaction bypass when `hidden_keys` non-empty; `MCPProxyServerImpl` unsanitized upstream responses/errors; unwired local overlay encryption + plaintext fallback |
| **P2 (Medium)** | **8** | `F-P2-001`..`F-P2-008` | Unauthenticated local MCP & Prometheus `/metrics` endpoints (`T-004`/`M-007`); `VariableHoverResolver` secret exposure via indirect/function templates; `git` inherited `os.environ`, `StrictHostKeyChecking=no`, and raw arg/stderr logging; settings plaintext fallback + plaintext MCP headers; `CurlGenerator` / `MCPClientService` / worker DEBUG URL & output logs; standalone MCP error leak & WebSocket MCP schema/override/hidden-field gaps; `ResponseView` >100 KB / non-JSON masking bypass; default umask storage file permissions |
| **P3 (Low)** | **3** | `F-P3-001`..`F-P3-003` | `doc/dev/` security specification drift; dormant `McpClientConnection` stdio fields without execution guardrails; template `request.url` in `RequestService` alerts and `MetricsRegistry` `/metrics` labels |
| **Total** | **19** | `F-P0-001`..`F-P3-003` | Plus 16 verified baseline/remediated security controls |

### Requirements & Acceptance Criteria Coverage (`FR-1`..`FR-10`, `AC-1`..`AC-8`)

| Requirement / AC | Scope | Status | Evidence Section |
| --- | --- | --- | --- |
| `FR-1` / `AC-2` | Baseline delta tracking against `PYPOST-685` (`security_audit.md`) | **PASS** | Section 5 (all 31 baseline IDs mapped) |
| `FR-2` / `AC-3` | Variable & secret lifecycle (environments, collection-scoped vars, overlays, hidden response fields) | **PASS** | Section 3, `F-P1-005`, `F-P1-007`, `F-P2-002`, `F-P2-007` |
| `FR-3` / `AC-3` | Git hybrid authentication assessment | **PASS** | `F-P1-001`, `F-P1-002`, `F-P2-003` |
| `FR-4` / `AC-3` | MCP configuration & boundary assessment | **PASS** | Section 3, `F-P1-006`, `F-P2-001`, `F-P2-004`, `F-P2-006` |
| `FR-5` / `AC-4` | Leakage in logs, metrics & error surfaces | **PASS** | `F-P1-004`, `F-P2-003`, `F-P2-005`, `F-P2-006`, `F-P3-003` |
| `FR-6` / `AC-4` | Leakage in persisted & exported files | **PASS** | Section 3, `F-P1-005`, `F-P1-007`, `F-P2-004`, `F-P2-008` |
| `FR-7` / `AC-5` | Subprocess boundary assessment (Git, MCP workers, AST/`exec`) | **PASS** | Section 2, `F-P1-001`, `F-P2-003`, `F-P3-002` |
| `FR-8` / `AC-5` | Transport & input validation assessment (TLS, bind, auth, IPC, import/template validation) | **PASS** | Section 3, `F-P0-001`, `F-P1-002`, `F-P1-003`, `F-P2-001` |
| `FR-9` / `AC-6` | Policy-to-behavior alignment against `doc/dev/` | **PASS** | Section 6, `F-P3-001` |
| `FR-10` / `AC-1`, `AC-7` | Prioritized reporting, non-goals, severity/impact & non-prescriptive remediation | **PASS** | Sections 1, 2, 4, 8 |
| `AC-8` | Read-only integrity (`git diff --stat` empty), Step 7 Debt tickets, Step 8 `doc/dev/` update | **Partial — Read-only verified (`PASS` in Section 7); Step 7 & Step 8 pending** | Section 7 (`git diff --stat` empty), [00-roadmap.md](00-roadmap.md) |

---

## 2. Methodology, Scope & Baseline Checks

All 8 inspection phases specified in [20-architecture.md](20-architecture.md) were executed directly against current workspace source code under `pypost/`, documentation under `doc/dev/`, and test regressions under `tests/`:

1. **Phase 1 — Baseline Gates, AST & Secret Literal Scans:**
   - AST scan across **333 Python source files** under `pypost/` confirmed **zero** occurrences of `shell=True`, `eval`, `compile`, `pickle`, `yaml.unsafe_load`, `tempfile.mktemp`, `os.system`, or `os.popen`.
   - Flagged sensitive primitives inspected in context: `exec(script, {}, local_scope)` (`pypost/core/script_executor.py:92`), `subprocess.Popen` (`pypost/core/git_service.py:207`), `multiprocessing.get_context` (`pypost/core/mcp_process_supervisor.py:118`), and PyYAML safe APIs (`yaml.safe_load`, `yaml.safe_load_all`, `yaml.compose_all` with `Loader=yaml.SafeLoader`).
   - Regex secret-literal scan across `git ls-files` confirmed zero live secrets in tracked files.
2. **Phase 2 — Encryption & Key Management:** `environment_secrets_codec.py`, `environment_variables_adapter.py`, `settings_secrets.py`, `encryption_config.py`, `encryption_key.py`, `key_provider.py`, `key_source_constants.py`, `key_sources/{chain,env,keyring,secret_store,file_cache}.py`, `config_manager.py`, `models/settings.py`, `storage.py`, `encryption_migration.py`, `qt/environment_storage_{gateway,worker}.py`.
3. **Phase 3 — Variables, Overlays, Hidden Response Fields & UI Masking:** `local_overlay_manager.py`, `variable_resolver.py`, `library_runtime_resolver.py`, `collection_variable_import.py`, `sensitive_data_masking_policy.py`, `sensitive_text_sanitizer.py`, `json_selector_engine.py`, `header_selector_prefix.py`, `response_mask_controller.py`, `response_view.py`, `mixins.py`, `environment_variables_widget.py`, `mcp_tools_overview_dialog.py`, `library_manager_service.py`, `websocket/stream_view.py`, `collection_variables_table_model.py`, `websocket_stream.py`, `models/collection_variable.py`, `tabs_presenter_worker.py`.
4. **Phase 4 — Git Hybrid Auth & Subprocess/IPC Boundaries:** `git_auth.py`, `git_service.py`, `library_connection_store.py`, `library_manifest.py`, `models/{git_library,library_manifest}.py`, `library_dialogs.py`, `mcp_process_supervisor.py`, `mcp_server_runner.py`, `mcp_worker_ipc.py`, `mcp_worker_process.py`.
5. **Phase 5 — MCP Server, Proxy, Client & Agent Trust Boundaries:** `mcp_secrets_policy.py`, `mcp_server_impl.py`, `mcp_response_sanitizer.py`, `mcp_proxy_server_impl.py`, `mcp_proxy_headers.py`, `websocket_mcp_tools.py`, `websocket_probe.py`, `models/mcp_client.py`, `mcp_client_service.py`, `mcp_client_registry.py`, `mcp_client_persisted_fields.py`, `mcp_server_registry.py`, `agent/ui_actions_mcp.py`.
6. **Phase 6 — Daemon, Bind Posture, Attach IPC, Transport & Input Validation:** `daemon.py`, `daemon_config.py`, `daemon_storage.py`, `qt/daemon_runtime.py`, `main.py`, `mcp_streamable_http.py`, `mcp_legacy_sse.py`, `bind_address_validation.py`, `metrics_server.py`, `agent/attach_ipc.py`, `http_client.py`, `websocket_security_policy.py`, `qt/websocket_transport.py`, `qt/websocket_session.py`, `collection_import.py`, `collection_import_decode.py`, `template_service.py`, `template_service_render.py`, `template_expression_tokenizer.py`, `function_registry.py`, `function_expression_resolver.py`, `script_executor.py`.
7. **Phase 7 — Logs, Metrics, Errors & Exports/Imports:** `environment_variable_resolver.py`, `environment_export.py`, `environment_import.py`, `collection_export.py`, `websocket_stream_export.py`, `curl_generator.py`, `history_manager.py`, `request_service.py`, `alert_manager.py`, `mcp_activity_log.py`, `metrics_registry.py`, `metrics_otel.py`, `qt/state_manager.py`, `hidden_toggle_log_policy.py`.
8. **Phase 8 — Policy Alignment:** Compared runtime against `doc/dev/` security & architecture documentation.

---

## 3. Positive Security Controls Verified Holding

| Control Area | Verified Runtime Behavior | Source Modules |
| --- | --- | --- |
| Environment At-Rest Encryption | Encrypts `Environment.hidden_keys` cleanly via `EnvironmentSecretsCodec`; atomic save without logging secret values | `environment_secrets_codec.py`, `environment_variables_adapter.py`, `qt/environment_storage_gateway.py` |
| Multi-Source Key Provider Chain | Explicit resolution precedence (`env`, `keyring`, `secret_store`, `file_cache`) without hardcoded fallback master keys | `key_sources/{chain,env,keyring,secret_store,file_cache}.py`, `key_provider.py` |
| MCP `list_tools` Schema & Override Filtering | `McpSecretsPolicy.filter_agent_param_specs` and `validate_environment_overrides` prevent hidden/env-only secrets from leaking into `inputSchema` or being overwritten by agents | `mcp_secrets_policy.py`, `mcp_server_impl.py`, `mcp_worker_process.py` |
| MCP Standalone Response & Log Sanitization | `McpResponseSanitizer` redacts response payloads and `post_script` logs on `MCPServerImpl`; `hidden_keys` passed to execution (`mcp_server_impl.py:341`) | `mcp_response_sanitizer.py`, `mcp_server_impl.py` |
| MCP Activity Log Count-Only Recording | `McpActivityEntry` logs argument counts without keys or values | `mcp_activity_log.py`, `mcp_server_impl.py` |
| Bind Defaults & Starlette `debug=False` | `mcp_host` and `metrics_host` default to `"127.0.0.1"` with non-loopback `WARNING` logs; Starlette MCP app uses `debug=False` | `models/settings.py`, `bind_address_validation.py`, `mcp_server_impl.py` |
| Per-Collection MCP Isolation | `MCPServerRegistry` and `DaemonRuntime` isolate endpoints per collection and gate lifecycle via per-server `McpServerConfiguration.enabled` (`Environment.enable_mcp` is legacy single-server only per `mcp_controls_presenter.py:167-172`; `daemon_config.py` only resolves/validates CLI/env directories) | `mcp_server_registry.py`, `qt/daemon_runtime.py`, `models/settings.py` |
| Outbound HTTP/WebSocket TLS Defaults | Zero `verify=False` calls in `pypost/`; `WebSocketSecurityPolicy` enforces WSS TLS checks unless explicitly disabled per connection | `http_client.py`, `websocket_security_policy.py`, `qt/websocket_transport.py` |
| Agent UI Attach Action Gate | `AgentUiActionsMcpServer` (`pypost/agent/ui_actions_mcp.py:211`) restricts UI automation to allowlisted actions with secret-free payload serialization | `agent/ui_actions_mcp.py` |
| Import YAML/JSON Safety | `collection_import_decode.py` uses iterative bounded JSON scanning and `yaml.SafeLoader` without arbitrary object instantiation | `collection_import_decode.py`, `collection_import.py` |
| Environment Export Secrets Warning | `EnvironmentListWidget.export_environments()` calls `export_includes_hidden()` and displays mandatory confirmation (`confirm_export_includes_secrets()`) before writing environments with `hidden_keys` | `ui/widgets/environments/environment_list_widget.py`, `ui/collection_item_dialogs.py`, `environment_export.py` |
| Hidden-Flag Toggle Log Policy | `HiddenToggleLogPolicy` suppresses variable key names (`********`) unless `AppSettings.log_hidden_key_names` is enabled | `hidden_toggle_log_policy.py` |
| SSE Probe Truncation & No Body History | `HistoryEntry` omits response bodies; SSE probes truncate summaries | `http_client.py`, `models/models.py` |
| Single History Write Path | Only `RequestService` writes `HistoryManager.append` through `SensitiveDataMaskingPolicy` | `request_service.py`, `history_manager.py` |
| Collection Variable Secret Propagation | `import_collection_variables_to_environment` propagates `CollectionVariable.secret` into `Environment.hidden_keys` and discards imported secret keys from `Environment.mcp_overridable_keys` (`collection_variable_import.py:166-177`) | `collection_variable_import.py` |
| MCP Process-Mode Worker & IPC Isolation | `McpProcessSupervisor` uses `multiprocessing.get_context("spawn")` over duplex `Pipe` with strict `MSG_V = 1` validation (`validate_message_version`); `os.environ` and `TemplateService` are omitted from IPC payloads (`spawn` inherits OS env rather than serializing it over IPC), `UPDATE_VARIABLES`/`ACTIVITY_RECORDED` logs record counts only, `DEBUG_ABORT`/`DEBUG_HANG` require `PYPOST_MCP_ALLOW_DEBUG_IPC=1`, and `stop_worker` escalates `STOP` -> `SIGTERM` -> `SIGKILL` | `mcp_process_supervisor.py`, `mcp_worker_process.py`, `mcp_worker_ipc.py` |

---

## 4. Prioritized Security Findings

### P0 — Critical

#### `F-P0-001` — Unsandboxed Jinja2 `Environment()` with `{% ... %}` SSTI Bypass, `env()` OS Env Read, and Unconsented Imported `post_script` `exec()`

- **Severity:** `P0` (Critical — arbitrary Python code execution & `os.environ` secret exfiltration upon rendering untrusted templates or executing untrusted imported/cloned collections; **no live secrets in git**)
- **Category / CWE:** CWE-1336 (Improper Neutralization of Special Elements Used in a Template Engine) / CWE-94 (Improper Control of Generation of Code)
- **Verified Evidence:**
  - `pypost/core/template_service.py:38`: instantiates unsandboxed `self.env = Environment()` instead of `jinja2.sandbox.SandboxedEnvironment`.
  - `pypost/core/template_service.py:91-97` & `pypost/core/template_expression_tokenizer.py:24`: `lex_template_expressions(content)` tokenizes only `{{ ... }}` expressions; `_validate_template_expressions` skips Jinja2 statement blocks (`{% ... %}`) and returns `ValidationResult.valid()`.
  - **Read-only PoC verification:** `.venv/bin/python -c` executing `TemplateService().render_string("{% print(().__class__.__base__.__subclasses__()|length > 0) %}", {})` executed Python class introspection and returned `'True'`.
  - `pypost/core/function_registry.py:48-54`: `_env(name)` reads arbitrary OS environment variables via `os.environ.get(key_name, "")` (including `PYPOST_ENV_ENCRYPTION_KEY`, `VAULT_TOKEN`, etc.).
  - `pypost/core/script_executor.py:92`: executes `request.post_script` via unrestricted `exec(script, {}, local_scope)` with default `__builtins__`, while `pypost/core/collection_import.py` imports JSON/YAML collections (and Git libraries clone remote collections) without stripping `post_script` or prompting for trust consent.
- **Impact:** Any untrusted imported collection, cloned Git library manifest collection, or attacker-controlled template value rendered by `TemplateService` or executed via `RequestService` achieves arbitrary Python execution under the user/daemon OS account and can exfiltrate master encryption keys or process environment secrets.
- **Affected Surfaces:** `TemplateService`, `FunctionRegistry`, `ScriptExecutor`, `collection_import.py`, Git-cloned library collections, MCP execution on untrusted collections.
- **Remediation Direction:** Enforce sandboxed template evaluation blocking Jinja2 `{% ... %}` statement/attribute traversal and unsafe dunder access; restrict `env()` variable lookup to an explicit allowlist rather than raw process `os.environ`; establish an explicit workspace/collection trust boundary before allowing imported or remote `post_script` execution.

---

### P1 — High

#### `F-P1-001` — Shell Command Injection via Unquoted `key_path` in `GIT_SSH_COMMAND` and Missing `--` Option Separator in `GitService`

- **Severity:** `P1` (High — local shell command injection / Git option injection)
- **Category / CWE:** CWE-78 (OS Command Injection) / CWE-88 (Argument Injection)
- **Verified Evidence:**
  - `pypost/core/git_auth.py:102-104, 136-137`: resolves `key_path = Path(config.key_path).expanduser().resolve()`, inserts unquoted `f"-i {key_path}"` into `ssh_opts`, and builds `ssh_command = f"ssh {' '.join(ssh_opts)}"` assigned to `env["GIT_SSH_COMMAND"]`. Because Git executes `GIT_SSH_COMMAND` through `/bin/sh -c`, whitespace or shell metacharacters in `key_path` execute arbitrary shell commands.
  - `pypost/core/git_service.py:456`: invokes `args = ["clone", url, str(dest_dir)]` (and sibling `fetch`/`pull`/`checkout`/`push` invocations) without `--` end-of-options separation before untrusted/user-supplied `url` or branch names (allowing `--upload-pack=...`-style Git option injection if leading hyphens pass validation).
- **Impact:** Crafted SSH key paths or remote URLs/refs beginning with `-` can trigger arbitrary command execution during Git library sync operations.
- **Affected Surfaces:** `GitAuthEnvironmentManager`, `GitService` (`subprocess.Popen` wrapper).
- **Remediation Direction:** Shell-quote all paths/tokens interpolated into `GIT_SSH_COMMAND` (or pass non-shell argument vectors where supported) and enforce strict URL scheme/ref validation alongside `--` end-of-options separators before positional Git arguments.

#### `F-P1-002` — Path Traversal (`../`) in Untrusted Library Manifest `collections` Paths and `LocalOverlayManager` `library_id`

- **Severity:** `P1` (High — arbitrary relative file read/write traversal from remote/untrusted library manifests)
- **Category / CWE:** CWE-22 (Path Traversal)
- **Verified Evidence:**
  - `pypost/core/library_manifest.py:407-410`: computes `target_path = root_dir / rel_path` from manifest-declared `collections` entries without resolving and verifying containment via `is_relative_to(root_dir.resolve())`. The same uncontained path-join pattern appears in `pypost/core/library_manager_service.py:163` and `pypost/core/library_runtime_resolver.py:110`.
  - `pypost/core/local_overlay_manager.py:46-48`: `def _library_dir(self, library_id: str) -> Path: return self.base_dir / library_id` performs no traversal/separator validation, while `pypost/core/library_manager_service.py:331` assigns `stable_id = manifest.id` directly from the repository manifest.
- **Impact:** A malicious Git library manifest containing `../` in `collections` paths or `manifest.id` can escape the cloned repository directory when loading collection JSON files or escape the local overlay directory when writing overlay metadata/secrets.
- **Affected Surfaces:** `LibraryManifest` loader, `LibraryManagerService`, `LibraryRuntimeResolver`, `LocalOverlayManager`.
- **Remediation Direction:** Canonicalize manifest relative paths and verify strict containment within the trusted root directory (`resolve()` + `is_relative_to()`), and reject or sanitize `manifest.id` values containing path separators, `.` / `..`, or non-identifier characters before constructing overlay directories.

#### `F-P1-003` — Desktop `AgentUiAttachHost` `AF_UNIX` Socket Lacks `0o600` Permissions, `SO_PEERCRED` UID Verification, and Bounded Line Reads

- **Severity:** `P1` (High — local privilege/IPC boundary gap on shared hosts, auto-started at GUI launch)
- **Category / CWE:** CWE-732 (Incorrect Permission Assignment) / CWE-306 (Missing Authentication) / CWE-400 (Uncontrolled Resource Consumption)
- **Verified Evidence:**
  - `pypost/main.py:166-172`: unconditionally starts `AgentUiAttachHost(composed.window).start()` during desktop startup without an opt-in gate.
  - `pypost/agent/attach_ipc.py:44-47`: falls back to `Path(tempfile.gettempdir()) / f"pypost-agent-ui-attach-{os.getuid()}.sock"` (`/tmp/...`) whenever `XDG_RUNTIME_DIR` is unset.
  - `pypost/agent/attach_ipc.py:278-280`: creates and binds `AF_UNIX` socket (`server.bind(self._endpoint); server.listen(5)`) without restricting socket file mode (`0o600`) and without checking `SO_PEERCRED` peer UID on `accept()`.
  - `pypost/agent/attach_ipc.py:50-59`: `_recv_line` reads 1 byte at a time in an unbounded `while True:` loop until `\n`.
- **Impact:** On multi-user systems (particularly without `XDG_RUNTIME_DIR` or with permissive umask), local processes could connect to the attach socket, trigger GUI inspection/automation actions, or exhaust memory via unbounded newline-less frames.
- **Affected Surfaces:** Desktop `main.py` bootstrap, `AgentUiAttachHost`, `attach_ipc.py`.
- **Remediation Direction:** Restrict socket creation directory and socket file permissions to owner-only (`0o700` / `0o600`), authenticate connecting local peers via OS peer credentials (`SO_PEERCRED` UID match), bound maximum line/frame sizes in `_recv_line`, and gate desktop attach listener startup behind explicit configuration.

#### `F-P1-004` — `HTTPClient._error_log_url` Omits `hidden_keys` Redaction and Embeds Raw `str(exc)` URLs

- **Severity:** `P1` (High — partial remediation of `PYPOST-685` `E-003` / `PYPOST-709`; hidden secret values still leak into `ERROR` logs and `ExecutionError`)
- **Category / CWE:** CWE-532 (Insertion of Sensitive Information into Log File) / CWE-209 (Error Message Exposure)
- **Verified Evidence:**
  - `pypost/core/http_client.py:114-117`: `_error_log_url` invokes `sanitize_text(url, env_vars=env_vars)` **without** passing `hidden_keys`, so `sensitive_text_sanitizer._redact_hidden_values` (`hidden = hidden_keys or ()`) performs zero value redaction. Secrets in URL path segments (`/v1/{{API_SECRET}}/items`), non-heuristic query parameter names (`?custom={{API_SECRET}}`), or userinfo (`user:pass@`) leak verbatim.
  - `pypost/core/http_client.py:288, 294-295, 306, 312-313, 324, 332`: logs `_error_log_url(...)` at `ERROR`, sets `ExecutionError.message`, and passes unsanitized `detail=str(exc)` (where `requests` exception messages often embed full request URLs).
  - `pypost/ui/presenters/tabs_presenter_worker.py:147-152`: logs raw `error.message` and `error.detail`.
- **Impact:** Hidden environment credentials embedded in request URLs leak into application `ERROR` logs, UI error banners, and diagnostic worker logs whenever HTTP requests time out or fail transport calls.
- **Affected Surfaces:** `HTTPClient.send_request`, `ExecutionError` propagation, `TabsPresenter` worker error logging.
- **Remediation Direction:** Propagate `hidden_keys` into `HTTPClient` error sanitization and apply URL/text sanitization uniformly to both logged URLs and exception `detail` strings before logging or returning `ExecutionError`.

#### `F-P1-005` — `SensitiveDataMaskingPolicy.build_history_safe_fields` Skips Header-Name Redaction Whenever `hidden_keys` Is Non-Empty

- **Severity:** `P1` (High — security regression/gap vs `PYPOST-685` `E-001` / `PYPOST-706`)
- **Category / CWE:** CWE-312 (Cleartext Storage of Sensitive Information)
- **Verified Evidence:**
  - `pypost/core/sensitive_data_masking_policy.py:71-79`: when `hidden` (`hidden_keys`) is non-empty, `safe_headers` iterates header items calling `sanitize_text(value, env_vars=..., hidden_keys=...)` per value rather than calling `sanitize_headers(rendered.headers, ...)`.
  - Consequently, heuristic `_SENSITIVE_HEADER_NAMES` redaction (`Authorization`, `X-Api-Key`, `Cookie`, etc.) is bypassed for hardcoded or non-hidden header credentials whenever the active environment contains *any* unrelated `hidden_key`.
- **Impact:** Adding a single hidden variable in an environment unintentionally disables automatic redaction of hardcoded `Authorization` or API-key headers in `history.json` (`PYPOST-706` protection works only when `hidden_keys` is empty).
- **Affected Surfaces:** `SensitiveDataMaskingPolicy`, `RequestService` history persistence (`history.json`), `CurlGenerator.generate_from_history`.
- **Remediation Direction:** Apply both sensitive header-name redaction and `hidden_keys`/text sanitization consistently across request headers regardless of whether `hidden_keys` is empty or non-empty.

#### `F-P1-006` — `MCPProxyServerImpl` Forwards Upstream Payloads Unsanitized, Leaks Raw Exceptions, and Omits `extra_secrets` in Activity Headers

- **Severity:** `P1` (High — equivalent to `PYPOST-685` `M-002` / `P-001` on the proxy surface introduced after `PYPOST-685`)
- **Category / CWE:** CWE-200 (Exposure of Sensitive Information to an Unauthorized Actor)
- **Verified Evidence:**
  - `pypost/core/mcp_proxy_server_impl.py:399-440`: `call_tool`, `get_prompt`, and `read_resource` return upstream MCP server responses verbatim without routing through `McpResponseSanitizer`, `hidden_keys`, or `extra_secrets` redaction.
  - `pypost/core/mcp_proxy_server_impl.py:245, 251`: embeds raw `exc` into raised `TimeoutError` / `httpx.ConnectError`.
  - `pypost/core/mcp_proxy_server_impl.py:311`: `_record_proxy_activity` calls `sanitize_proxy_headers` without passing `extra_secrets`.
- **Impact:** Downstream MCP agents invoking tools/prompts/resources via PyPost's MCP proxy receive unredacted upstream tokens, credentials, and PII, contradicting the `McpResponseSanitizer` control enforced on standalone `MCPServerImpl`.
- **Affected Surfaces:** `MCPProxyServerImpl`, MCP proxy activity records.
- **Remediation Direction:** Enforce response payload, exception detail, and activity header sanitization (incorporating environment `hidden_keys` and configured `extra_secrets`) consistently on all `MCPProxyServerImpl` dispatch and error paths.

#### `F-P1-007` — Local Overlay Secret Encryption Unwired in Production (`secrets_codec=None`) with Silent Plaintext Fallback

- **Severity:** `P1` (High — documented at-rest secret encryption is inactive in runtime wiring)
- **Category / CWE:** CWE-311 (Missing Encryption of Sensitive Data) / CWE-636 (Not Failing Securely)
- **Verified Evidence:**
  - `pypost/core/library_manager_service.py:50` & `pypost/ui/presenters/library_presenter.py:221`: instantiate `LocalOverlayManager()` with default `secrets_codec=None`.
  - `pypost/core/local_overlay_manager.py:156-163`: `except Exception` falls back silently to storing plaintext `encrypted_secrets[key] = val` on disk.
  - Contrasts directly with `doc/dev/library_manifest_and_overlay.md:278-282`, which specifies at-rest encryption for local overlay secrets.
- **Impact:** Library overlay secrets marked sensitive are persisted in cleartext on disk even when the operator has configured environment encryption at rest.
- **Affected Surfaces:** `LocalOverlayManager`, `LibraryManagerService`, `LibraryPresenter`, local overlay JSON files.
- **Remediation Direction:** Wire the active encryption codec into all production `LocalOverlayManager` instantiations and fail closed (or require explicit user acknowledgment) instead of silently persisting plaintext secrets on encryption failure.

---

### P2 — Medium

#### `F-P2-001` — Unauthenticated Local MCP HTTP/SSE Endpoints and Prometheus `/metrics` Surface (`PYPOST-685` `T-004` / `M-007`)

- **Severity:** `P2` (Medium — unchanged baseline risk `T-004` / `M-007`; mitigated by `127.0.0.1` defaults)
- **Category / CWE:** CWE-306 (Missing Authentication for Critical Function)
- **Verified Evidence:**
  - `pypost/core/mcp_streamable_http.py`, `pypost/core/mcp_legacy_sse.py`, `pypost/core/mcp_server_registry.py`, `pypost/core/metrics_server.py`: neither collection MCP, proxy MCP, nor metrics HTTP/SSE transports implement bearer-token or client authentication middleware.
  - Any local user/process (or browser/SSRF pivot able to hit `127.0.0.1:<port>`, or remote host if user binds `0.0.0.0`) can invoke `expose_as_mcp` tools using merged active environment secrets or scrape `/metrics`.
- **Impact:** Local privilege/cross-origin exposure on single-host endpoints and full tool invocation with operator credentials whenever `enable_mcp` or daemon mode is active.
- **Affected Surfaces:** `MCPServerImpl`, `MCPProxyServerImpl`, `MetricsServer`, headless `daemon.py`.
- **Remediation Direction:** Support optional/recommended local bearer-token or Origin/Host validation on MCP and metrics HTTP listeners, particularly when non-loopback bind addresses are configured.

#### `F-P2-002` — `VariableHoverResolver` Exposes `hidden_keys` Values in GUI Tooltips via Nested References and Function Expressions

- **Severity:** `P2` (Medium — screen-sharing / UI masking bypass)
- **Category / CWE:** CWE-200 (Exposure of Sensitive Information)
- **Verified Evidence:**
  - `pypost/ui/widgets/mixins.py:143-150`: `_resolve_plain_reference_chain` renders non-plain values containing `{{` through `render_string(raw, variables)` without masking `hidden_keys`.
  - `pypost/ui/widgets/mixins.py:187-190, 212-217`: `_resolve_expression_token` evaluates function expressions (e.g., `{{base64(HIDDEN_KEY)}}` or transformed hidden references) in hover tooltips without checking or masking `hidden_keys` inputs.
- **Impact:** Hovering over derived variables or function expressions in the GUI reveals hidden secret values or trivially encoded forms during screen sharing.
- **Affected Surfaces:** `VariableHoverResolver` (`pypost/ui/widgets/mixins.py`), variable-aware GUI inputs.
- **Remediation Direction:** Redact or substitute `HIDDEN_MASK` for all `hidden_keys` before evaluating nested reference chains or function expressions for hover tooltip previews.

#### `F-P2-003` — `GitAuthEnvironmentManager` Inherits Full Parent `os.environ`, Permits `StrictHostKeyChecking=no`, and `GitService` Logs Raw Args/Output

- **Severity:** `P2` (Medium — secret inheritance to child `git`/`ssh` & log leakage)
- **Category / CWE:** CWE-200 / CWE-295 / CWE-532
- **Verified Evidence:**
  - `pypost/core/git_auth.py:46`: initializes `env = dict(os.environ)`, passing PyPost process secrets (`PYPOST_ENV_ENCRYPTION_KEY`, `VAULT_TOKEN`, etc.) to child `git`, `ssh`, and `GIT_ASKPASS` helper processes.
  - `pypost/core/git_auth.py:97-100`: `strict_host_checking=False` appends `-o StrictHostKeyChecking=no`, disabling SSH host-key verification and enabling MitM credential capture.
  - `pypost/core/git_auth.py:136`: omits `-F /dev/null` documented in `doc/dev/git_library_service.md:202`.
  - `pypost/core/git_service.py:273, 489-499, 551-561, 637-647, 923-934, 1077-1083`: timeout `GitDiagnosticError` formats `' '.join(args)` (including raw remote `url` on `clone`), and handlers log/attach raw `stderr`/`stdout`.
- **Impact:** Child Git processes inherit master encryption keys; disabled host-key checking weakens SSH MitM protection; raw URLs/credentials or helper diagnostics may surface in `GitDiagnosticError` and logs.
- **Affected Surfaces:** `GitAuthEnvironmentManager`, `GitService`, `GitLibraryConfig`.
- **Remediation Direction:** Construct a minimal child environment allowlist for `git` subprocesses, scrub credentials/URLs from `GitDiagnosticError` and command logs, align SSH isolation flags (`-F /dev/null`), and restrict/warn prominently on disabling `StrictHostKeyChecking`.

#### `F-P2-004` — `Settings` Webhook Encryption Plaintext Fallback & Plaintext Persistence of `McpServerConfiguration.headers` and `McpClientConnection` Credentials

- **Severity:** `P2` (Medium — partial remediation of `PYPOST-685` `S-003` / `PYPOST-708`, plus newly added plaintext MCP secret fields)
- **Category / CWE:** CWE-312 (Cleartext Storage of Sensitive Information)
- **Verified Evidence:**
  - `pypost/core/settings_secrets.py:26-33, 41-49`: catches `EnvironmentEncryptionError`, logs a warning, and stores `data[_PLAINTEXT_WEBHOOK_AUTH_KEY] = auth` in plaintext `settings.json` whenever the configured key source (default `"environment"` without `PYPOST_ENV_ENCRYPTION_KEY`) cannot resolve a key.
  - `pypost/models/settings.py:86`: `McpServerConfiguration.headers` (`dict[str, str]`, often containing proxy `Authorization` tokens) is saved in plaintext in `settings.json`.
  - `pypost/models/mcp_client.py:42-45`: `McpClientConnection.headers` (plus `url`, `command`, `args`, `env`) persists in plaintext inside collection JSON files.
- **Impact:** Operators with proxy auth headers, MCP client headers, or webhook auth tokens without a pre-populated key store secrets in cleartext config/collection files.
- **Affected Surfaces:** `settings_secrets.py`, `AppSettings`, `McpServerConfiguration`, `McpClientConnection`.
- **Remediation Direction:** Support secret-reference / encryption protection for `McpServerConfiguration.headers` and `McpClientConnection` credentials, and avoid silent plaintext downgrade when encryption key resolution fails on save.

#### `F-P2-005` — `CurlGenerator.generate` and `MCPClientService` Log Resolved URLs (and Raw Exceptions / Worker Script Lines)

- **Severity:** `P2` (Medium — sensitive query/path/credential data in `DEBUG`/`ERROR` logs)
- **Category / CWE:** CWE-532 (Insertion of Sensitive Information into Log File)
- **Verified Evidence:**
  - `pypost/core/curl_generator.py:64`: executes `logger.debug("Generating cURL for %s %s", method, final_url)` after variable interpolation.
  - `pypost/core/mcp_client_service.py:48-53, 63-128, 132`: logs raw connection `url` at `DEBUG`/`ERROR` and embeds raw `str(exc)` in `ExecutionError`.
  - `pypost/ui/presenters/tabs_presenter_worker.py:163-165`: logs `script_output` `line=%s` unredacted at `DEBUG`.
- **Impact:** Enabling `DEBUG` logging (or hitting `MCPClientService` connection errors) writes resolved API tokens from URLs or post-script output into log sinks.
- **Affected Surfaces:** `CurlGenerator`, `MCPClientService`, `TabsPresenter` worker log bridge.
- **Remediation Direction:** Sanitize URLs, exception messages, and script output lines using the shared `hidden_keys` + sensitive-text sanitizer before emitting logs or `ExecutionError` payloads.

#### `F-P2-006` — Standalone MCP Error Leak and WebSocket MCP Schema / Override / Hidden-Response-Fields Gaps

- **Severity:** `P2` (Medium — MCP boundary gaps in error path and WebSocket MCP tool exposure)
- **Category / CWE:** CWE-200 / CWE-209
- **Verified Evidence:**
  - `pypost/core/mcp_server_impl.py:240`: `except Exception as e: output_text = f"Error executing request: {str(e)}"` returns raw unsanitized exception strings to MCP clients.
  - `pypost/core/websocket_mcp_tools.py:84-97`: `build_websocket_mcp_tool_schema` strips `hidden_keys` only (not non-hidden env variable names declared in `mcp_params` as `McpSecretsPolicy.filter_agent_param_specs` does for HTTP tools), and `execute_websocket_probe` does not apply `validate_environment_overrides` or `hidden_response_fields` masking.
- **Impact:** Agents invoking WebSocket MCP tools or triggering HTTP tool exceptions can bypass standard MCP parameter-override/response-masking contracts or observe raw error details containing secrets.
- **Affected Surfaces:** `MCPServerImpl` error handler, `websocket_mcp_tools.py`, `websocket_probe.py`.
- **Remediation Direction:** Sanitize standalone MCP tool exception messages through `McpResponseSanitizer`, and bring WebSocket MCP tool schemas, override checks, and probe responses to parity with `McpSecretsPolicy` and `hidden_response_fields`.

#### `F-P2-007` — GUI `ResponseView` Drops `hidden_response_fields` Masking Above 102,400 Characters, on Formatter Fallback, and on Non-JSON Payloads

- **Severity:** `P2` (Medium — incomplete UI masking on large or non-JSON responses)
- **Category / CWE:** CWE-200 (Exposure of Sensitive Information)
- **Verified Evidence:**
  - `pypost/ui/widgets/response_view.py:405-419, 461-463, 474-477, 521`: responses exceeding `LARGE_DOC_CHAR_THRESHOLD` (102,400 chars), formatting fallback paths, and non-JSON payloads bypass structured response masking and render raw `body_str` in the GUI response pane even when `hidden_response_fields` are configured.
- **Impact:** Operators relying on `hidden_response_fields` to hide tokens during screen sharing silently see unmasked secrets whenever an API returns >100 KB or non-JSON content.
- **Affected Surfaces:** `ResponseView`, `ResponseMaskController`.
- **Remediation Direction:** Preserve masking (or display an explicit masked/redacted placeholder instead of raw body text) whenever `hidden_response_fields` is active and payload size/formatting prevents safe field-level masking.

#### `F-P2-008` — Core Storage Files (`environments.json`, `settings.json`, `history.json`, Backups) Lack Explicit `0o600`/`0o700` POSIX Permissions

- **Severity:** `P2` (Medium — multi-user local file exposure under typical `0022` umask)
- **Category / CWE:** CWE-732 (Incorrect Permission Assignment for Critical Resource)
- **Verified Evidence:**
  - While `LocalOverlayManager` (`0o600`/`0o700`), `git_auth.py` (`0o700`), and `pypost/ui/mcp_persistence_transaction.py:565-582` (`0o600`/`0o700`) harden file permissions explicitly, `pypost/core/storage.py`, `pypost/core/config_manager.py`, `pypost/core/history_manager.py`, and `pypost/core/library_connection_store.py` write `environments.json`, `environments.backup.*`, `settings.json`, `history.json`, and `library_connections.json` under the default process umask (`0o644` / `0o755`).
- **Impact:** On shared multi-user Linux/macOS hosts, other local users can read non-hidden environment credentials, plaintext collection templates, `history.json`, and `settings.json`.
- **Affected Surfaces:** `StorageManager`, `ConfigManager`, `HistoryManager`, `LibraryConnectionStore`.
- **Remediation Direction:** Apply owner-only POSIX file/directory permissions (`0o600` files, `0o700` data/config directories) uniformly across all state, backup, history, and configuration persistence writers.

---

### P3 — Low / Defense-in-Depth

#### `F-P3-001` — Documentation-to-Runtime Drift Across `doc/dev/` Security Specifications

- **Severity:** `P3` (Low — documentation inaccuracy masking actual runtime posture)
- **Category / CWE:** Security Governance / Documentation Drift
- **Verified Evidence:**
  - `doc/dev/git_library_service.md:202` documents `-F /dev/null` isolation on `GIT_SSH_COMMAND`, which is absent in `pypost/core/git_auth.py:136`.
  - `doc/dev/library_manifest_and_overlay.md:278-282` documents at-rest overlay encryption, whereas production callers instantiate `LocalOverlayManager(secrets_codec=None)` (`F-P1-007`).
  - `doc/dev/mcp_proxy.md` / `doc/dev/mcp_trust_model.md` do not reflect the proxy/WebSocket sanitization gap (`F-P1-006`, `F-P2-006`).
- **Impact:** Operators and reviewers rely on inaccurate assumptions regarding SSH isolation, overlay at-rest encryption, and proxy response redaction.
- **Remediation Direction:** Reconcile `doc/dev/` security specs with actual runtime behavior or remediate the underlying runtime gaps.

#### `F-P3-002` — Dormant Stdio Command Fields (`command`, `args`, `env`) in `McpClientConnection` Model Without Execution Guardrails

- **Severity:** `P3` (Low — latent schema surface; currently unexecuted)
- **Category / CWE:** CWE-78 (Latent Attack Surface)
- **Verified Evidence:**
  - `pypost/models/mcp_client.py:42-45`: `McpClientConnection` defines and persists `command`, `args`, and `env` alongside `url` and `headers`. Source scan across `pypost/` confirmed `mcp_client_service.py` executes HTTP/SSE/StreamableHTTP transports only and does not currently spawn `.command`.
- **Impact:** Importing untrusted collections silently stores arbitrary OS command specifications that could become dangerous if future stdio MCP client execution is wired without trust gating.
- **Remediation Direction:** Either strip/quarantine dormant stdio fields or require an explicit trust/approval contract before any future stdio transport consumes persisted `McpClientConnection.command` values.

#### `F-P3-003` — `RequestService` Exhaustion Alert and `MetricsRegistry` `/metrics` `endpoint` Label Expose Raw Template `request.url`

- **Severity:** `P3` (Low — defense-in-depth; safe for parameterized URLs, leaks only if hardcoded)
- **Category / CWE:** CWE-532 / CWE-200
- **Verified Evidence:**
  - `pypost/core/request_service.py:350` and `pypost/core/metrics_registry.py:330-335, 702-703`: pass unrendered `request.url` to `AlertPayload.endpoint` and `track_request_retry_exhaustion(request.url)`.
- **Impact:** Matches `PYPOST-685` `E-005` design (template-only, not resolved values), but any userinfo/query secret hardcoded directly into a request template URL appears in alerts and unauthenticated `/metrics` Prometheus labels.
- **Remediation Direction:** Strip URL query parameters and userinfo before populating metric `endpoint` labels and alert summaries.

---

## 5. `PYPOST-685` Delta Reconciliation Matrix

Every finding ID from [PYPOST-685/30-audit-report.md](../PYPOST-685/30-audit-report.md) is reconciled below using the six-state taxonomy from [20-architecture.md](20-architecture.md):

| Baseline ID | Baseline Finding (2026-06-12) | Jira Ref | PYPOST-1614 Status | Observed Current State & Cross-Ref |
| --- | --- | --- | --- | --- |
| `S-001` | Hidden-var encryption at rest works as documented | — | **Remediated & Holding** | `EnvironmentSecretsCodec` + `EnvironmentVariablesAdapter` holding |
| `S-002` | Non-hidden env values plaintext on disk | PYPOST-707 | **Unchanged / Still Open** | Intended scope per `environment_encryption_at_rest.md` |
| `S-003` | Settings webhook auth header plaintext | PYPOST-708 | **Partially Remediated** | `settings_secrets.py` encrypts when key available; plaintext fallback (`F-P2-004`) |
| `S-004` | Hidden-variable UI masking aligned | — | **Regressed** | Was `PASS` in `PYPOST-685`; env table holds, but `VariableHoverResolver` is now bypassed on indirect/function expressions (`F-P2-002`) |
| `S-005` | Collections persisted as plaintext JSON | PYPOST-713 | **Unchanged / Still Open** | Plaintext JSON by design; documented in `doc/dev/security_audit.md` |
| `E-001` | History masking limited to `hidden_keys` | PYPOST-706 | **Partially Remediated** | Heuristics added, but `build_history_safe_fields` skips `sanitize_headers` when `hidden_keys` non-empty (`F-P1-005`) |
| `E-002` | Single history write path with masking hook | — | **Remediated & Holding** | Sole `HistoryManager.append` path via `RequestService` |
| `E-003` | `HTTPClient` error logs emit resolved URLs | PYPOST-709 | **Partially Remediated** | `_error_log_url` added, but omits `hidden_keys` & raw `str(exc)` (`F-P1-004`) |
| `E-004` | History observability logs masked URL at DEBUG | — | **Remediated & Holding** | `RequestService` logs post-masking URL (`F-P1-005` caveat applies on headers) |
| `E-005` | Retry/alert paths use template URL | — | **Remediated & Holding** | Template URL preserved (`F-P3-003` notes hardcoded URL query risk) |
| `E-006` | Hidden toggle log policy aligned | — | **Remediated & Holding** | `HiddenToggleLogPolicy` enforced |
| `E-007` | Copy cURL behavior matches documented intent | — | **Remediated & Holding** | Active vs history split intact (`F-P2-005` notes DEBUG log of `final_url`) |
| `E-008` | Response bodies not persisted in history | — | **Remediated & Holding** | `HistoryEntry` excludes response bodies |
| `M-001` | `list_tools` schema filtering aligned | — | **Remediated & Holding** | `McpSecretsPolicy` filters HTTP schemas (`F-P2-006` tracks WebSocket sibling gap) |
| `M-002` | Full upstream response body returned to MCP agents | PYPOST-703 | **Partially Remediated** | Fixed on `MCPServerImpl` (`McpResponseSanitizer`), missing on `MCPProxyServerImpl` (`F-P1-006`) |
| `M-003` | Post-script logs exposed to MCP agents | PYPOST-710 | **Remediated & Holding** | `McpResponseSanitizer.sanitize_logs` enforced on `MCPServerImpl` |
| `M-004` | MCP activity log excludes argument values | — | **Remediated & Holding** | Stores `mcp_arg_count` only |
| `M-005` | MCP execution omits `hidden_keys` (latent) | PYPOST-714 | **Remediated & Holding** | `mcp_server_impl.py:341` now passes `hidden_keys` |
| `M-006` | Tool descriptions operator static text | — | **Remediated & Holding** | Static text contract preserved |
| `M-007` | Metrics MCP surface unauthenticated | PYPOST-712 | **Unchanged / Still Open** | Still unauthenticated (`F-P2-001`) |
| `T-001` | Outbound HTTP uses requests TLS defaults | — | **Remediated & Holding** | Zero `verify=False` across `pypost/` |
| `T-002` | Metrics server defaults to `0.0.0.0` | PYPOST-704 | **Remediated & Holding** | `metrics_host` defaults to `"127.0.0.1"` + non-loopback `WARNING` |
| `T-003` | Collection MCP defaults to localhost | — | **Remediated & Holding** | Loopback default intact (`bind_address_validation.py`) |
| `T-004` | Inbound MCP has no authentication | PYPOST-705 | **Unchanged / Still Open** | No auth middleware on HTTP/SSE MCP transports (`F-P2-001`) |
| `T-005` | Starlette `debug=True` on MCP app | PYPOST-715 | **Remediated & Holding** | `debug=False` enforced (`mcp_server_impl.py`) |
| `C-001` | MCP tools span all loaded collections | PYPOST-711 | **Remediated & Holding** | Per-collection MCP server isolation via `MCPServerRegistry` |
| `C-002` | `enable_mcp` env-level gate | — | **Superseded** | `McpServerConfiguration.enabled` replaced `Environment.enable_mcp` for `MCPServerRegistry` and `DaemonRuntime` (retained only for legacy single-server fallback/migration per `doc/dev/security_audit.md:113` & `20-architecture.md:581`) |
| `C-003` | No role-based or multi-user ACL | — | **Superseded** | Out of single-user local client scope (documented) |
| `P-001` | Third-party PII in MCP tool results | PYPOST-703 | **Partially Remediated** | Fixed on `MCPServerImpl`, open on `MCPProxyServerImpl` (`F-P1-006`) |
| `P-002` | Request-side PII in history when not hidden | PYPOST-706 | **Partially Remediated** | Heuristics added, `F-P1-005` header bypass remains |
| `P-003` | SSE probe truncates event data | — | **Remediated & Holding** | Truncated probe summaries holding |

**Net-New Findings Since `PYPOST-685`:** `F-P0-001` (`TemplateService` SSTI / `env()` / `post_script`), `F-P1-001` (`git_auth` / `git_service` command & option injection), `F-P1-002` (library manifest & overlay `../` traversal), `F-P1-003` (desktop `attach_ipc` socket permissions/UID/line read), `F-P1-006` (`MCPProxyServerImpl` sanitization), `F-P1-007` (overlay encryption unwired), `F-P2-002` (hover indirect/function secret leak), `F-P2-003` (git env inheritance & `StrictHostKeyChecking`), `F-P2-005` (`CurlGenerator`/`MCPClientService` logs), `F-P2-006` (WebSocket MCP & standalone MCP error gaps), `F-P2-007` (`ResponseView` >100 KB masking bypass), `F-P2-008` (file permissions), `F-P3-001`, `F-P3-002`.

---

## 6. Policy-to-Runtime Alignment Matrix (Phase 8)

| `doc/dev/` Policy / Spec Document | Documented Security Contract | Observed Runtime Alignment | Discrepancy / Finding |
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

---

## 7. Verification Evidence & Quality Gates

All quality gates and regression tests were executed strictly through `make` wrapped with `td-log`:

- `td-log run test --task PYPOST-1614 -- make verify-ai-tasks` -> **Exit 0** (`ai-tasks artifacts baseline OK (555 completed tasks; 2 grandfathered legacy gaps)`)
- `td-log run test --task PYPOST-1614 -- make lint` -> **Exit 0** (`Test lint OK (408 accepted legacy occurrences).`, `flake8 --jobs=1 pypost/` OK, `Markdown lint OK (17 files checked).`, `Relative link check OK (19 files checked).`)
- `td-log run test --task PYPOST-1614 -- make typecheck` -> **Exit 0** (`mypy baseline OK (175 known errors in pypost/core, pypost/models, pypost/ui)`)
- `td-log run test --task PYPOST-1614 -- make test PYTEST_ARGS="tests/test_sensitive_data_masking_policy.py tests/test_mcp_secrets_policy.py tests/test_mcp_server_impl.py tests/test_websocket_tls_policy.py tests/test_mcp_proxy_server.py tests/test_settings_encryption.py tests/test_environment_secrets_codec.py tests/test_git_library_service_repro.py tests/test_template_service.py tests/test_agent_ui_attach.py tests/test_library_overlay_encryption.py tests/test_settings_secrets.py tests/test_mcp_response_sanitizer.py tests/test_curl_generator.py tests/test_http_client.py tests/test_daemon_config.py tests/test_metrics_server_startup.py tests/test_metrics_server_unit.py tests/test_library_manifest_and_overlay_repro.py -q"` -> **Exit 0** (`Total Files: 19 | Passed: 19 | Failed: 0 | Skipped: 0`, 10.49s)
- **Read-Only Tree Integrity:** `git diff --stat pypost/ tests/ scripts/ doc/` -> **Empty** (zero non-audit changes).

---

## 8. Audit Boundaries, Non-Goals & Limitations

- **Explicit Non-Goals (per [10-requirements.md](10-requirements.md)):**
  - **No production, test, or script edits:** Modifying production code (`pypost/`), automated test suites (`tests/`), or helper scripts (`scripts/`) is strictly out of scope; all code or test remediations belong in Step 7 follow-up Jira Debt tickets.
  - **Documentation scope boundary:** Developer documentation updates are limited to refreshing `doc/dev/security_audit.md` in Step 8; broader user-guide rewrites are out of scope unless flagged as follow-up work.
  - **No implementation design prescriptions:** Findings state the observed risk, affected boundary, exposure impact, and required security outcome without prescribing low-level code refactors, module restructurings, or internal API/schema designs.
  - **No external penetration testing, third-party CVE/license supply-chain audits, or formal compliance certifications:** Dynamic exploit campaigns, third-party dependency CVE/license supply-chain audits (`make security-audit`), and formal compliance certifications (e.g., SOC 2, ISO 27001, GDPR legal assessment) are excluded.
  - **No unrelated refactoring or build changes:** Altering build tooling, dependency lockfiles, CI pipelines, or non-security architectural boundaries is excluded.
- **Methodology Boundaries:** Findings derive from static source inspection, AST/pattern scans, targeted read-only PoC evaluation (`TemplateService`), regression execution (`19` security test files), and `doc/dev/` reconciliation; live multi-user privilege exploitation and dynamic fuzzing were outside Step 4 scope.
- **Next Workflow Step:** Follow-on review (`td-review`), cleanup (`STEP 5`), observability (`STEP 6`), tech-debt ticketing (`STEP 7` `60-tech-debt.md` -> Jira follow-up issues), and `doc/dev/security_audit.md` refresh (`STEP 8`) proceed per [00-roadmap.md](00-roadmap.md).
