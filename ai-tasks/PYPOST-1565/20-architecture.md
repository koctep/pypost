# PYPOST-1565: Propagate Upstream HTTP Status into Proxy Activity Records

## Research

Inspection of the current MCP reverse-proxy and activity pipeline revealed two distinct gaps and one ordering hazard:

1. **Missing status propagation in `MCPProxyServerImpl` (`pypost/core/mcp_proxy_server_impl.py`)**:
   - `_dispatch_proxy_operation()` already calls `classify_proxy_exception(exc, operation=operation, stage=stage)` and passes the resulting `ProxyFailureClassification` to `_record_proxy_failure()`.
   - `_record_proxy_failure()` logs `classification.http_status` via `logger.error(...)`, but calls `_record_proxy_activity(...)` without forwarding `classification.http_status`.
   - `_record_proxy_activity()` constructs `McpActivityEntry(...)` without `http_status`, leaving `McpActivityEntry.http_status` as `None` for all proxy operations.
2. **Order-dependent multi-status selection in `classify_proxy_exception` (`pypost/core/mcp_proxy_error_classifier.py`)**:
   - `_classify_single()` extracts `http_status` from `httpx.HTTPStatusError.response.status_code` and assigns a category (`UPSTREAM_AUTH` for 401/403, `UPSTREAM_SERVER_ERROR` for 5xx, `UPSTREAM_HTTP_ERROR` for other HTTP statuses).
   - `classify_proxy_exception()` traverses `BaseExceptionGroup` and cause/context chains in BFS order and only replaces `(best_category, best_http_status, best_mcp_code)` when `_CATEGORY_PRIORITY[cat] < _CATEGORY_PRIORITY[best_category]`.
   - When an exception group contains multiple failures in the **same** category with different HTTP statuses (e.g., `401` and `403` both in `UPSTREAM_AUTH`, `502` and `503` both in `UPSTREAM_SERVER_ERROR`, or `429` and `404` both in `UPSTREAM_HTTP_ERROR`), the winner depends on child iteration order rather than a deterministic rule.
3. **Process-mode activity gap (`pypost/core/mcp_worker_ipc.py`, `pypost/core/mcp_worker_process.py`, `pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_server_registry.py`, `pypost/ui/mcp_server_controller.py`)**:
   - In thread mode, `MCPServerManager` passes its `McpActivityLog` to `MCPProxyServerImpl`, and `McpServerSettingsController.mcp_server_activity(instance_id)` reads `self.registry.manager_for(instance_id).activity_log.get_entries()`.
   - In process mode, `mcp_worker_process.py` instantiates `MCPProxyServerImpl` (and `MCPServerImpl`) with `activity_log=None`, `mcp_worker_ipc.py` has no activity event message type, `mcp_process_supervisor.py` has no activity callback, and `MCPServerRegistry.manager_for(instance_id)` raises `KeyError` because `self._managers` is not populated in process mode—causing `mcp_server_activity()` to return `[]`.
4. **Activity UI and log rendering (`pypost/core/mcp_activity_log.py`, `pypost/ui/dialogs/mcp_activity_dialog.py`)**:
   - `McpActivityLog.append()` already logs `http_status=%s` at `INFO` level.
   - `McpActivityDialog._format_details()` already renders `status={entry.http_status}` in the `Details` column whenever `entry.http_status is not None`, and omits it when `None`. No UI table schema changes are required.

## Implementation Plan

1. **Deterministic multi-status tie-breaking in `pypost/core/mcp_proxy_error_classifier.py`**:
   - Reuse `_CATEGORY_PRIORITY` as the primary precedence key in `classify_proxy_exception()`.
   - Add a deterministic secondary tie-breaker when two causes share the same `ProxyErrorCategory`: prefer an explicit (non-`None`) `http_status` over `None`, and when both have non-`None` `http_status`, select the lower numeric status code (`min(http_status)`). Apply the same non-`None` / `min` tie-breaker for `mcp_code`.
2. **Propagate `classification.http_status` in `pypost/core/mcp_proxy_server_impl.py`**:
   - Add `http_status: int | None = None` to `_record_proxy_activity()`.
   - Pass `http_status=classification.http_status` from `_record_proxy_failure()` into `_record_proxy_activity()`, and pass `http_status=http_status` into `McpActivityEntry(...)`.
   - Keep `http_status=None` for non-HTTP failures (DNS/connect/timeout/TLS/`McpUnresolvedVariableError`), JSON-RPC `McpError` protocol failures without an HTTP response, and normal/tool-result `isError=True` completions.
3. **Activity serialization & IPC parity for process mode**:
   - Add `to_dict()` and `from_dict()` on `McpActivityEntry` (`pypost/core/mcp_activity_log.py`) for JSON-safe, sanitized serialization.
   - Add `"ACTIVITY_RECORDED"` to `MsgType` and `encode_activity_entry` / `decode_activity_entry` helpers in `pypost/core/mcp_worker_ipc.py` (Qt-free).
   - In `pypost/core/mcp_worker_process.py`, create a worker-local `McpActivityLog(on_append=...)` that emits `ACTIVITY_RECORDED` over the IPC pipe and pass it to `MCPProxyServerImpl` / `MCPServerImpl`.
   - In `pypost/core/mcp_process_supervisor.py`, accept an optional `on_activity` callback and invoke it outside `self._lock` when `ACTIVITY_RECORDED` arrives.
   - In `pypost/core/mcp_server_registry.py`, maintain per-instance `McpActivityLog` entries for process-mode workers updated via `on_activity`, and expose `activity_entries(instance_id)` for both thread and process modes.
   - Update `McpServerSettingsController.mcp_server_activity()` (`pypost/ui/mcp_server_controller.py`) to call `self.registry.activity_entries(instance_id)`.
4. **Tests and documentation**:
   - Add unit and integration tests covering direct HTTP errors (401, 403, 429, 502), grouped `BaseExceptionGroup` failures (cross-category and same-category order-independence), non-HTTP failures, JSON-RPC errors, thread-mode and process-mode parity, UI `McpActivityDialog` rendering, and secret/body non-leakage.
   - Update developer documentation under `doc/dev/` describing proxy activity HTTP status semantics and multi-status precedence.

**Mandatory — Failing Repro (next Step 3):**
- **Location**: `tests/test_pypost_1565_failing_repro.py` (with `@pytest.mark.timeout(...)` per `do-testing`).
- **What it asserts (desired behavior)**:
  1. Direct upstream HTTP failures (401, 403, 429, 502) in `MCPProxyServerImpl` (`list_tools` and `call_tool`) record `McpActivityEntry.http_status` equal to the upstream status code (currently fails because `http_status` is `None`).
  2. Grouped `BaseExceptionGroup` failures containing multiple HTTP statuses (both `[403, 401]` and `[401, 403]`, and `[503, 502]` vs `[502, 503]`) produce the same deterministic `http_status` on `McpActivityEntry` regardless of exception order (currently fails because `http_status` is `None` in activity, and `classify_proxy_exception` is order-dependent within a category).
  3. Non-HTTP failures (`httpx.ConnectError`, `McpUnresolvedVariableError`) and JSON-RPC `McpError` without an HTTP response preserve `http_status is None`.
  4. Process-mode `MCPServerRegistry` / `McpServerSettingsController.mcp_server_activity()` returns the proxy's recorded `McpActivityEntry` with `http_status` populated (currently fails because process-mode workers do not emit activity IPC events and `mcp_server_activity` returns `[]`).
  5. `McpActivityDialog` renders `status=401` in the `Details` column for an entry from the failed proxy call.
- **How to force failure without live external deps**:
  - Patch `MCPProxyServerImpl._connect_upstream` (or `httpx.AsyncClient` / `streamable_http_client`) in unit tests to raise `httpx.HTTPStatusError` (with synthetic `httpx.Request` and `httpx.Response(status_code=...)`), `BaseExceptionGroup`, `httpx.ConnectError`, and `McpError`.
  - For process-mode IPC parity, use `mcp_worker_process.worker_main` with a `multiprocessing.Pipe` (or `McpProcessSupervisor` with a local fake/mocked `_run_uvicorn` or in-process ASGI test server) to verify `ACTIVITY_RECORDED` flows from worker `MCPProxyServerImpl` -> IPC -> `McpProcessSupervisor` -> `MCPServerRegistry` -> `McpServerSettingsController.mcp_server_activity()`.
- **Sequencing**: research (Step 2, done) → red test (Step 3) → production fix until green (Step 4).

## Architecture

### System Module Diagram

```mermaid
flowchart LR
    Proxy["MCPProxyServerImpl\n(pypost/core/mcp_proxy_server_impl.py)"] -->|"classify_proxy_exception()"| Classifier["mcp_proxy_error_classifier.py\n(deterministic priority + tie-breaker)"]
    Classifier -->|"ProxyFailureClassification.http_status"| Proxy
    Proxy -->|"McpActivityEntry(http_status=...)"| Log["McpActivityLog\n(pypost/core/mcp_activity_log.py)"]

    subgraph ThreadMode["Thread Execution Mode"]
        Log -->|"on_append"| QtMgr["MCPServerManager\n(pypost/core/qt/mcp_server.py)"]
        QtMgr -->|"activity_log"| Reg["MCPServerRegistry\n(pypost/core/mcp_server_registry.py)"]
    end

    subgraph ProcessMode["Process Execution Mode"]
        Log -->|"on_append -> ACTIVITY_RECORDED"| IPC["mcp_worker_ipc.py\n(encode/decode_activity_entry)"]
        IPC -->|"Pipe"| Sup["McpProcessSupervisor\n(pypost/core/mcp_process_supervisor.py)"]
        Sup -->|"on_activity(instance_id, entry)"| Reg
    end

    Reg -->|"activity_entries(instance_id)"| Ctrl["McpServerSettingsController\n(pypost/ui/mcp_server_controller.py)"]
    Ctrl --> UI["McpActivityDialog\n(pypost/ui/dialogs/mcp_activity_dialog.py)"]
```

### Module Responsibilities

| Module | Responsibility |
| --- | --- |
| `pypost/core/mcp_proxy_error_classifier.py` | Stateless, secret-free classification of upstream exceptions and `BaseExceptionGroup` trees into `ProxyFailureClassification` with deterministic `http_status` selection. |
| `pypost/core/mcp_proxy_server_impl.py` | Forwards MCP operations, invokes `classify_proxy_exception()`, logs structured failure diagnostics, and records `McpActivityEntry` with `http_status=classification.http_status`. |
| `pypost/core/mcp_activity_log.py` | Thread-safe ring buffer of `McpActivityEntry` records; sanitizes `detail`; provides `to_dict()` / `from_dict()` for IPC serialization. |
| `pypost/core/mcp_worker_ipc.py` | Qt-free versioned IPC envelope definitions (`ACTIVITY_RECORDED`) and `encode_activity_entry()` / `decode_activity_entry()`. |
| `pypost/core/mcp_worker_process.py` | Spawns uvicorn for local/proxy MCP servers in a child process; wires a worker-local `McpActivityLog` that forwards entries over IPC. |
| `pypost/core/mcp_process_supervisor.py` | Reads worker IPC messages, decodes `ACTIVITY_RECORDED`, and dispatches `on_activity(instance_id, entry)` outside the supervisor lock. |
| `pypost/core/mcp_server_registry.py` | Owns lifecycle runners for thread and process modes; stores per-instance `McpActivityLog` for process-mode workers and exposes `activity_entries(instance_id)`. |
| `pypost/ui/mcp_server_controller.py` | Queries `registry.activity_entries(instance_id)` for the UI without assuming `manager_for()` exists in process mode. |
| `pypost/ui/dialogs/mcp_activity_dialog.py` | Renders `McpActivityEntry` rows, displaying `status=<code>` in `Details` when `http_status is not None`. |

### Architectural Patterns and Justification

1. **Single-Classifier Reuse (DRY)**: `MCPProxyServerImpl` already depends on `classify_proxy_exception()`. Propagating `classification.http_status` directly from `_record_proxy_failure()` to `_record_proxy_activity()` eliminates any need for a second HTTP status extractor.
2. **Deterministic Total Order on Classification Candidates**: Defining a pure comparison key `(_CATEGORY_PRIORITY[cat], 0 if http_status is not None else 1, http_status if http_status is not None else 0, 0 if mcp_code is not None else 1, mcp_code if mcp_code is not None else 0)` guarantees order-independent selection across `BaseExceptionGroup` children.
   - Precedence order:
     1. Higher-priority `ProxyErrorCategory` (`UNRESOLVED_VARIABLE` < `UPSTREAM_AUTH` < `UPSTREAM_SERVER_ERROR` < `UPSTREAM_HTTP_ERROR` < `TIMEOUT` < `TLS_ERROR` < `NETWORK_ERROR` < `UNSUPPORTED_CAPABILITY` < `MCP_PROTOCOL` < `UNKNOWN`).
     2. Within the same category, an explicit `http_status` beats `None`.
     3. Among multiple explicit `http_status` values in the same category, the lowest numeric status code wins (e.g., `401` over `403`, `500` over `502`/`503`, `400` over `404`/`429`).
3. **IPC Event Forwarding for Execution Mode Parity**: Reusing the existing `multiprocessing.connection.Connection` reader loop in `McpProcessSupervisor` with a new `ACTIVITY_RECORDED` message type mirrors `MCPServerManager.activity_recorded` without introducing Qt dependencies into `mcp_worker_process.py`.
4. **Sanitization at Boundaries**: `classify_proxy_exception()` never reads `str(exc)`, headers, or response bodies; `McpActivityEntry` sanitizes `detail` on construction and deserialization.

### Main Interfaces Between Modules

- `MCPProxyServerImpl._record_proxy_activity(..., http_status: int | None = None) -> None`
- `McpActivityEntry.to_dict(self) -> dict[str, Any]` and `McpActivityEntry.from_dict(cls, data: dict[str, Any]) -> McpActivityEntry`
- `mcp_worker_ipc.encode_activity_entry(entry: McpActivityEntry) -> dict[str, Any]` and `decode_activity_entry(payload: dict[str, Any]) -> McpActivityEntry`
- `McpProcessSupervisor(..., on_activity: Callable[[str, McpActivityEntry], None] | None = None)`
- `MCPServerRegistry.activity_entries(self, instance_id: str) -> list[McpActivityEntry]`

## Q&A

- **Why not add a new column to `McpActivityDialog`?**
  `McpActivityDialog` already formats `status={entry.http_status}` in the `Details` column whenever `entry.http_status is not None` and omits it when `None`. Propagating `http_status` into `McpActivityEntry` makes the existing UI display it automatically.
- **What happens if `UNRESOLVED_VARIABLE` and `UPSTREAM_AUTH` appear in the same `BaseExceptionGroup`?**
  `UNRESOLVED_VARIABLE` has priority `0` (higher than `UPSTREAM_AUTH` priority `1`) and `http_status=None`, so the failure is classified as a local unresolved variable with `http_status=None` — matching the requirement that local validation errors do not report an upstream HTTP status.
- **Does `MCPServerImpl` (non-proxy) also benefit from process-mode activity forwarding?**
  Yes, wiring `McpActivityLog` in `mcp_worker_process.py` for both `MCPProxyServerImpl` and `MCPServerImpl` gives uniform activity visibility in process mode without proxy-specific special cases.
