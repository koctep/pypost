# MCP Reverse Proxy (Developer Guide)

This document describes the design, implementation, configuration, and troubleshooting of the **Model Context Protocol (MCP) Reverse Proxy** feature in PyPost (PYPOST-1092).

See also:
- [MCP Integration (Developer Guide)](mcp_integration.md) for local MCP collection server architecture.
- [Multiple Independent MCP Servers (PYPOST-1044)](mcp_server_registry.md) for multi-server lifecycle and registry management.
- [MCP Process vs Thread Execution Mode (PYPOST-1439)](mcp_process_isolation.md) for isolated process-mode proxy workers (PYPOST-1464).
- [MCP Secrets Policy](mcp_secrets_policy.md) and [Sensitive Data Masking Policy](sensitive_data_masking_policy.md).
- [MCP Server Custom Headers Editor](mcp_server_headers_editor.md) for headers UI and variable autocomplete.
- [Inbound MCP Trust Model](mcp_trust_model.md).

---

## Overview

PyPost supports running in two distinct MCP server modes:
1. **Local Tool Server (`server_type="local"`)**: Exposes requests in a saved PyPost collection as callable MCP tools executed locally via `RequestService`.
2. **Reverse Proxy Server (`server_type="proxy"`)**: Acts as an MCP protocol reverse proxy. PyPost hosts local MCP endpoints (Streamable HTTP `/mcp` and legacy SSE `/sse`) and transparently forwards all standard MCP protocol operations (`list_tools`, `call_tool`, `list_prompts`, `get_prompt`, `list_resources`, `read_resource`, `list_resource_templates`) to a remote upstream MCP server.

### Key Capabilities
- **Protocol Bridging**: Inbound AI clients (Claude Desktop, Cursor, CLI agents) can connect over Streamable HTTP or SSE, while PyPost dispatches to the upstream server using its configured upstream transport.
- **Dynamic Header Templating**: Outgoing requests to upstream MCP servers support dynamic headers evaluated against PyPost environment variables using Jinja2 / `{{ VAR }}` placeholder syntax (e.g. `Authorization: Bearer {{ API_KEY }}`).
- **Fail-Fast Security**: If a header references an undefined environment variable, the proxy halts dispatch before sending network traffic, preventing leaking unauthenticated or placeholder-polluted requests.
- **End-to-End Secret Sanitization**: Sensitive header values (`Authorization`, `X-API-Key`, etc.) and values matching hidden environment variables are redacted in logs, telemetry, and activity viewer widgets.

---

## Architecture & Components

The MCP Proxy architecture consists of several cooperating layers bridging UI configuration, server lifecycle, header evaluation, protocol translation, and observability:

```
┌─────────────────────────────────────────────────────────────┐
│                   AI Client (Claude / Cursor)               │
└──────────────────────────────┬──────────────────────────────┘
                               │ MCP Protocol (HTTP / SSE)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                 PyPost Application Process                  │
│                                                             │
│  ┌───────────────────────┐       ┌───────────────────────┐  │
│  │   MCPServerRegistry   │──────▶│   MCPServerManager    │  │
│  └───────────────────────┘       └───────────┬───────────┘  │
│                                              │ Spawns thread│
│                                              ▼              │
│                                  ┌───────────────────────┐  │
│                                  │  MCPProxyServerImpl   │  │
│                                  └───────────┬───────────┘  │
│                                              │              │
│       ┌──────────────────────────────────────┼──────────┐   │
│       ▼                                      ▼          ▼   │
│ ┌───────────────┐                  ┌─────────────┐ ┌──────┐ │
│ │ Proxy Headers │                  │ ActivityLog │ │Metric│ │
│ │ (resolve/mask)│                  │ & Sanitizer │ │System│ │
│ └───────┬───────┘                  └─────────────┘ └──────┘ │
│         ▼                                                   │
│ ┌───────────────┐                                           │
│ │TemplateService│                                           │
│ │& Active Env   │                                           │
│ └───────────────┘                                           │
└──────────────────────────────┬──────────────────────────────┘
                               │ Outgoing MCP Transport
                               │ (Streamable HTTP or SSE)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│            Remote / Upstream MCP Server Endpoint            │
└─────────────────────────────────────────────────────────────┘
```

### Core Components

### 1. `MCPProxyServerImpl` (`pypost/core/mcp_proxy_server_impl.py`)
Encapsulates the Starlette web application and protocol forwarding logic:
- Hosts the Starlette application with routes for modern Streamable HTTP (`/mcp`) via `build_streamable_http_route` and legacy SSE (`/sse`) via `build_legacy_sse_app`.
- Registers protocol request handlers with the `mcp.server.Server` instance:
  - `list_tools()` -> connects upstream, calls `session.list_tools()`.
  - `call_tool(name, arguments)` -> connects upstream, calls `session.call_tool(name, arguments)`.
  - `list_prompts()` -> connects upstream, calls `session.list_prompts()`.
  - `get_prompt(name, arguments)` -> connects upstream, calls `session.get_prompt(name, arguments)`.
  - `list_resources()` -> connects upstream, calls `session.list_resources()`.
  - `read_resource(uri)` -> connects upstream, calls `session.read_resource(uri)`.
- Bridges dynamic environment variables via callable suppliers: `variable_supplier: Callable[[], dict[str, str]]` and `hidden_keys_supplier: Callable[[], set[str]]`.
- Manages upstream connection context managers (`_connect_upstream`) and maps transport errors into standard MCP protocol error payloads.
- Tracks operation lifecycle stage (`"initialize"` vs. `"call"`) and classifies non-cancellation failures via `classify_proxy_exception` (`pypost/core/mcp_proxy_error_classifier.py`) before recording sanitized structured error logs.
- Records structured telemetry events to `MetricsTrackerProtocol` and detailed activity records to `McpActivityLog`.

### 2. Header Resolution & Sanitization Engine (`pypost/core/mcp_proxy_headers.py`)
Provides deterministic header resolution and defense-in-depth secret masking:
- `resolve_proxy_headers(headers, env_vars, template_service)`:
  - Lexes and allow-list validates `{{ ... }}` expressions using `lex_template_expressions` and `FunctionExpressionResolver` (rejecting unclosed `{{` tokens, unknown functions, invalid arity, and disallowed arguments).
  - Verifies that every referenced PyPost variable exists in `env_vars`, recursively validates indirect `env_vars` templates (with cycle detection and `MAX_VARIABLE_RESOLUTION_DEPTH` bounds), and verifies that every direct or indirect `env(...)` OS environment variable is set and non-empty. If any variable or expression is missing, empty, cyclic, or malformed, raises `McpUnresolvedVariableError(variable_name, header_name)`.
  - Renders values using `TemplateService.render_string(..., render_path="mcp_proxy")` without mutating `headers` or `env_vars`.
- `collect_proxy_env_secrets(headers, env_vars, template_service)`:
  - Inspects templated proxy headers and collects non-empty OS environment secret values referenced directly or indirectly via `env(...)` without mutating `headers` or `env_vars`.
- `sanitize_proxy_headers(headers, env_vars, hidden_keys, extra_secrets)`:
  - Replaces sensitive header values (`Authorization`, `X-API-Key`, `Cookie`, `Proxy-Authorization`, `X-Auth-Token`) with masked tokens (e.g. `Bearer ***` or `***`).
  - Redacts occurrences of environment variables listed in `hidden_keys` and any `extra_secrets` (such as OS secrets collected by `collect_proxy_env_secrets`) using `sanitize_text` and longest-first replacement, ensuring non-standard header names never leak OS secrets.

### 3. `MCPServerManager` (`pypost/core/qt/mcp_server.py`)
Extends background worker lifecycle management to proxy servers:
- `start_proxy_server(port, host, upstream_url, upstream_transport, headers, timeout, variable_supplier, hidden_keys_supplier, activity_log, metrics, template_service)`:
  - Instantiates `MCPProxyServerImpl`.
  - Starts Uvicorn in a dedicated worker `threading.Thread` running an asyncio event loop.
  - Emits Qt signals (`status_changed`, `start_failed`) to notify the UI when the server successfully binds or fails.
- Exposes `update_proxy_environment(env_vars, hidden_keys)` to update variable snapshots live without needing a server restart.

### 4. `MCPServerRegistry` (`pypost/core/mcp_server_registry.py`)
Coordinates persistence and multi-instance orchestration:
- Checks `config.server_type`:
  - For `"local"`, validates collection existence and starts local `MCPServerImpl`.
  - For `"proxy"`, skips collection checks, binds the active environment snapshot, and starts `MCPProxyServerImpl`.
- In `refresh_environment(environment_id, env_vars, hidden_keys)`, propagates updated variables to running proxy instances using `update_proxy_environment` (thread mode) or `UPDATE_VARIABLES` IPC snapshots (process mode).
- In `reconcile_references(collection_ids, environment_ids)`, preserves proxy configurations when collections are deleted.

### 5. Process-Mode Proxy Workers (`pypost/core/mcp_server_runner.py`, `pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_worker_process.py`, PYPOST-1464, PYPOST-1563)
When `AppSettings.mcp_execution_mode == "process"`, proxy servers run inside OS-isolated child processes with full startup, `TemplateService`, and forwarding parity:
- `ProcessServerRunner.start(spec)` extracts `server_type`, `upstream_url`, `upstream_transport`, a copied `headers` mapping, and `timeout` from `spec.configuration` and forwards them to `McpProcessSupervisor.spawn_worker`.
- `McpProcessSupervisor.spawn_worker` carries those fields in the `START` IPC message alongside the initial `variables`, `hidden_keys`, and `overridable_keys` snapshots.
- On `START`, `mcp_worker_process._build_impl` (called from `_WorkerSession._handle_start`) instantiates a worker-local `TemplateService()` (emitting `mcp_worker_template_service_initialized server_type=%s` at `DEBUG` level), selects `MCPProxyServerImpl` when `server_type == "proxy"` (or `MCPServerImpl` for `"local"`), and injects `template_service=worker_template_service` alongside the child's `_SnapshotStore` variable/key suppliers.
- **Process/thread header parity**: Header templates are resolved per request inside the child process using its worker-local `TemplateService`, `_SnapshotStore`, and child `os.environ`, providing identical behavior to thread mode for static headers, plain PyPost variables (`{{ VAR }}`), indirect aliases, `env(...)` OS lookups, and nested expressions (`{{ base64(env('...')) }}`) with fail-closed `McpUnresolvedVariableError` handling.
- **IPC secret hygiene**: `TemplateService` (non-picklable Jinja2 environment and `lru_cache` closures) and `os.environ` stay strictly inside the child process (`spawn` inherits OS env without serializing it over IPC). `START` and `UPDATE_VARIABLES` IPC messages carry only raw header templates and variable/key snapshots.
- **Live variable updates**: `UPDATE_VARIABLES` updates `_SnapshotStore` in place and emits `mcp_worker_variables_updated variable_count=%d hidden_count=%d` at `DEBUG` level (integer counts only; never key names, values, or `os.environ` contents), without exposing another worker's state or logging raw upstream URLs, header values, or variable snapshots.
- See [MCP Process vs Thread Execution Mode](mcp_process_isolation.md) for full IPC and lifecycle details.

### 6. Upstream Proxy Error Classifier (`pypost/core/mcp_proxy_error_classifier.py`, PYPOST-1564, PYPOST-1565)
Provides stateless, secret-free classification and bounded cause extraction for upstream proxy failures (with zero Qt or network dependencies, ensuring thread/process parity):
- **`ProxyErrorCategory`**: Closed-set `str` enum classifying failures into `unresolved_variable`, `upstream_auth`, `upstream_server_error`, `upstream_http_error`, `timeout`, `tls_error`, `network_error`, `unsupported_capability`, `mcp_protocol`, and `unknown`.
- **`classify_proxy_exception(exc, *, operation, stage)`**: Returns a frozen `ProxyFailureClassification` containing `category`, `operation`, `stage` (`"initialize"` or `"call"`), `exception_type`, optional `http_status`/`mcp_code`, bounded `causes` (`tuple[ProxyCauseSummary, ...]`), and `truncated`. Uses `_candidate_sort_key()` for deterministic multi-status selection across `BaseExceptionGroup` trees.
- **Activity propagation**: `MCPProxyServerImpl._record_proxy_failure()` forwards `classification.http_status` through `_record_proxy_activity()` into `McpActivityEntry.http_status`, which `McpActivityDialog` renders in the `Details` column.
- **`format_proxy_causes(causes)`**: Formats `causes` into a compact single-line `causes=...` string for structured logging (`"none"` when empty).
- **`is_cancellation_exception(exc)`**: Identifies direct `asyncio.CancelledError` instances and cancellation-only `BaseExceptionGroup`s so cancellation propagates without being logged or counted as an error.

---

## Upstream Transports

PyPost supports two upstream client transports configured via `upstream_transport`:

| Transport | Value | MCP Client Implementation | Description |
|---|---|---|---|
| **Streamable HTTP** | `"streamable_http"` | `mcp.client.streamable_http.streamable_http_client` | Default & recommended for modern MCP servers. Operates over standard HTTP with optional streaming. Uses `create_mcp_http_client(headers=...)`. |
| **Server-Sent Events** | `"sse"` | `mcp.client.sse.sse_client` | Legacy HTTP+SSE transport. Sends GET to establish event stream and POST to `/messages` endpoint. Passes resolved headers and `sse_read_timeout`. |

Inbound clients connecting to PyPost can use either Streamable HTTP (`/mcp`) or SSE (`/sse`) regardless of the upstream server's transport. PyPost acts as an asynchronous transport translator.

---

## Dynamic Header Resolution

### Template Syntax
Custom headers configured on a proxy server can contain allow-listed template expressions resolved dynamically per request:
```
Authorization: Bearer {{ API_KEY }}
Authorization: Bearer {{ env('VVT_TOKEN') }}
Authorization: Bearer {{ env("VVT_TOKEN") }}
Authorization: Bearer {{  env( 'VVT_TOKEN' )  }}
X-Encoded-Token: {{ base64(env('VVT_TOKEN')) }}
X-Indirect-Key: {{ env(TOKEN_VAR_NAME) }}
X-Custom-Tenant: {{ TENANT_ID }}
```
- **Process environment variables (`env()`)**: Supports single-quoted literals (`env('VAR')`), double-quoted literals (`env("VAR")`), surrounding whitespace (`env( 'VAR' )`), nested allow-listed calls (`base64(env('VAR'))`, `md5(env('VAR'))`), and PyPost environment variable key references (`env(PYPOST_VAR)`).
- **Allow-list restriction**: Non-empty quoted string literals are permitted *only* as the single argument to `env(...)`. Empty literals (`env('')`, `env("  ")`), zero/multi-argument calls (`env()`, `env('A', 'B')`), and quoted literals passed to other functions (`urlencode('x')`, `md5('x')`) are rejected.
- **Indirect references**: A proxy header referencing a PyPost Environment variable (`Authorization: Bearer {{ VVT_AUTH }}`) whose value in `env_vars` contains `{{ env('VVT_TOKEN') }}` resolves the OS environment variable at request time without persisting the secret into PyPost configuration or environments.

### Fail-Closed Variable Semantics
Header evaluation executes *before* initiating any upstream network connection (`_resolve_headers()` runs before `_connect_upstream()`).
- `resolve_proxy_headers` raises `McpUnresolvedVariableError` and aborts dispatch if any header contains:
  - A plain PyPost placeholder (`{{ MISSING }}`) whose root key is not in `env_vars`.
  - A direct or indirect `env(...)` reference whose target OS environment variable is unset or empty (`""`).
  - An unclosed template delimiter (`{{ env('VVT_TOKEN')`), empty/missing argument (`{{ env() }}`, `{{ env('') }}`), unknown function (`{{ unknown_fn('x') }}`), or otherwise malformed/disallowed expression.
  - A cyclic or over-depth indirect PyPost Environment reference.
- `MCPProxyServerImpl` catches `McpUnresolvedVariableError`, logs a warning (`mcp_proxy_unresolved_variable`) with only the proxy, variable, and header names (never secret values), records a sanitized error entry in `McpActivityLog`, and returns an informative MCP error response:
  ```json
  {
    "error": {
      "code": -32603,
      "message": "MCP Proxy header resolution failed: Missing environment variable: 'API_KEY' in header 'Authorization'"
    }
  }
  ```
- **Security guarantee**: Outgoing HTTP requests are never sent upstream with empty credentials (e.g. `Bearer `) or unresolved template tags like `Bearer {{ API_KEY }}` or `Bearer {{ env('VVT_TOKEN') }}`.

---

## Secrets Masking & Sanitization

To prevent credential leakage across application boundaries:
1. **Activity Logs (`McpActivityLog`)**:
   - `McpActivityEntry.headers` records only sanitized header representations via `sanitize_proxy_headers`.
   - `Authorization: Bearer my-secret-token` is stored as `Authorization: Bearer ***`.
   - Any sensitive header key listed in `_SENSITIVE_HEADER_NAMES` has its value replaced with `***`.
   - Environment values configured with `hidden=True` are scrubbed from log details via `sanitize_text`.
   - OS environment secrets referenced via `env(...)` are collected by `collect_proxy_env_secrets(self.headers, env_vars, template_service=...)` and passed as `extra_secrets` to `sanitize_proxy_headers`, ensuring even non-standard header names (e.g. `X-Custom-Token: {{ env('VVT_TOKEN') }}`) have their resolved secret values redacted to `***` without persisting secrets in `env_vars` or `self.headers`.
2. **Structured Application Logs (`logging`)**:
   - Upstream connection diagnostics log only the list of header keys (`header_keys=['Authorization', 'X-Tenant']`), never raw header values or resolved OS secrets.
   - `resolve_proxy_headers` logs only counts (`mcp_proxy_headers_resolved header_count=... templated_count=...`).
   - Process-mode workers emit `mcp_worker_template_service_initialized server_type=%s` on `START` and `mcp_worker_variables_updated variable_count=%d hidden_count=%d` on `UPDATE_VARIABLES` at `DEBUG` level without logging variable names, values, headers, or `os.environ` contents.
3. **UI Display (`McpActivityDialog`, `McpServersDialog`)**:
   - Table views and detail inspectors display masked values.

---

## Configuration & UI Editor

### `McpServerConfiguration` Data Model (`pypost/models/settings.py`)

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | `str` | `uuid4()` | Unique server instance identifier. |
| `name` | `str` | `""` | User-defined label (e.g. `"Atlassian Jira Gateway"`). |
| `server_type` | `Literal["local", "proxy"]` | `"local"` | `"local"` for collection tools, `"proxy"` for remote upstream proxy. |
| `host` | `str` | `"127.0.0.1"` | Host address for PyPost's local listener. |
| `port` | `int` | `8000` | Port for PyPost's local listener (1–65535). |
| `upstream_url` | `Optional[str]` | `None` | Target MCP server URL (required when `server_type="proxy"`). |
| `upstream_transport` | `Literal["streamable_http", "sse"]` | `"streamable_http"` | Upstream transport protocol. |
| `headers` | `dict[str, str]` | `{}` | Custom HTTP headers sent to upstream. Supports `{{ VAR }}`. |
| `timeout` | `float` | `30.0` | Upstream request timeout in seconds (> 0). |
| `collection_id` | `Optional[str]` | `None` | Collection ID (required when `server_type="local"`). |
| `environment_id` | `Optional[str]` | `None` | Environment snapshot for variable resolution. |
| `enabled` | `bool` | `True` | Whether server starts automatically. |

### UI Editor (`pypost/ui/dialogs/mcp_servers_dialog.py`)
In the **MCP Servers** settings dialog (`McpServersDialog`), the editor dynamically adjusts based on the selected **Server Type**:
- **Local Collection Server**: Displays Collection dropdown and Environment dropdown.
- **Upstream Proxy**:
  - Displays **Upstream URL** line edit with validation (must begin with `http://` or `https://`).
  - Displays **Upstream Transport** dropdown (`Streamable HTTP`, `Server-Sent Events (SSE)`).
  - Displays **Custom Headers** key-value table allowing addition, modification, and deletion of custom headers with `{{ VAR }}` autocompletion.
  - Hides Collection dropdown; keeps Environment dropdown for variable resolution.
  - Shows target endpoint in the servers table (`[Proxy] https://api.example.com/mcp` vs `[Local] Collection Name`).

---

## Troubleshooting & Error Handling

### Structured Upstream Failure Classification (PYPOST-1564)

`MCPProxyServerImpl._dispatch_proxy_operation` classifies every non-cancellation upstream failure using `classify_proxy_exception` (`pypost/core/mcp_proxy_error_classifier.py`) and emits a single-line structured `ERROR` log via `_record_proxy_failure`:

```text
mcp_proxy_<operation>_<log_suffix> proxy=<name>[ tool=<tool_name>] duration_ms=<ms> category=<category> stage=<stage> error_type=<ExceptionType> http_status=<status|None> mcp_code=<code|None> causes=<causes>
```

- **`<operation>`**: `list_tools`, `call_tool`, `list_prompts`, `get_prompt`, `list_resources`, or `read_resource`.
- **`<log_suffix>`**: `timeout` (`httpx.TimeoutException`, `TimeoutError`), `connect_error` (`httpx.ConnectError`, `httpx.NetworkError`), or `error` (all other failures).

#### Lifecycle Stages (`stage`)

| Stage | Scope in `_dispatch_proxy_operation` | Meaning |
|---|---|---|
| `initialize` | `_resolve_headers()` and `_connect_upstream()` (including `session.initialize()`) | Failure occurred before an initialized `ClientSession` was established. |
| `call` | `await callback(session)` | Handshake succeeded; failure occurred while executing the forwarded MCP operation. |

#### `ProxyErrorCategory` Reference

Categories are listed in priority order (`_CATEGORY_PRIORITY`, lowest rank wins when an `ExceptionGroup` contains multiple causes):

| Priority | Category (`ProxyErrorCategory`) | Matching Exceptions / Conditions | Populated Codes |
|---|---|---|---|
| 0 | `unresolved_variable` | `McpUnresolvedVariableError` | — |
| 1 | `upstream_auth` | `httpx.HTTPStatusError` with HTTP `401` or `403` | `http_status` |
| 2 | `upstream_server_error` | `httpx.HTTPStatusError` with HTTP `500`–`599` | `http_status` |
| 3 | `upstream_http_error` | Other `httpx.HTTPStatusError` (e.g., other 4xx) | `http_status` |
| 4 | `timeout` | `httpx.TimeoutException`, `TimeoutError` | — |
| 5 | `tls_error` | `ssl.SSLError` (checked before `OSError`) | — |
| 6 | `network_error` | `httpx.ConnectError`, `httpx.NetworkError`, `OSError` | — |
| 7 | `unsupported_capability` | `McpError` with `METHOD_NOT_FOUND` (`-32601`) | `mcp_code` |
| 8 | `mcp_protocol` | Any other `mcp.shared.exceptions.McpError` | `mcp_code` (if `int`) |
| 9 | `unknown` | Any other unclassified exception | — |

#### Bounded `causes` Traversal

Because AnyIO task groups inside `streamable_http_client` and `sse_client` often wrap transport or protocol failures in `ExceptionGroup` / `BaseExceptionGroup`:
- `classify_proxy_exception` performs a breadth-first traversal across `BaseExceptionGroup.exceptions`, `__cause__`, and `__context__` (when `__suppress_context__` is `False`).
- Traversal is guarded by a visited `id(exc)` set to prevent reference cycles and bounded by `MAX_CAUSE_DEPTH = 5` and `MAX_CAUSE_COUNT = 8`. Exceeding either bound stops further expansion and sets `ProxyFailureClassification.truncated = True`.
- `format_proxy_causes` formats each `ProxyCauseSummary` as `<ExceptionType>:<category>[:http=<status>][:mcp=<code>]`, joined by commas (or `none` if no child causes exist).

#### Upstream HTTP Status Propagation & Deterministic Multi-Status Selection (PYPOST-1565)

- **Propagation path**: `classify_proxy_exception()` populates `ProxyFailureClassification.http_status` from `httpx.HTTPStatusError.response.status_code`. `MCPProxyServerImpl._record_proxy_failure()` forwards `http_status=classification.http_status` into `_record_proxy_activity()`, which constructs `McpActivityEntry(http_status=http_status, ...)` in `McpActivityLog`. `McpActivityDialog` (`_format_details()`) renders `status=<http_status>` in the `Details` column whenever `entry.http_status is not None`.
- **Absent-status semantics**: When no upstream HTTP response was received—such as DNS or connection failures (`httpx.ConnectError`, `httpx.NetworkError`), timeouts, TLS errors, local header validation failures (`McpUnresolvedVariableError`), JSON-RPC `McpError` responses without an HTTP status, or normal/tool-result completions—`http_status=None` is preserved and `McpActivityDialog` omits `status=` from `Details`.
- **Deterministic multi-status selection**: When an `ExceptionGroup` / `BaseExceptionGroup` or cause chain contains multiple failures, `classify_proxy_exception()` compares candidates using `_candidate_sort_key(category, http_status, mcp_code)`:
  1. **Category priority**: Lowest `_CATEGORY_PRIORITY[category]` rank wins (e.g., `unresolved_variable` < `upstream_auth` < `upstream_server_error` < `upstream_http_error`).
  2. **Explicit `http_status`**: Within the same category, a non-`None` `http_status` beats `None`.
  3. **Lowest numeric status code**: Among multiple non-`None` `http_status` values in the same category, the lowest numeric code wins (e.g., `401` beats `403`, `500` beats `502`/`503`, `400` beats `404`/`429`), independent of child exception iteration order. The same non-`None` / lowest-code tie-breaker applies to `mcp_code`.
- **Thread and process mode parity**: In process execution mode, worker-local `McpActivityLog` entries (including `http_status`) are forwarded over `ACTIVITY_RECORDED` IPC to `MCPServerRegistry.activity_entries()`, so `McpActivityDialog` displays identical HTTP status details in both execution modes (see [MCP Process vs Thread Execution Mode](mcp_process_isolation.md)).

#### Cancellation Preservation

- `_dispatch_proxy_operation` checks `isinstance(exc, (KeyboardInterrupt, SystemExit)) or is_cancellation_exception(exc)` before classifying or logging.
- `asyncio.CancelledError` and cancellation-only `BaseExceptionGroup`s are re-raised immediately without emitting `ERROR` logs, recording `McpActivityLog` entries, or incrementing error metrics.
- Inside mixed `ExceptionGroup`s, `asyncio.CancelledError` children are skipped during cause traversal.

#### Secret-Free Logging Guarantees

- `classify_proxy_exception`, `ProxyCauseSummary`, and `ProxyFailureClassification` **never** read, store, or log `str(exc)`, upstream URLs (including query strings), request headers, or response bodies.
- Only closed-set `ProxyErrorCategory` values, exception class names (`type(exc).__name__`), `LifecycleStage`, and integer `http_status` / `mcp_code` fields appear in structured error logs.

#### Operator Diagnosis Flow

1. **Check `stage`**:
   - `stage=initialize`: Focus on header resolution, network/TLS reachability, upstream auth, or MCP handshake compatibility.
   - `stage=call`: The upstream session initialized successfully; focus on the specific operation/tool, payload, or upstream runtime timeout.
2. **Inspect `category`, `http_status`, and `mcp_code`**:
   - `unresolved_variable`: Verify active PyPost environment variables and `env(...)` OS environment variables.
   - `upstream_auth` (`http_status=401`/`403`): Check resolved auth headers, token expiration, and required `Bearer ` prefix.
   - `tls_error`: Inspect upstream HTTPS certificate trust, hostname match, or TLS configuration.
   - `network_error`: Verify `upstream_url`, DNS, firewall rules, and whether the upstream server is listening.
   - `timeout`: Increase `timeout` on the proxy server configuration or investigate slow upstream responses (especially when `stage=call`).
   - `upstream_server_error` (`5xx`) / `upstream_http_error` (`4xx`): Check upstream server health or endpoint path (`upstream_url` / `upstream_transport`).
   - `unsupported_capability` (`mcp_code=-32601`): The upstream MCP server does not implement the requested capability (for example `list_prompts` or `list_resources`).
   - `mcp_protocol`: Inspect `mcp_code` and `causes` for JSON-RPC/MCP protocol-level rejections from the upstream server.
3. **Check `causes`**: If `error_type` is `ExceptionGroup` or `BaseExceptionGroup`, read `causes` to see the underlying transport/protocol exceptions that drove the primary `category`.

### Error Mapping Reference

| Failure Condition | Exception Raised | Proxy Log Event | Client MCP Response |
|---|---|---|---|
| Missing template variable | `McpUnresolvedVariableError` | `mcp_proxy_unresolved_variable` | Protocol Error: `Missing environment variable: '<var>' in header '<header>'` |
| Upstream unreachable | `httpx.ConnectError`, `httpx.NetworkError` | `mcp_proxy_upstream_connect_error` | Protocol Error: `Failed to connect to upstream MCP server (<url>): <reason>` |
| Upstream timeout | `httpx.TimeoutException`, `TimeoutError` | `mcp_proxy_upstream_timeout` | Protocol Error: `Upstream MCP server timed out after <timeout>s` |
| Upstream HTTP 4xx/5xx | `httpx.HTTPStatusError` | `mcp_proxy_upstream_http_error` | Protocol Error: `Upstream MCP server returned HTTP <status>` |
| Upstream internal error | `Exception` | `mcp_proxy_forward_error` | Protocol Error: `Upstream MCP error: <message>` |

### Common Issues and Solutions

1. **"Missing environment variable: 'TOKEN' in header 'Authorization'"**:
   - *Cause*: Either the proxy server's active PyPost environment does not define `TOKEN` (or no environment is selected), or the header uses `env('TOKEN')` / `env(PYPOST_VAR)` and the OS environment variable `TOKEN` is unset or empty (`""`) in the PyPost process environment.
   - *Fix*: For PyPost variables, select the appropriate environment in the server configuration editor or add the missing variable in the Environments dialog. For `env(...)` expressions, export a non-empty value for the referenced OS environment variable before launching PyPost (or verify the variable name/quotes in the header template).

2. **"Unclosed template expression in header '...'" or "Invalid template expression in header '...'"**:
   - *Cause*: A header contains an unclosed `{{` delimiter, empty `env()` / `env('')`, or a disallowed/unknown function call.
   - *Fix*: Close all `{{ ... }}` expressions and use only allow-listed functions (e.g., `{{ env('VVT_TOKEN') }}`, `{{ base64(env('VVT_TOKEN')) }}`).

3. **"Failed to connect to upstream MCP server (http://localhost:9000/mcp): Connection refused"**:
   - *Cause*: The remote MCP server is not running or unreachable on the specified host/port.
   - *Fix*: Verify the upstream server is running and accessible from the machine running PyPost.

4. **Port collision on local bind**:
   - *Cause*: Another process or MCP server instance is already listening on the configured local port.
   - *Fix*: Change the local port in the MCP Servers dialog to an unused port number (e.g. 8001).

5. **Upstream MCP server returned 401 Unauthorized**:
   - *Cause*: The resolved headers do not contain valid credentials accepted by the upstream server.
   - *Fix*: Check the resolved variable value in the environment editor and verify header format (e.g. ensure `Bearer ` prefix is included if required by the upstream server).
