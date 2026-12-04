# PYPOST-1564: Classify and Log Sanitized Upstream Proxy Exceptions

## Research

### Current Codebase Inspection

1. **Upstream Proxy Dispatch (`pypost/core/mcp_proxy_server_impl.py`)**:
   - `MCPProxyServerImpl._dispatch_proxy_operation` centralizes all six forwarded MCP operations (`list_tools`, `call_tool`, `list_prompts`, `get_prompt`, `list_resources`, `read_resource`).
   - Execution proceeds through three distinct phases inside `_dispatch_proxy_operation`:
     1. `_resolve_headers()` — resolves `{{ ... }}` header templates via `resolve_proxy_headers`; raises `McpUnresolvedVariableError` on missing/invalid/cyclic variables before any network I/O.
     2. `_connect_upstream(resolved_headers)` — opens either `sse_client(...)` or `create_mcp_http_client(...)` + `streamable_http_client(...)`, enters `ClientSession`, and awaits `session.initialize()`.
     3. `await callback(session)` — invokes the requested MCP operation on the initialized `ClientSession`.
   - Currently, `_dispatch_proxy_operation` only catches `McpUnresolvedVariableError`, `(httpx.TimeoutException, TimeoutError)`, `(httpx.ConnectError, httpx.NetworkError)`, and a catch-all `except Exception:`.
   - Any `httpx.HTTPStatusError` (401/403/5xx), `ssl.SSLError`, `mcp.shared.exceptions.McpError`, or `ExceptionGroup` / `BaseExceptionGroup` wrapping these errors falls into `except Exception:`, logging only `mcp_proxy_<operation>_error proxy=<name> duration_ms=<ms>` with `detail="Upstream operation failed"`. Neither category, lifecycle stage (`initialize` vs. `call`), HTTP status code, MCP error code, nor nested causes are recorded.

2. **MCP Python SDK & AnyIO Concurrency (`mcp>=1.27,<2`, `anyio`)**:
   - Both `streamable_http_client` and `sse_client` use `anyio.create_task_group()` internally. When a background transport task fails (e.g., `httpx.HTTPStatusError` on POST/GET, `httpx.ConnectError`, `ssl.SSLError`, or `McpError`), `anyio` wraps the unhandled exception in an `ExceptionGroup` (or `BaseExceptionGroup` if `BaseException`s are present).
   - `mcp.shared.exceptions.McpError` carries an `error: mcp.types.ErrorData` attribute with `code: int` (e.g., `METHOD_NOT_FOUND = -32601`, `INVALID_PARAMS = -32602`, `INTERNAL_ERROR = -32603`) and `message: str`.
   - In Python 3.11+ and AnyIO, `asyncio.CancelledError` inherits from `BaseException`. Catching `Exception` does not catch direct `CancelledError`, but `BaseExceptionGroup` handling must explicitly avoid catching or misclassifying cancellation exceptions.

3. **Existing Sanitization, Activity Log, Metrics, and Log Guardrails**:
   - `pypost/core/sensitive_text_sanitizer.py` provides `sanitize_text` and `HIDDEN_PLACEHOLDER`, redacting hidden env values, JSON sensitive keys, `Bearer` tokens, and query-string tokens.
   - `pypost/core/mcp_proxy_headers.py` provides `McpUnresolvedVariableError`, `resolve_proxy_headers`, `collect_proxy_env_secrets`, and `sanitize_proxy_headers`.
   - `pypost/core/mcp_activity_log.py` (`McpActivityEntry`, `McpActivityLog`) already sanitizes `detail` via `McpActivityEntry._sanitize_detail`. Existing tests in `tests/test_mcp_proxy_server.py` and `tests/test_mcp_proxy_dispatch_repro.py` assert exact `entry.detail` strings (`"Proxy variable could not be resolved"`, `"Upstream request timed out"`, `"Upstream connection failed"`, `"Upstream operation failed"`).
   - `pypost/core/metrics_protocol.py` defines `MetricsTrackerProtocol` and `NullMetrics`. Existing tests mock `NullMetrics` with `MagicMock(spec=NullMetrics)` and assert `track_mcp_request_received("POST")`, `track_mcp_response_sent("POST", "error")`, and `track_mcp_tool_call_duration("POST", "error", ...)`.
   - `tests/expected_log_allowlist.yaml` registers `ERROR` log prefixes for `pypost.core.mcp_proxy_server_impl`: `mcp_proxy_list_tools_connect_error`, `mcp_proxy_list_tools_timeout`, and `mcp_proxy_call_tool_connect_error`. Preserving the `mcp_proxy_<operation>_<log_suffix>` prefix while appending structured `key=value` fields maintains allowlist compatibility.
   - `pypost/core/mcp_worker_process.py` instantiates `MCPProxyServerImpl` inside isolated child processes (`server_type="proxy"`), so keeping classification stateless and Qt-free ensures automatic thread/process parity.

---

## Implementation Plan

1. **Step 3 — Failing Repro Tests** (see details below).
2. **Step 4 — Failure Classifier Module (`pypost/core/mcp_proxy_error_classifier.py`)**:
   - Define `ProxyErrorCategory` enum (`unresolved_variable`, `upstream_auth`, `upstream_server_error`, `upstream_http_error`, `timeout`, `tls_error`, `network_error`, `unsupported_capability`, `mcp_protocol`, `unknown`).
   - Define frozen dataclasses `ProxyCauseSummary` and `ProxyFailureClassification`.
   - Implement `classify_proxy_exception(exc, *, operation, stage) -> ProxyFailureClassification` with bounded traversal (`MAX_CAUSE_DEPTH = 5`, `MAX_CAUSE_COUNT = 8`, cycle guard via `id(exc)`) across `BaseExceptionGroup.exceptions`, `__cause__`, and `__context__`.
   - Never include raw exception messages (`str(exc)`), URLs, headers, or request bodies in `ProxyFailureClassification` or `ProxyCauseSummary`.
3. **Step 4 — Integrate Classifier into `MCPProxyServerImpl` (`pypost/core/mcp_proxy_server_impl.py`)**:
   - Track `stage: Literal["initialize", "call"] = "initialize"` in `_dispatch_proxy_operation`, transitioning to `"call"` once `_connect_upstream(...)` yields `session`.
   - Preserve `asyncio.CancelledError` (and cancellation-only `BaseExceptionGroup`) propagation without logging or recording failure metrics.
   - Classify caught exceptions with `classify_proxy_exception`, map `log_suffix` (`timeout`, `connect_error`, `error`) and `detail` to preserve existing caller exception propagation, metrics, and `McpActivityEntry.detail` contracts, and emit structured sanitized fields in `logger.error`:
     `category=%s stage=%s error_type=%s http_status=%s mcp_code=%s causes=%s`.
4. **Step 4 — Regression, Canary, and Concurrency Tests**:
   - Verify all failure categories, `initialize` vs. `call` stage disambiguation, bounded nested causes, canary secret non-leakage, cancellation semantics, metrics preservation, and thread/process execution parity.
5. **Step 8 — Operator Diagnosis Documentation**:
   - Update `doc/dev/mcp_proxy.md` with the structured log fields, category table, stage interpretation, and operator diagnosis workflow.

**Mandatory — Failing Repro (next Step 3):**
- **Test file**: `tests/test_pypost_1564_failing_repro.py` (with `pytestmark = pytest.mark.timeout(60)`).
- **What it asserts**:
  1. Direct and `ExceptionGroup`-wrapped failures for upstream HTTP `401` and `403` (`httpx.HTTPStatusError`) are logged with `category=upstream_auth` and `http_status=401` / `403`.
  2. Direct and `ExceptionGroup`-wrapped upstream HTTP `5xx` (`500`, `502`, `503`) are logged with `category=upstream_server_error` and `http_status=5xx`.
  3. Direct and `ExceptionGroup`-wrapped timeouts (`httpx.ReadTimeout`, `TimeoutError`), network errors (`httpx.ConnectError`), and TLS errors (`ssl.SSLError`) are logged with `category=timeout`, `category=network_error`, and `category=tls_error` respectively.
  4. `McpError` with `METHOD_NOT_FOUND` (`-32601`) is logged with `category=unsupported_capability` and `mcp_code=-32601`, distinct from generic `McpError` (`category=mcp_protocol`) and `McpUnresolvedVariableError` (`category=unresolved_variable`).
  5. Failures inside `_connect_upstream` (`session.initialize()`) log `stage=initialize`, whereas failures inside `callback(session)` log `stage=call`.
  6. Deeply nested `ExceptionGroup` / `__cause__` chains are bounded (capped at `MAX_CAUSE_COUNT` / `MAX_CAUSE_DEPTH`).
  7. Canary secrets planted in headers, env vars, upstream URLs (`?token=canary-url-secret`), and raw upstream exception messages (`canary-upstream-secret`) never appear in `caplog.text` or `activity_log`.
  8. `asyncio.CancelledError` propagates without recording an error metric, activity entry, or `logger.error`.
- **How to force failure without live external deps**: Patch `MCPProxyServerImpl._connect_upstream` or inject a mock `ClientSession` / `httpx.Response` + `httpx.Request` to raise the target exceptions and `ExceptionGroup`s in-process.
- **Sequencing**: Write `tests/test_pypost_1564_failing_repro.py` first in Step 3 and confirm it fails (red) against unmodified `MCPProxyServerImpl`; then implement `mcp_proxy_error_classifier.py` and `MCPProxyServerImpl` updates in Step 4 until all tests pass (green).

---

## Architecture

### System Module Diagram

```mermaid
flowchart TD
    Client["Inbound MCP Client (/mcp or /sse)"] --> Dispatch["MCPProxyServerImpl._dispatch_proxy_operation"]
    Dispatch -->|"1. stage='initialize'"| Headers["mcp_proxy_headers.resolve_proxy_headers"]
    Dispatch -->|"2. stage='initialize'"| Connect["MCPProxyServerImpl._connect_upstream"]
    Connect -->|"3. stage='call'"| Callback["ClientSession operation callback"]

    Headers -.->|"McpUnresolvedVariableError"| Classifier
    Connect -.->|"Timeout / Connect / TLS / HTTPStatus / McpError / ExceptionGroup"| Classifier
    Callback -.->|"Timeout / HTTPStatus / McpError / ExceptionGroup"| Classifier

    Classifier["mcp_proxy_error_classifier.classify_proxy_exception"] -->|"ProxyFailureClassification (sanitized, bounded)"| FailureRecorder["MCPProxyServerImpl._record_proxy_failure"]
    FailureRecorder --> Logger["Structured logger.error (no raw exc text)"]
    FailureRecorder --> Metrics["MetricsTrackerProtocol (existing counters)"]
    FailureRecorder --> Activity["McpActivityLog (sanitized detail)"]
```

### Modules and Responsibilities

1. **`pypost/core/mcp_proxy_error_classifier.py` (New)**:
   - Pure, stateless classification and bounded cause-extraction module with zero Qt or network dependencies.
   - Defines `ProxyErrorCategory`, `ProxyCauseSummary`, `ProxyFailureClassification`, and `classify_proxy_exception(...)`.
   - Traverses `BaseExceptionGroup.exceptions`, `__cause__`, and `__context__` breadth-first/depth-bounded up to `MAX_CAUSE_DEPTH = 5` and `MAX_CAUSE_COUNT = 8`, using an `id(exc)` visited set to prevent cycles.
   - Selects the primary root category by prioritizing specific transport/protocol/HTTP/variable failures over generic `ExceptionGroup` wrappers.
   - Extracts only safe metadata (`category`, `exception_type`, `http_status`, `mcp_code`); never reads or stores `str(exc)`, URLs, headers, or response bodies.

2. **`pypost/core/mcp_proxy_server_impl.py` (Modified)**:
   - Tracks `stage: Literal["initialize", "call"]` across `_resolve_headers()` + `_connect_upstream()` (`"initialize"`) and `await callback(session)` (`"call"`).
   - Lets `asyncio.CancelledError` and cancellation-only `BaseExceptionGroup`s propagate untouched.
   - Invokes `classify_proxy_exception(exc, operation=operation, stage=stage)` for all non-cancelled failures.
   - Preserves existing exception re-raising (`TimeoutError` for timeouts, `httpx.ConnectError` for connect/network errors, `raise` as-is for all others including `ExceptionGroup` and `McpUnresolvedVariableError`), existing `MetricsTrackerProtocol` calls, and existing `McpActivityEntry.detail` strings.
   - Emits structured `logger.error` lines retaining the `mcp_proxy_<operation>_<log_suffix>` prefix and appending `category=... stage=... error_type=... http_status=... mcp_code=... causes=...`.

3. **`pypost/core/mcp_worker_process.py` (Unchanged consumer)**:
   - Instantiates `MCPProxyServerImpl` in process-isolated workers; automatically inherits the classification and sanitized logging behavior without IPC changes.

### Selected Architectural Patterns and Justification

- **Pure Functional Classifier + Immutable Value Objects (`@dataclass(frozen=True)`)**: Isolating exception unwrapping and classification in a stateless module makes every edge case (`ExceptionGroup`, `__cause__` chains, `McpError`, `HTTPStatusError`, `ssl.SSLError`) unit-testable in isolation without async server setup, and guarantees thread/process safety.
- **Allow-List Metadata Extraction (Fail-Safe Sanitization)**: Rather than attempting to regex-scrub arbitrary upstream exception strings (which can miss novel secret formats or untrusted upstream text), the classifier extracts only closed-set categories, class names, and integer status/error codes. Secrets in URLs, headers, or upstream error messages can never enter the diagnostic output.
- **Backward-Compatible Facade**: Preserving existing exception types, `MetricsTrackerProtocol` calls, `McpActivityEntry.detail` strings, and `logger.error` prefixes ensures zero regressions for callers, metrics dashboards, and log allowlist guardrails.

### Main Interfaces

```python
class ProxyErrorCategory(str, enum.Enum):
    UNRESOLVED_VARIABLE = "unresolved_variable"
    UPSTREAM_AUTH = "upstream_auth"                 # HTTP 401, 403
    UPSTREAM_SERVER_ERROR = "upstream_server_error" # HTTP 5xx
    UPSTREAM_HTTP_ERROR = "upstream_http_error"     # Other HTTP 4xx
    TIMEOUT = "timeout"                             # httpx.TimeoutException, TimeoutError
    TLS_ERROR = "tls_error"                         # ssl.SSLError
    NETWORK_ERROR = "network_error"                 # httpx.ConnectError, httpx.NetworkError, OSError
    UNSUPPORTED_CAPABILITY = "unsupported_capability" # McpError with METHOD_NOT_FOUND (-32601)
    MCP_PROTOCOL = "mcp_protocol"                   # Other McpError
    UNKNOWN = "unknown"

@dataclass(frozen=True)
class ProxyCauseSummary:
    exception_type: str
    category: ProxyErrorCategory
    http_status: int | None = None
    mcp_code: int | None = None

@dataclass(frozen=True)
class ProxyFailureClassification:
    category: ProxyErrorCategory
    operation: str
    stage: Literal["initialize", "call"]
    exception_type: str
    http_status: int | None = None
    mcp_code: int | None = None
    causes: tuple[ProxyCauseSummary, ...] = ()
    truncated: bool = False

def classify_proxy_exception(
    exc: BaseException,
    *,
    operation: str,
    stage: Literal["initialize", "call"],
) -> ProxyFailureClassification: ...
```

---

## Q&A

- **Q**: Why not sanitize `str(exc)` with `sanitize_text` and log it?
  **A**: Requirements explicitly prohibit exposing untrusted raw exception strings from upstream servers, request headers/bodies, or raw URLs with query secrets. Extracting only closed-set categories, exception class names, and integer codes guarantees zero leakage.
- **Q**: Does `tests/expected_log_allowlist.yaml` need updates?
  **A**: Existing `mcp_proxy_<operation>_connect_error` and `mcp_proxy_<operation>_timeout` prefixes are preserved so existing allowlist rules continue to match. If new tests emit `mcp_proxy_<operation>_error` at `ERROR` level, `expected_log_allowlist.yaml` will be checked during Step 3/4/6 via `make check` / log guardrails.
- **Q**: Are `MetricsTrackerProtocol` or `McpActivityEntry.http_status` modified?
  **A**: No. Existing metrics calls and `McpActivityEntry` fields remain unchanged per requirements (activity `http_status` propagation is out of scope).
