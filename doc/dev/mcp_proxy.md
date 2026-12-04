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
- `mcp_worker_process.worker_main` instantiates a worker-local `TemplateService()` on `START` (emitting `mcp_worker_template_service_initialized server_type=%s` at `DEBUG` level), selects `MCPProxyServerImpl` when `server_type == "proxy"` (or `MCPServerImpl` for `"local"`), and injects `template_service=worker_template_service` alongside the child's `_SnapshotStore` variable/key suppliers.
- **Process/thread header parity**: Header templates are resolved per request inside the child process using its worker-local `TemplateService`, `_SnapshotStore`, and child `os.environ`, providing identical behavior to thread mode for static headers, plain PyPost variables (`{{ VAR }}`), indirect aliases, `env(...)` OS lookups, and nested expressions (`{{ base64(env('...')) }}`) with fail-closed `McpUnresolvedVariableError` handling.
- **IPC secret hygiene**: `TemplateService` (non-picklable Jinja2 environment and `lru_cache` closures) and `os.environ` stay strictly inside the child process (`spawn` inherits OS env without serializing it over IPC). `START` and `UPDATE_VARIABLES` IPC messages carry only raw header templates and variable/key snapshots.
- **Live variable updates**: `UPDATE_VARIABLES` updates `_SnapshotStore` in place and emits `mcp_worker_variables_updated variable_count=%d hidden_count=%d` at `DEBUG` level (integer counts only; never key names, values, or `os.environ` contents), without exposing another worker's state or logging raw upstream URLs, header values, or variable snapshots.
- See [MCP Process vs Thread Execution Mode](mcp_process_isolation.md) for full IPC and lifecycle details.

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
