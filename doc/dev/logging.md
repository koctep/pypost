# Logging Event Naming Convention (PYPOST-747)

## Overview

PyPost uses Python stdlib `logging` with a **key=value event convention** in newer modules. Log
lines are plain text (not JSON), but the message body follows a predictable structure so
operators, tests, and CI guardrails can grep and classify events reliably.

This document is the canonical reference for naming new events and migrating legacy messages.
It complements [observability_audit.md](observability_audit.md) (audit inventory and gaps),
[security_audit.md](security_audit.md) (sensitive fields), and [testing.md](testing.md) (pytest
`log_cli` and CI allowlists).

**Do not use `print()` in `pypost/`** — `make lint` runs flake8 with the `flake8-print` plugin
(T201) on application code. Use `logging.getLogger(__name__)` instead (PYPOST-752).

## Log Format

Root configuration is applied at startup in `pypost/main.py`:

```python
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
```

After settings load, the root level is updated from `settings.log_level` (`log_level_applied`
event). Logger names follow the module path (for example `pypost.core.http_client`).

### Preferred message shape

```text
<event_name> <key1>=<value1> <key2>=<value2> ...
```

Rules:

| Rule | Example |
| --- | --- |
| Event name is **snake_case**, first token, no spaces | `mcp_activity_recorded` |
| Context fields are **space-separated `key=value`** pairs | `operation=call_tool outcome=success` |
| Use **`%` formatting**, not f-strings | `logger.info("request_sent method=%s url=%s", method, url)` |
| Values with spaces or special chars use **`%r`** or quoting in docs | `endpoint=%r` |
| Booleans as lowercase strings | `webhook=true`, `opened_blank_tab=true` |
| Outcome suffixes: `_started`, `_completed`, `_failed`, `_cancelled` | `save_as_flow_started` |
| Injection / composition: `_source source=injected\|new` | `storage_source source=injected` |

Example (INFO):

```text
2026-07-14 12:00:00 pypost.core.mcp_activity_log INFO mcp_activity_recorded operation=call_tool outcome=success tool_name=foo tool_count=None mcp_arg_count=2 http_status=200 duration_ms=45 execution_id=a1b2c3d4e5f60718
```

### Exceptions

| Sink | Format | Notes |
| --- | --- | --- |
| Alert rotating file | JSON lines via dedicated logger | `AlertManager` file logger only |
| Legacy modules | Human-readable prefix | See [Legacy migration](#legacy-migration) |
| Uvicorn (metrics/MCP threads) | Uvicorn default | Uses `log_config=None` (PYPOST-1081); see [Test Log Guardrails](test_log_guardrails.md) |

## Secret-safe tracebacks

Use `pypost.core.safe_traceback.safe_traceback(exc)` where errors may contain
credentials, settings or response data. Keep `exc_info` off. A conventional
`logger.exception` call can expose the message and source lines.

```python
from pypost.core.safe_traceback import safe_traceback

# Inside a handler with a known, non-sensitive stage name
logger.warning("settings_write_failed stage=%s traceback=%s", stage, safe_traceback(exc))
```

The final field is one line containing the type and the last 20 locations at most
(`module:line in function`) per exception. Up to two causes follow. Explicit
causes take precedence over implicit context. Suppressed contexts, cycles beyond
the first occurrence, group members, messages, arguments, notes, source and locals
are omitted. No configuration is needed. Keep this field out of user messages
and metric labels. See [MCP persistence](mcp_persistence_diagnostics.md) for
diagnostic fields and recovery examples.

## Execution Identifiers

PyPost correlates related log lines across UI, worker-thread, service, async, and IPC boundaries
using a single canonical `key=value` field: `execution_id` (`EXECUTION_ID_FIELD = "execution_id"`
in `pypost/core/execution_context.py`).

All four operation starts use the shared helper from `PYPOST-1742`. GUI HTTP sends
(`PYPOST-1743`), MCP worker starts (`PYPOST-1744`), Git operations (`PYPOST-1745`) and inbound
MCP tool calls (`PYPOST-1746`) each have their own correlation scope.

### Canonical field and token format

- **Field name**: `execution_id` (`execution_id=<value>`), matching the observability audit `M-10`
  identifier pattern (`\b([a-z_]*_id|generation|pid)=`) without colliding with entity identifiers
  (`request_id`, `instance_id`, `library_id`, `session_id`, `connection_id`, `generation`, `pid`).
- **Token format**: 16-character lowercase hexadecimal string (`^[0-9a-f]{16}$`), minted via
  `uuid.uuid4().hex[:16]` (64 bits of randomness).
- **Privacy and safety**: execution identifiers are random, opaque, non-secret tokens containing no
  user data, URLs, headers, or credentials. They are safe to log at every log level (`DEBUG`
  through `ERROR`).
- **Whitespace normalization**: helper functions strip leading/trailing whitespace and collapse
  empty or whitespace-only strings (`""`, `"   "`) to unbound (`None`) so malformed `execution_id=`
  tokens are never emitted. Non-empty custom opaque strings (such as readable test IDs) are
  accepted without raising.

### Unbound fallback and optional suffix formatting

Formatting helpers resolve an explicit non-blank argument first, then the active `ContextVar`, and
finally the unbound fallback:

| Formatting rule | Helper | Bound output | Unbound output | Typical use |
| --- | --- | --- | --- | --- |
| Always-present placeholder | `execution_id_or_dash(execution_id=None)` | `<eid>` (e.g. `a1b2c3d4e5f60718`) | `"-"` | Standard `execution_id=%s` log sites so message shape stays uniform outside an operation start (for example in isolated unit tests). |
| Optional trailing suffix | `execution_id_suffix(execution_id=None)` | `" execution_id=<eid>"` | `""` | Characterization-sensitive or legacy optional-IPC log sites using `%s` without adding call-site branches. |

```python
from pypost.core.execution_context import execution_id_or_dash, execution_id_suffix

logger.info(
    "request_send_initiated method=%s url=%s execution_id=%s",
    method,
    url,
    execution_id_or_dash(),
)

logger.info(
    "mcp_worker_ready pid=%d%s",
    pid,
    execution_id_suffix(),
)
```

Both helpers are straight-line calls (`+0 CC / +0 ND` at call sites), allowing complexity-capped
callers to include `execution_id` without introducing `if` or conditional branches.

### Helper module (`pypost/core/execution_context.py`)

`pypost/core/execution_context.py` uses Python standard-library modules only (`collections.abc`,
`contextlib`, `contextvars`, `typing`, `uuid`) and imports **zero `PySide6` or third-party
modules**. It is safe to import in headless spawned MCP worker processes and core unit tests.

All 8 public symbols in `__all__`:

| Symbol | Signature | Behavior |
| --- | --- | --- |
| `EXECUTION_ID_FIELD` | `Final[str] = "execution_id"` | Canonical log and IPC field name. |
| `new_execution_id` | `() -> str` | Mints a fresh 16-character lowercase hex identifier (`^[0-9a-f]{16}$`). |
| `get_execution_id` | `() -> str \| None` | Returns the active context's `execution_id`, or `None` when unbound. |
| `execution_id_or_dash` | `(execution_id: str \| None = None) -> str` | Returns explicit non-blank `execution_id`, else active context ID, else `"-"`. |
| `execution_id_suffix` | `(execution_id: str \| None = None) -> str` | Returns `" execution_id=<eid>"` for explicit or active ID, else `""`. |
| `execution_context` | `(execution_id: str \| None = None) -> Iterator[str]` | Binds normalized `execution_id` (or mints a fresh one when `None`/blank), yields it, and resets the `ContextVar` token in `finally` on normal exit and exception. |
| `ensure_execution_context` | `(execution_id: str \| None = None) -> Iterator[str]` | Reuses an active outer `execution_id` when omitted/`None`/blank, overrides when explicit non-blank ID is given, or mints when unbound; always resets in `finally`. |
| `optional_execution_context` | `(execution_id: str \| None) -> Iterator[str \| None]` | Binds and resets when `execution_id` is non-blank. When `None` or blank, acts as a **strict no-op**: yields `None` without calling `.set()` or minting a random ID, leaving an unset context unset and an active outer context untouched. |

### Operation starts

Every end-to-end operation mints a fresh `execution_id` at one of four operation starts. The table
below defines the contract and tracks per-chain runtime instrumentation:

| Operation start | Minting entry point | Downstream chain | Runtime instrumentation |
| --- | --- | --- | --- |
| **GUI HTTP send** | `pypost/ui/presenters/tabs_presenter.py` | `TabsPresenter` → `RequestWorker` → `RequestService` → `HTTPClient` → `TabsPresenterWorkerHandlers` | `PYPOST-1743` (implemented) |
| **MCP worker start** | `pypost/core/mcp_process_supervisor.py` | `McpProcessSupervisor` → IPC pipe → `_WorkerSession` / `_run_uvicorn` | `PYPOST-1744` (implemented) |
| **Library / Git operation** | `pypost/core/library_manager_service.py` / `pypost/core/git_service.py` | `LibraryManagerService` → `GitLibraryService` → `git` subprocess | `PYPOST-1745` (implemented) |
| **MCP tool call** | `pypost/core/mcp_server_impl.py` | `MCPServerImpl` → `RequestService` → `HTTPClient` → `McpActivityLog` | `PYPOST-1746` (implemented) |

### GUI HTTP send chain (PYPOST-1743)

End-to-end `execution_id` correlation across the five GUI HTTP send-chain modules
(`tabs_presenter.py`, `tabs_presenter_worker.py`, `core/qt/worker.py`, `core/request_service.py`,
and `core/http_client.py`) crosses two Qt thread boundaries without changing
`ExecuteRequestProtocol.execute` or `HTTPClientProtocol.send_request`:

1. **Mint and hand off on the Qt main thread (`TabsPresenter._handle_send_request_locked`)**:
   - Mints a fresh 16-hex identifier via `new_execution_id()`, logs `request_send_initiated` with
     `execution_id=<eid>`, stores `sender_tab._execution_id = execution_id`, passes
     `execution_id=execution_id` to `RequestWorker(...)`, and captures `eid=execution_id` in the
     `worker.request_finished` and `worker.script_output` Qt signal lambdas.
   - When the user stops an in-flight request, `_handle_send_request_locked` reads
     `sender_tab.worker.execution_id` through `coerce_execution_id` (guarding non-`str` values such
     as bare `MagicMock` workers in unit tests) and emits `request_stop_requested` with
     `execution_id_or_dash(stop_eid)` before calling `sender_tab.worker.stop()`.
   - When an already-stopped stale worker is cleared before starting a new send
     (`_clear_tab_worker(sender_tab, reason="stale", ...)`), `stale_worker_cleared` logs the prior
     worker's coerced `execution_id` (or `-`) before the new send mints a fresh identifier.
2. **Bind inside the background `QThread` (`RequestWorker`)**:
   - `RequestWorker.__init__` accepts optional `execution_id: str | None = None` and resolves
     `self.execution_id = (execution_id or "").strip() or get_execution_id() or new_execution_id()`.
   - `RequestWorker.run()` wraps its execution in `with execution_context(self.execution_id):`,
     guaranteeing `ContextVar` token reset in `finally` on normal exit and unhandled exceptions.
   - All 4 in-scope worker events (`worker_stop_requested`, `worker_run_started`,
     `worker_run_completed`, and the `TD-6`-retained `RequestWorker unexpected error: %s`) emit
     `execution_id=%s` using `self.execution_id`.
3. **Read transparently in services and transport (`RequestService`, `HTTPClient`)**:
   - Both modules call `execution_id_or_dash()` directly from the active `ContextVar`, keeping
     `ExecuteRequestProtocol` and `HTTPClientProtocol` signatures unchanged.
   - Direct calls outside an active `execution_context` (for example isolated unit tests) cleanly
     emit `execution_id=-`.
4. **Correlate UI callbacks (`TabsPresenterWorkerHandlers`)**:
   - `_on_request_finished` and `_on_script_output` accept optional `execution_id: str | None = None`
     and resolve the identifier in order: explicit signal argument → `tab.worker.execution_id` (on
     `_on_request_finished`) → `tab._execution_id` → active `execution_context` → `"-"`.
   - `coerce_execution_id` (`tabs_presenter_worker.py`) normalizes non-`str` and blank values to
     `None` so mock workers never leak `<MagicMock ...>` into logs.

#### Formatting contract and `TD-12` boundary (20 in-scope events)

- **19 `execution_id=%s` events** emit `execution_id=<16-hex>` when bound and `execution_id=-` when
  invoked unbound:
  - `tabs_presenter`: `request_send_initiated`, `request_stop_requested`.
  - `tabs_presenter_worker`: `request_finished`, `script_output`, `stale_worker_cleared`.
  - `core/qt/worker`: `worker_stop_requested`, `worker_run_started`, `worker_run_completed`,
    `RequestWorker unexpected error: %s` (`TD-6`-retained `ERROR`).
  - `core/request_service`: `retry_policy_resolved`, `http_attempt`, `retryable_status`,
    `retry_backoff`, `history_masking_applied`, `history_entry_recorded`.
  - `core/http_client`: `dot_path_segment_rejected` / `blank_path_segment_rejected` (`TD-6`-retained
    `ERROR`, single call site), `sse_stream_detected`, `response_body_truncated`, `request_complete`.
- **1 characterization-preserving exception (`script_output_ignored`, `WARNING`)**: uses
  `execution_id_suffix(resolved_eid)` so bound GUI sends and active contexts emit
  `script_output_ignored reason=invalid_error_type type=<type> execution_id=<eid>`, while direct
  unbound calls omit the suffix (`""`) to preserve exact-message regression tests
  (`tests/test_tabs_presenter.py`).
- **Excluded `TD-12` (`PYPOST-1669`) and pre-mint events (17 event names / 21 call sites)**:
  `request_send_rejected` (pre-mint teardown gate), `request_cancelled`, `request_error`,
  `script_error`, `worker_run_cancelled`, `retryable_error`, `retry_cancelled_during_backoff`,
  `retry_loop_invariant_failed`, `history_record_failed`, `retry_exhausted`,
  `request_execution_failed`, `yaml_to_json_conversion_failed`,
  `template_integer_conversion_failed`, `http_request_aborted_by_cancellation`,
  `http_request_timed_out`, `http_connection_failed`, and `http_request_failed` do **not** emit
  `execution_id` in `PYPOST-1743`. Enriching those failure, timeout, and cancellation events belongs
  to `PYPOST-1669` (`TD-12`), which reuses the active `execution_context` bound in
  `RequestWorker.run()` and `tab._execution_id`.

### MCP worker IPC and supervisor chain (PYPOST-1744)

Process-mode MCP workers run in headless `spawn` subprocesses that share neither memory nor
`contextvars` with the parent application. `PYPOST-1744` propagates `execution_id` and
`instance_id` bidirectionally across the IPC pipe without bumping `MSG_V` or importing `PySide6`:

1. **Additive optional `execution_id` on `MSG_V = 1` envelopes (`pypost/core/mcp_worker_ipc.py`)**:
   - Keeps `MSG_V = 1` and `SUPPORTED_MSG_VERSIONS = frozenset({1})`.
   - `make_message(msg_type, *, execution_id: str | None = None, **payload)` attaches
     `"execution_id"` (`EXECUTION_ID_FIELD`) only when `execution_id` is a non-blank string
     (stripped). When `None` or whitespace-only, the key is omitted completely so legacy envelopes
     and characterization assertions remain unchanged.
   - `message_execution_id(message)` extracts and strips a non-empty string `"execution_id"` from a
     decoded IPC envelope, returning `None` when absent, non-`str`, or blank.
2. **Supervisor minting, IPC propagation, and monitor-loop correlation (`pypost/core/mcp_process_supervisor.py`)**:
   - `_WorkerRecord.execution_id: str | None = None` tracks the active worker generation's 16-hex
     identifier.
   - **Generation minting**: `spawn_worker` mints a fresh 16-hex token via `new_execution_id()`
     before `process.start()`; `_spawn_restart_process` mints a distinct fresh token inside its
     `else:` branch **after** `process.start()` succeeds, so a failed restart spawn preserves the
     prior `record.execution_id` (and preserves exact unbound error strings when `None`).
   - **Outbound IPC envelopes**: `START` (both initial spawn and restart) carries both `instance_id`
     and `execution_id`; runtime `UPDATE_TOOLS` and `UPDATE_VARIABLES` carry
     `get_execution_id() or new_execution_id()`; `HEARTBEAT` and `STOP` carry `record.execution_id`.
   - **Inbound IPC demux (`_apply_ipc_message`)**: resolves `msg_eid = message_execution_id(message)`
     falling back to `record.execution_id`, emits `execution_id=%s` (`execution_id_or_dash`) on
     `mcp_worker_started`, `mcp_worker_start_failed`, `mcp_worker_ipc_ack`, `mcp_worker_ipc_error`,
     `mcp_worker_heartbeat_pong`, and `mcp_worker_heartbeat_pong_mismatch`, and wraps `on_activity`
     for `ACTIVITY_RECORDED` in `with optional_execution_context(msg_eid or record_eid):` (also
     correlating `mcp_worker_activity_decode_failed` and `mcp_worker_activity_callback_failed`).
   - **Monitor-loop and stop/restart helpers**: use `execution_id_suffix(record.execution_id)`
     (`+0 CC / +0 ND` across complexity-capped monitor helpers), appending `" execution_id=<eid>"`
     when bound and `""` when `record.execution_id is None` to preserve exact-string
     characterization assertions. The two deferred `exit_slot.log` templates in
     `_handle_heartbeat_timeout` (`mcp_worker_restart_scheduled` with `reason=heartbeat_timeout`)
     and `_fail_heartbeat_timeout` (`mcp_worker_restart_exhausted`) append
     `execution_id_suffix(record.execution_id).replace("%", "%%")` to the format string so the final
     `%s` stays `exitcode` for frozen `_reap_condemned`.
3. **Headless worker dispatch, uvicorn thread, and log sites (`pypost/core/mcp_worker_process.py`)**:
   - `_WorkerSession` stores `self.instance_id` and `self.execution_id` from `START` via
     `_record_start_identity` and dispatches every version-validated IPC handler through
     `_dispatch_with_context`, which wraps execution in
     `with optional_execution_context(message_execution_id(message) or self.execution_id):` with
     guaranteed `ContextVar` reset in `finally`.
   - Worker replies (`ACK`, `WORKER_ERROR`, `HEARTBEAT_PONG`, `EXITED`, and `ACTIVITY_RECORDED`)
     forward `execution_id=get_execution_id()`; pre-loop/fatal `START_FAILED` and `WORKER_ERROR`
     forward `self.execution_id`.
   - `_uvicorn_args` returns the legacy 5-tuple `(impl, host, port, stop_flag, send)` when both
     `self.instance_id` and `self.execution_id` are `None` (preserving strict 5-parameter test
     hooks), and returns the 7-tuple `(..., self.instance_id, self.execution_id)` once either is
     bound.
   - `_run_uvicorn` accepts optional trailing `instance_id: str | None = None, execution_id: str | None = None`,
     binds `with optional_execution_context(execution_id):` on the serving thread, forwards
     `execution_id=execution_id` on `STARTED` / `START_FAILED`, and emits Epic AC-3
     `mcp_worker_start_failed instance_id=%s execution_id=%s` on non-`OSError` startup exceptions.
   - **4 updated worker log sites** emit both `instance_id` (`_instance_id_label`, `"-"` when
     unbound) and `execution_id` (`execution_id_or_dash`, `"-"` when unbound):
     - Epic AC-3 `ERROR` events: `mcp_worker_start_failed` (`_run_uvicorn`) and
       `mcp_worker_update_tools_failed` (`_WorkerSession._handle_update_tools`, logs exception
       class name only).
     - `DEBUG` events: `mcp_worker_variables_updated` (scalar `variable_count` and `hidden_count`
       only — never variable names or secret values) and `mcp_worker_template_service_initialized`
       (`server_type=local|proxy`).
   - **4 pinned worker log sites left unchanged**: `mcp_worker_fatal` (`worker_main`), pre-trust
     `mcp_worker_ipc_version_rejected` (`_reject_version`), and both
     `mcp_worker_debug_opcode_rejected` sites (`_handle_debug_abort`, `_handle_debug_hang`).
   - The [MCP tool-call chain](#mcp-tool-call-chain-pypost-1746) uses `ACTIVITY_RECORDED`
     to carry each call's ID back to the supervisor.

### Git library operations and subprocess spawns (PYPOST-1745)

End-to-end `execution_id` correlation across `LibraryManagerService`
(`pypost/core/library_manager_service.py`) and `GitLibraryService` (`pypost/core/git_service.py`)
links facade entry points, nested Git helpers, spawned `git` OS subprocesses, and cross-thread
process-tree termination without changing `LibraryManagerProtocol` or importing `PySide6`:

1. **Facade entry-point context wrapping (`LibraryManagerService._library_operation_context`)**:
   - Private context manager `_library_operation_context(self, operation: str, library_id: str)`
     wraps `ensure_execution_context() as eid` across all **10** public entry points — `inspect`,
     `status`, `clone`, `check_dirty`, `list_branches`, `pull`, `commit`, `push`, `switch_branch`,
     and `delete` — and emits
     `DEBUG library_operation_started operation=%s library_id=%s execution_id=%s` with the closed
     operation literal, opaque `library_id`, and active 16-hex `execution_id`.
   - `ensure_execution_context()` guarantees deterministic `ContextVar` token reset in `finally`,
     so nested calls share one outer `execution_id` while consecutive operations mint distinct
     identifiers.
2. **Git service operation wrapping (`GitLibraryService`)**:
   - All **19** public Git operations wrap their execution in `with ensure_execution_context():` —
     **12** primary operations (`check_dirty`, `discover_manifest`, `clone`, `fetch`, `pull`,
     `status`, `list_branches`, `checkout`, `commit`, `push`, `delete_library`,
     `delete_library_at`) and **7** path-aware `*_at` delegates (`commit_at`, `push_at`,
     `check_dirty_at`, `status_at`, `pull_at`, `checkout_at`, `list_branches_at`).
   - Nested calls inside a managed library operation (for example `LibraryManagerService.clone` →
     `GitLibraryService.clone` → `discover_manifest`, or `pull` / `checkout` → `check_dirty`, or
     `*_at` delegates) automatically share the active outer `execution_id`; direct standalone calls
     mint their own fresh 16-hex identifier and reset it in `finally`. Direct unbound calls to
     internal helpers emit `execution_id=-` via `execution_id_or_dash()`.
3. **Subprocess spawn logging and cross-thread cancellation (`_run_git`, `_terminate_process_tree`)**:
   - On the spawning thread before `subprocess.Popen`, `_run_git` captures
     `subcommand = args[0] if args else "unknown"` (always a Git verb such as `clone`, `fetch`,
     `pull`, `status`, or `push` — never raw URLs, credentials, or commit text) and
     `eid = execution_id_or_dash()`.
   - Immediately after `subprocess.Popen` succeeds and before registering `_on_cancel`, `_run_git`
     emits Epic AC-4 `DEBUG git_subprocess_spawned subcommand=%s pid=%s execution_id=%s`.
   - Because `_on_cancel` callbacks may run on a different OS thread where Python `contextvars` do
     not propagate, both `_on_cancel` and `subprocess.TimeoutExpired` pass the captured `eid`
     explicitly into `_terminate_process_tree(proc, execution_id=eid)`. `_terminate_process_tree`
     resolves `eid = execution_id_or_dash(execution_id)` across all 3 termination log sites
     (`git_process_tree_terminated` for `escalated=False` / `escalated=True` and
     `git_process_tree_kill_escalated`), preventing `"-"` fallback or cancelling-thread context
     bleed.
4. **Formatting contract and `TD-12` boundary (39 in-scope sites vs. 13 excluded sites)**:
   - **39 in-scope enriched sites** (2 new `DEBUG` sites + 37 existing sites; 100% lazy `%`
     formatting, zero log-level changes, `sanitize_git_url(url)` preserved, zero auth credentials
     or commit messages logged):
     - `library_manager_service.py` (**3** sites): `library_operation_started` (new `DEBUG`),
       `library_manager_get_connection_lookup` (`DEBUG`), and `library_clone_cleanup_skipped`
       (`WARNING`).
     - `git_service.py` (**36** sites): `git_subprocess_spawned` (new `DEBUG`, Epic AC-4),
       `git_binary_not_found` (`TD-6`-retained `ERROR`), `git_process_tree_terminated` (2 `DEBUG`
       sites), `git_process_tree_kill_escalated` (`WARNING`), `git_check_dirty_started`,
       `git_check_dirty_skipped_no_repo`, `git_dirty_tree_detected`, `git_dirty_tree_clean`,
       `git_manifest_discovery_started`, `git_manifest_discovered`, `git_manifest_not_found` (2
       sites), `git_clone_started`, `git_clone_destination_not_empty`,
       `git_clone_force_clearing_destination`, `git_clone_success`, `git_fetch_started`,
       `git_fetch_success`, `git_pull_started`, `git_pull_blocked_dirty_tree`, `git_pull_success`,
       `git_status_started`, `git_status_completed`, `git_list_branches_started`,
       `git_list_branches_completed`, `git_checkout_started`, `git_checkout_blocked_dirty_tree`,
       `git_checkout_success`, `git_commit_started`, `git_commit_success`, `git_push_started`,
       `git_push_success`, `git_library_deleted` (2 sites: `delete_library` and
       `delete_library_at`), and `git_library_delete_skipped_not_found`.
   - **Excluded `TD-12` (`PYPOST-1669`) boundary (13 call sites untouched)**:
     - `library_manager_service.py` (**4** sites): `library_manager_list_connections_cancelled`,
       `library_manager_get_connection_cancelled`, `library_manager_read_manifest_cancelled`, and
       `library_clone_cleanup_failed`.
     - `git_service.py` (**9** sites): `git_command_cancelled`, `git_command_timeout`,
       `git_status_check_failed`, `git_clone_cancelled`, `git_clone_failed`, `git_fetch_failed`,
       `git_pull_failed`, `git_list_branches_failed`, and `git_checkout_failed`.
     - These 13 failure, timeout, and cancellation sites do **not** emit `execution_id` in
       `PYPOST-1745`. Because their enclosing operations already execute inside
       `ensure_execution_context()`, `PYPOST-1669` (`TD-12`) can enrich them directly via
       `execution_id_or_dash()` without adding new context plumbing.
   - `execution_id` is never attached as a Prometheus metric label (high cardinality); Git failure
     counters belong to `PYPOST-1662` (`TD-5`).

### MCP tool-call chain (PYPOST-1746)

To follow one HTTP tool call, take the `execution_id` from `mcp_tool_call_started` and search
for it on `http_attempt`, `request_complete` and `mcp_activity_recorded`. For a validation
failure, look for `mcp_argument_validation_failed` and the activity with
`outcome=validation_error`. An unknown tool or a cancellation in the queue can leave only
the start event. Unknown tools use `-` for the name, transport and method.

1. **Bind before queueing.** `MCPServerImpl.call_tool` enters `with execution_context():`
   before acquiring the semaphore. Each invocation gets a fresh 16-hex ID, even inside a
   worker with its own generation ID. The context manager restores the previous binding in
   `finally` on success, error or cancellation. Concurrent calls stay isolated.
2. **Cross the thread pool.** Starlette's `run_in_threadpool` uses AnyIO to copy the calling
   task's context into the synchronous worker. `RequestService`, `HTTPClient` and
   `execute_websocket_probe` can read it without protocol changes. Changes in the thread do
   not propagate back. HTTP failure, timeout and cancellation logs remain under
   `PYPOST-1669` (`TD-12`).
3. **Record activity.** `McpActivityEntry.execution_id: str | None = None` is optional.
   `new_call_tool()` uses a non-blank explicit ID or inherits the active ID. `to_dict()`
   includes the field. `from_dict()` strips strings and treats missing, blank or non-string
   values as `None` for compatibility with older senders. `mcp_activity_recorded` uses the
   entry ID first, then the active ID, then `-`.
4. **Return to the parent.** In process mode the worker sends the serialized entry and the
   active call ID on the `MSG_V = 1` `ACTIVITY_RECORDED` envelope. The supervisor binds the
   envelope ID during the callback, falling back to the worker generation ID for legacy
   messages. Use the entry ID to distinguish calls handled by the same worker.

The [six dispatch events](#mcp-tool-call-dispatch-and-observability-pypost-1746) and
`mcp_activity_recorded` share this field. The initialization message
`MCPServerImpl: using injected TemplateService` and `mcp_activity_cleared` are outside the call.
Log registered names, counts and types only. Never log argument values, defaults, environment
values or credentials. Keep IDs out of metric labels.

If child DEBUG or INFO events are missing, check the worker's logging threshold. By default
`worker_main` configures WARNING. The parent can still record forwarded activity. The spawn
test in `tests/test_mcp_tool_call_execution_id_propagation.py` installs a DEBUG file handler
before entering `worker_main` to check both processes without changing production settings.

### Cross-boundary propagation rules

Because Python `contextvars` do not cross OS threads or spawned processes automatically, callers
must follow the propagation rule matching each boundary:

| Boundary | Propagation mechanism | Rules and hygiene |
| --- | --- | --- |
| **Same-thread sync and async calls** | Process-local `ContextVar[str \| None]` (`_current_execution_id`) | Propagates automatically down synchronous stacks and within an `asyncio` task without changing `@runtime_checkable` protocol signatures (`ExecuteRequestProtocol`, `HTTPClientProtocol`). Layered facades/services join via `ensure_execution_context()`. Concurrent `asyncio.gather` tasks stay isolated; `try...finally` token resets prevent bleeding across recycled tasks. |
| **Async coroutine → threadpool** | `starlette.concurrency.run_in_threadpool` (AnyIO `to_thread.run_sync`) | AnyIO snapshots the caller's context via `contextvars.copy_context()` automatically (one-way). Offloaded synchronous work reads the caller's active `execution_id` directly; nested overrides inside the worker thread never leak back to the parent coroutine. |
| **Qt `QThread` and signal callbacks** | Explicit handoff + closure/attribute capture | `PySide6.QtCore.QThread.start()` does not inherit `contextvars`. Pass `execution_id` explicitly into the worker constructor/attribute and wrap `run()` in `execution_context(eid)`. Capture `execution_id` explicitly in Qt signal closures or on the owning tab/worker attribute when handling completion/error callbacks on the UI thread. |
| **Standard OS threads (`threading.Thread`)** | Explicit thread argument + entry bind | `threading.Thread.start()` does not inherit `contextvars`. Pass `execution_id` explicitly to the thread target and bind it with `execution_context(eid)` or `optional_execution_context(eid)` at thread entry. |
| **Multiprocessing `spawn` & IPC pipes** | Optional additive `"execution_id"` on `MSG_V = 1` envelopes | Spawned subprocesses share no memory or `contextvars`. Carry `"execution_id"` as an optional additive field on `MSG_V = 1` `multiprocessing.Pipe` envelopes (omitted when `None` for legacy compatibility) and on forwarded `McpActivityEntry` records; bind on receipt via `optional_execution_context(eid)`. |

### Downstream reuse and non-goals

- **Downstream failure/timeout/cancel enrichment (`PYPOST-1669` / `TD-12`)**: HTTP- and Git-chain
  failure, timeout, and cancellation log enrichment reuses `pypost/core/execution_context.py`
  verbatim rather than introducing parallel correlation identifiers or helpers.
- **Non-goal — no distributed tracing**: `execution_id` is a lightweight correlation token for
  structured plain-text logs and local IPC envelopes. Distributed tracing — OpenTelemetry traces
  and spans, W3C `traceparent` propagation, and external tracing exporters — is explicitly out of
  scope.

## Domain Event Catalog

Inventory date: 2026-07-14 (~330 `logger.*` calls across 47 modules). Events are grouped by
functional domain. **Level** is the typical level; some events log at multiple levels in
different call sites.

### Application lifecycle

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `app_startup` | INFO | — | `main` |
| `app_shutdown` | INFO | — | `main` |
| `log_level_applied` | INFO | `level` | `main` |
| `template_service_created` | INFO | `id` | `main` |
| `storage_created` | INFO | `id`, `encryption_applied` | `main` |
| `request_manager_created` | INFO | `id` | `main` |
| `history_manager_created` | INFO | `id` | `main` |
| `mcp_manager_created` | INFO | `id` | `main` |
| `alert_manager_created` | INFO | `log_path`, `webhook_url_set` | `main` |
| `main_window_initialized` | INFO | — | `ui/main_window` |
| `main_window_ui_ready` | INFO | — | `ui/main_window` |
| `main_window_exit_requested` | INFO | — | `ui/main_window` |
| `main_window_exit_storage_idle` | INFO | `completed` | `ui/main_window` |
| `settings_applied` | INFO | `font_size`, `indent_size`, `request_timeout` | `ui/main_window` |
| `agent_session_started` | INFO | `offscreen`, `ready_timeout_s`, `metrics_port`, `config_dir`, `data_dir` | `agent/lifecycle` |
| `agent_session_ready` | INFO | `ready_ms`, `launch_ms`, `metrics_port` | `agent/lifecycle` |
| `agent_session_ready_timeout` | WARNING | `ready_timeout_s`, `waited_ms`, `metrics_port` | `agent/lifecycle` |
| `agent_session_shutdown_started` | INFO | `metrics_port`, `started` | `agent/lifecycle` |
| `agent_session_shutdown_completed` | INFO | `shutdown_ms`, `metrics_port` | `agent/lifecycle` |
| `agent_session_mcp_stop_failed` | ERROR | exception | `agent/lifecycle` |
| `agent_session_handle_exit_failed` | ERROR | exception | `agent/lifecycle` |
| `agent_session_window_close_failed` | ERROR | exception | `agent/lifecycle` |
| `agent_session_metrics_stop_failed` | ERROR | exception | `agent/lifecycle` |
| `agent_session_temp_cleanup_failed` | ERROR | exception | `agent/lifecycle` |
| `agent_session_failure_dump_hook_failed` | WARNING | `error` | `agent/lifecycle` |
| `ui_snapshot_captured` | DEBUG | `node_count`, `named_count`, `duration_ms` | `agent/ui_snapshot` |
| `ui_action_applied` | DEBUG | `primitive`, `widget_id`, `outcome`, `duration_ms` (+ `via_key_clicks` for fill) | `agent/ui_actions` |
| `ui_wait_settled` | DEBUG | `condition`, `waited_ms`, `timeout_s` | `agent/ui_wait` |
| `ui_wait_timeout` | DEBUG | `condition`, `waited_ms`, `timeout_s` | `agent/ui_wait` |
| `agent_e2e_seed_completed` | INFO | `data_dir`, ids, counts | `fixtures/agent_e2e_seed` |
| `agent_e2e_seed_failed` | ERROR | `data_dir`, exception | `fixtures/agent_e2e_seed` |
| `agent_e2e_fixture_ready` | INFO | `mode=blank\|seeded` | `_pytest_plugins/agent_e2e` |
| `agent_e2e_http_stub_installed` | INFO | `name` (catalog, `url_router`, or custom) | `fixtures/agent_e2e_http` |
| `agent_e2e_failure_artifacts_written` | INFO | `path`, `nodeid` | `fixtures/agent_e2e_failure` |
| `agent_e2e_failure_artifacts_failed` | WARNING | `nodeid`, `error` | `fixtures/agent_e2e_failure` |
| `*_source` | DEBUG | `source=injected\|new` | composition-root injectors |

### Agent-UI attach IPC (PYPOST-1207)

Local AF_UNIX attach host/client for the agent-UI sidecar. Logging-only
(no Prometheus). See [agent_ui_actions_mcp.md](agent_ui_actions_mcp.md).

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `agent_ui_attach_host_lifecycle` | INFO/ERROR | `action`, `endpoint` (+ `error`) | `main` |
| `agent_ui_attach_host_started` | INFO | `endpoint` | `agent/attach_ipc` |
| `agent_ui_attach_host_stopped` | INFO | `endpoint` | `agent/attach_ipc` |
| `agent_ui_attach_host_start_failed` | ERROR | `endpoint`, `error` | `agent/attach_ipc` |
| `agent_ui_attach_client_accepted` | INFO | `endpoint`, `peers` | `agent/attach_ipc` |
| `agent_ui_attach_client_closed` | INFO | `endpoint`, `peers` | `agent/attach_ipc` |
| `agent_ui_attach_handshake_ok` | INFO | `endpoint`, `version` | `agent/attach_ipc` |
| `agent_ui_attach_handshake_rejected` | WARNING | `endpoint`, `version`, `expected_version` | `agent/attach_ipc` |
| `agent_ui_attach_detach_received` | INFO | `endpoint` | `agent/attach_ipc` |
| `agent_ui_attach_bound` | INFO | `endpoint` | `agent/attach_ipc` |
| `agent_ui_attach_detached` | INFO | `endpoint` | `agent/attach_ipc` |
| `agent_ui_attach_bind_failed` | WARNING | `endpoint`, `reason`, `error` | `agent/attach_ipc` |
| `agent_ui_attach_unknown_op` | WARNING | `endpoint`, `op` | `agent/attach_ipc` |
| `agent_ui_attach_ui_dispatch` | DEBUG | `op`, `widget_id`, `in_current_tab` | `agent/attach_ipc` |
| `agent_ui_attach_ui_failed` | INFO | `op`, `widget_id`, `error` | `agent/attach_ipc` |
| `agent_ui_attach_ui_timeout` | WARNING | `op`, `widget_id` | `agent/attach_ipc` |
| `agent_ui_mcp_attach_starting` | INFO | `endpoint` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_attach_ready` | INFO | `endpoint` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_attach_failed` | ERROR | `endpoint`, `error` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_attach_ended` | INFO | `endpoint` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_http_starting` | INFO | `host`, `port` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_http_listening` | INFO | `endpoint` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_http_failed` | ERROR | exception | `agent/ui_actions_mcp` |
| `agent_ui_mcp_http_stop_timeout` | ERROR | `endpoint` | `agent/ui_actions_mcp` |
| `agent_ui_mcp_http_stopped` | INFO | `endpoint` | `agent/ui_actions_mcp` |

Agent session contract and ready-gate semantics:
[agent_lifecycle.md](agent_lifecycle.md). Packaging fixtures emit
`agent_e2e_fixture_ready` after ready ([agent_e2e.md](agent_e2e.md));
caplog proof for blank/seeded modes lives in
`tests/test_agent_e2e_packaging_logs.py` (PYPOST-867, mocked unit) and
`tests/test_agent_e2e_session_ready_logs.py` (PYPOST-899, live offscreen
smoke). HTTP stubs emit
`agent_e2e_http_stub_installed`
([agent_e2e_http.md](agent_e2e_http.md)); caplog proof for the install
event lives in `tests/test_agent_e2e_http_stub_logs.py` (PYPOST-870);
failure dumps emit
`agent_e2e_failure_artifacts_written` /
`agent_e2e_failure_artifacts_failed`
([agent_e2e_failure_artifacts.md](agent_e2e_failure_artifacts.md)); lifecycle
logs `agent_session_failure_dump_hook_failed` when the optional dump hook
raises a best-effort type (`DUMP_BEST_EFFORT_ERRORS` in
`pypost/agent/e2e_dump_errors.py`, PYPOST-914 / PYPOST-960;
aligned with dump helper PYPOST-876) — caplog proof in
`tests/test_agent_e2e_failure_artifacts.py` (PYPOST-912); unexpected hook
errors propagate (PYPOST-914); compose
with `agent_session_*` / `agent_e2e_seed_*`. Snapshot capture contract:
[ui_snapshot.md](ui_snapshot.md) (`ui_snapshot_captured` logs scalars only —
never the tree or values). UI action contract:
[ui_actions.md](ui_actions.md) (`ui_action_applied` logs scalars only — never
fill text, option labels, or key payloads). Settle waits:
[ui_wait.md](ui_wait.md) (`ui_wait_settled` / `ui_wait_timeout` — timing
scalars only; diagnostics live on `UiWaitTimeoutError`). The forced
product-dialog companion directly locks DEBUG `ui_wait_timeout` on logger
`pypost.agent.ui_wait` with stable `condition=forced_dialog_settle_timeout`; see
[agent_dialog_settle.md](agent_dialog_settle.md#forced-timeout-debug-contract-pypost-968).

### Configuration and settings

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `config_directory_create_failed` | ERROR | `path`, `error` | `config_manager` |
| `config_load_failed` | ERROR | `path`, `error` | `config_manager` |
| `config_save_failed` | ERROR | `path`, `error` | `config_manager` |
| `bind_address_settings_validation_failed` | WARNING | `field`, `reason` | settings UI |
| `retryable_codes_settings_validation_failed` | WARNING | `reason` | settings UI |
| `settings_encryption_verify_started` | INFO | — | encryption settings |
| `settings_encryption_*_started` | INFO | operation name | encryption settings |
| `settings_encryption_*_completed` | INFO | operation, counts | encryption settings |
| `settings_encryption_*_cancelled` | INFO | operation | encryption settings |
| `settings_encryption_migration_worker_failed` | ERROR | `error` | encryption settings |

### HTTP requests and retries

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `request_send_initiated` | INFO | `method`, `url`, `request_id`, `execution_id` | `tabs_presenter` |
| `request_stop_requested` | INFO | `method`, `url`, `execution_id` | `tabs_presenter` |
| `request_finished` | INFO | `method`, `status_code`, `elapsed_time`, `size`, `execution_id` | `tabs_presenter_worker` |
| `request_cancelled` | INFO | `category` or `error_msg` | worker |
| `request_error` | ERROR | `category`, `message`, `detail` | worker |
| `request_execution_failed` | ERROR | `method`, `url`, `category`, `detail` | `request_service` |
| `http_attempt` | DEBUG | `method`, `url`, `attempt`, `max_retries`, `execution_id` | `request_service` |
| `retry_policy_resolved` | DEBUG | `method`, `url`, `source`, `max_retries`, `execution_id` | `request_service` |
| `retry_backoff` | DEBUG | `method`, `url`, `attempt`, `wait_seconds`, `execution_id` | `request_service` |
| `retry_cancelled_during_backoff` | DEBUG | `method`, `url`, `attempt` | `request_service` |
| `retryable_status` | WARNING | `method`, `url`, `status`, `attempt`, `max_retries`, `execution_id` | `request_service` |
| `retryable_error` | WARNING | `method`, `url` (template), `category`, `attempt`, `max_retries`, `error` (sanitized) | `request_service` |
| `retry_exhausted` | WARNING | `method`, `url` (template), `request_name`, `retries`, `error` (sanitized) | `request_service` |
| `retry_loop_invariant_failed` | ERROR | `method`, `url`, `max_retries` | `request_service` |
| `request_complete` | DEBUG | `method`, `status`, `elapsed_ms`, `size`, `execution_id` | `http_client` |
| `response_body_truncated` | WARNING | `method`, `url` (sanitized), `max_bytes`, `execution_id` | `http_client` |
| `sse_stream_detected` | DEBUG | `method`, `url` (sanitized), `content_type`, `execution_id` | `http_client` |
| `http_connection_failed` | ERROR | `method`, `url` | `http_client` |
| `http_request_timed_out` | ERROR | `method`, `url` | `http_client` |
| `http_request_failed` | ERROR | `method`, `url`, `detail` | `http_client` |
| `yaml_to_json_conversion_failed` | ERROR | `method`, `url`, `detail` | `http_client` |
| `template_integer_conversion_failed` | ERROR | `method`, `url` (origin-only) | `http_client` |
| `dot_path_segment_rejected` | ERROR | `method`, `url` (origin-only), `execution_id` | `http_client` |
| `blank_path_segment_rejected` | ERROR | `method`, `url` (origin-only), `execution_id` | `http_client` |
| `worker_run_started` | DEBUG | `method`, `url`, `request_id`, `execution_id` | `qt/worker` |
| `worker_run_completed` | DEBUG | `method`, `url`, `stopped`, `execution_id` | `qt/worker` |
| `worker_run_cancelled` | DEBUG | `method`, `url` | `qt/worker` |
| `worker_stop_requested` | DEBUG | `method`, `url`, `execution_id` | `qt/worker` |
| `RequestWorker unexpected error` | ERROR | exception message, `execution_id` (legacy `TD-6`-retained shape) | `qt/worker` |
| `script_output` | DEBUG | `tab_id`, `line`, `execution_id` | `tabs_presenter_worker` |
| `script_output_ignored` | WARNING | `reason=invalid_error_type`, `type`, optional `execution_id` (`execution_id_suffix`) | `tabs_presenter_worker` |
| `script_error` | WARNING | `tab_id`, `error` | worker |
| `stale_worker_cleared` | DEBUG | `method`, `url`, `execution_id` | `tabs_presenter_worker` |

All rows listing `execution_id` above (plus `history_entry_recorded` and `history_masking_applied`
in [History](#history) — 20 call sites total) emit `execution_id=<16-hex>` on bound sends and
`execution_id=-` when unbound, except `script_output_ignored`, which uses `execution_id_suffix` to
omit the suffix on direct unbound calls. Failure, timeout, and cancellation rows without
`execution_id` (`request_cancelled`, `request_error`, `request_execution_failed`,
`retry_cancelled_during_backoff`, `retryable_error`, `retry_exhausted`,
`retry_loop_invariant_failed`, `http_connection_failed`, `http_request_timed_out`,
`http_request_failed`, `yaml_to_json_conversion_failed`, `template_integer_conversion_failed`,
`worker_run_cancelled`, `script_error`, plus `http_request_aborted_by_cancellation` and pre-mint
`request_send_rejected`) remain untouched for `PYPOST-1669` (`TD-12`). See
[GUI HTTP send chain (PYPOST-1743)](#gui-http-send-chain-pypost-1743).

### Collections and persistence

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `apply_loaded_collections_completed` | INFO | `collection_count`, `request_count` | `request_manager` |
| `delete_request_started` | INFO | `request_id` | `request_manager` |
| `delete_request_succeeded` | INFO | `request_id`, `collection_id` | `request_manager` |
| `delete_request_not_found` | WARNING | `request_id` | `request_manager` |
| `delete_collection_started` | INFO | `collection_id` | `request_manager` |
| `delete_collection_succeeded` | INFO | `collection_id`, `collection_name` | `request_manager` |
| `rename_request_succeeded` | INFO | `request_id`, `new_name` | `request_manager` |
| `rename_collection_succeeded` | INFO | `collection_id`, `new_name` | `request_manager` |
| `collection_item_delete_*` | INFO/WARNING/ERROR | `item_type`, `item_id`, … | tree actions |
| `collection_item_rename_*` | INFO/WARNING/ERROR | `item_type`, `item_id`, `new_name`, … | tree actions |
| `collection_export_selected` | INFO | `item_type`, `item_id` | tree actions (menu only) |
| `collection_export_no_selection` | WARNING | — | export actions |
| `collection_export_failed` | WARNING | `reason` | export actions |
| `collection_export_completed` | INFO | `collection_name`, `request_count`, `path` | export actions |
| `collection_request_opened` | INFO | `request_id`, `request_name` | collections presenter |
| `collection_storage_async_load_dispatched` | INFO | — | async loader |
| `collection_storage_async_load_failed` | ERROR | `error` | async loader |
| `collection_storage_gateway_*` | DEBUG/INFO/WARNING | load lifecycle; finish wait timeout | storage gateway |
| `collection_storage_worker_*` | DEBUG/ERROR | `count`, `error` | storage worker |
| `storage_data_dir_create_failed` | ERROR | `path`, `error` | `storage` |
| `storage_load_failed` | ERROR | `path`, `error` | `storage` |
| `storage_save_failed` | ERROR | `path`, `error` | `storage` |
| `storage_collection_migrated` | INFO | path details | `storage` |
| `storage_encryption_config_applied` | INFO | encryption settings | `storage` |

### Environments

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `load_environments_completed` | INFO | `count` | env presenter |
| `load_environments_failed` | ERROR | `error` | env presenter |
| `environment_deleted` | INFO | `env_name` | env list widget |
| `environment_renamed` | INFO | old/new names | env list widget |
| `environment_copied` | INFO | source/target | env list widget |
| `env_manager_dialog_opened` | INFO | `current_env` | env presenter |
| `env_selected` | INFO | index, name | env presenter |
| `env_deselected` | INFO | `index` | env presenter |
| `env_variable_deleted` | INFO | variable name | env variables widget |
| `env_variable_moved` | INFO | reorder details | env variables widget |
| `env_hidden_flag_changed` | INFO | variable, flag | env variables widget |
| `variable_set_in_env` | INFO | env, name | env presenter |
| `variable_set_request_no_env_selected` | WARNING | — | env presenter |
| `environment_storage_gateway_*` | DEBUG/INFO/WARNING | op, count, elapsed | env gateway |
| `environment_storage_worker_*` | DEBUG/ERROR | op, count, error | env worker |
| `save_environments_completed` | INFO | count | env adapter |
| `save_environments_replace_failed` | ERROR | details | env adapter |

### Encryption and key material

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `encryption_migration_verify_started` | INFO | — | `encryption_migration` |
| `encryption_migration_verify_completed` | INFO/WARNING | `success` | `encryption_migration` |
| `encryption_migration_operation_started` | INFO | operation | `encryption_migration` |
| `encryption_migration_operation_completed` | INFO | counts | `encryption_migration` |
| `encryption_migration_decrypt_failed` | ERROR | `detail` | `encryption_migration` |
| `encryption_migration_worker_started` | INFO | `operation` | migration worker |
| `encryption_key_unavailable` | ERROR | `reason` | `key_provider` |
| `key_source_chain_active_attempt` | INFO | `sources` | `key_sources/chain` |
| `key_source_chain_active_resolved` | DEBUG/INFO | `source`, `key_id` | `key_sources/chain` |
| `key_source_chain_active_fallback` | WARNING | source chain | `key_sources/chain` |
| `env_encryption_key_resolved` | DEBUG | `source`, `key_id` | `key_sources/env` |
| `keyring_encryption_key_match` | DEBUG | `key_id` | `key_sources/keyring` |
| `secret_store_encryption_key_resolved` | DEBUG | `key_id` | `key_sources/secret_store` |
| `webhook_auth_encrypt_failed` | WARNING | `reason` | `settings_secrets` |
| `webhook_auth_decrypt_failed` | ERROR | `reason` | `settings_secrets` |

### MCP

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `mcp_activity_recorded` | INFO | `operation`, `outcome`, `tool_name`, counts, `http_status`, `duration_ms`, `execution_id` | `mcp_activity_log` |
| `mcp_activity_cleared` | INFO | `count` | `mcp_activity_log` |
| `mcp_server_listening` | INFO | `host`, `port` | `qt/mcp_server` |
| `mcp_server_start_failed` | ERROR/exception | `host`, `port`, `message` | `qt/mcp_server` |
| `mcp_server_unexpected_exit` | WARNING | — | `qt/mcp_server` |
| `mcp_tools_changed` | INFO | `tool_count`, `restarting` | `qt/mcp_server` |
| `mcp_port_still_busy` | WARNING | `host`, `port` | `qt/mcp_server` |
| `mcp_operation_start` | DEBUG | `url`, `operation`, `header_count` | `mcp_client_service` |
| `mcp_operation_success` | DEBUG | `url`, `operation`, `elapsed` | `mcp_client_service` |
| `mcp_operation_failed` | ERROR | `url`, `operation`, `category`, `detail` | `mcp_client_service` |
| `mcp_client_connect_initiated` | INFO | `connection_id` | `mcp_client_presenter` |
| `mcp_client_refresh_initiated` | INFO | `connection_id` | `mcp_client_presenter` |
| `mcp_client_disconnect_initiated` | INFO | `connection_id` | `mcp_client_presenter` |
| `mcp_client_presenter_teardown` | INFO | `connection_id` | `mcp_client_presenter` |
| `mcp_client_list_tools_succeeded` | INFO | `connection_id`, `kind`, `tool_count` | `mcp_client_presenter` |
| `mcp_client_list_rejected` | WARNING | `connection_id`, `kind`, `reason` | `mcp_client_presenter` |
| `mcp_client_list_tools_failed` | ERROR | `connection_id`, `kind` | `mcp_client_presenter` |
| `mcp_client_list_tools_ignored` | DEBUG | `connection_id`, `kind` | `mcp_client_presenter` |
| `mcp_client_outbound_fields_resolved` | DEBUG | `connection_id`, `header_count` | `mcp_client_presenter` |
| `mcp_client_outbound_worker_started` | DEBUG | `generation`, `kind` | `mcp_client_worker` |
| `mcp_client_outbound_worker_unexpected` | ERROR | `generation`, `kind` | `mcp_client_worker` |
| `mcp_client_call_tool_initiated` | INFO | `connection_id`, `kind` | `mcp_client_presenter` |
| `mcp_client_call_tool_succeeded` | INFO | `connection_id`, `kind` | `mcp_client_presenter` |
| `mcp_client_call_tool_failed` | ERROR | `connection_id`, `kind` | `mcp_client_presenter` |
| `mcp_client_call_tool_ignored` | DEBUG | `reason` | `mcp_client_presenter` |

Draft-tab Connect / Refresh / Invoke / Disconnect / teardown log
`connection_id` and (for list outcomes) `kind` / `tool_count` only —
never URL text, header maps, secrets, tool names, or argument payloads,
and never the substring `headers` on INFO. Resolve DEBUG (PYPOST-1167)
logs `header_count` only. Invoke DEBUG ignore uses a `reason` token
(`in_flight`, `not_connected`, `no_selection`, `validation`, `stale`).
`mcp_operation_*` still come from `MCPClientService` (method **MCP** Send
and worker `run`). Outbound counters are `mcp_client_connect_total`,
`mcp_client_list_tools_total`, and `mcp_client_call_tool_total` (not
inbound `mcp_requests_received_total`). See
[mcp_client_draft_tab.md](mcp_client_draft_tab.md).

#### MCP endpoint persistence and lifecycle (PYPOST-1071)

`McpServerSettingsController` (`pypost/ui/mcp_server_controller.py`) owns registry
construction, the persisted `AppSettings.mcp_servers` rows, and per-endpoint lifecycle
commands. Its events answer *what changed on disk*; the runtime half is covered by
`qt/mcp_server` above and by `MCPServerRegistry`'s own `mcp_registry_*` events
(`mcp_registry_start_requested`, `mcp_registry_stop_requested`,
`mcp_registry_reconfigure_rolled_back`, `mcp_registry_status` — all keyed by `instance_id`,
and all but `mcp_registry_status` also by `port`). Ordinary library lifecycle
(PYPOST-1347) also emits registry logger events
`mcp_registry_ordinary_library_collection_unresolved` (DEBUG),
`mcp_registry_refresh_library_environment` (DEBUG; `library_id`, `bundled_library`,
`variable_count`), and `mcp_registry_refresh_library_environment_failed` (WARNING;
`error`). Never log resolved variable maps or secret values.

Every event below is emitted by the `ui/mcp_server_controller` logger.

| Event | Level | Key fields |
| --- | --- | --- |
| `mcp_manager_source` | DEBUG | `source` (`injected\|new`) |
| `mcp_registry_source` | DEBUG | `source` (`injected\|new`) |
| `mcp_persisted_servers_loaded` | INFO | `count`, `enabled_count` |
| `mcp_servers_persist_requested` | INFO | `reason`, `count` |
| `mcp_server_reconfigure_finished` | INFO | `instance_id`, `committed` |
| `mcp_server_activity_unavailable` | DEBUG | `instance_id` |

`reason` is one of `create`, `update`, `remove`, `start`, `stop`, `reconfigure`. The event is
logged **before** the write, because `ConfigManager.save_config` swallows the failure and
reports its own `config_save_failed` ERROR — the adjacent pair identifies which MCP mutation
was lost. Counts only: collection ids, environment ids, hosts and ports never appear in
these messages; `instance_id` is the one opaque identifier permitted, and the registry
already logs it.

#### MCP controls in the environment bar (PYPOST-1071)

`McpControlsPresenter` (`pypost/ui/presenters/mcp_controls_presenter.py`) owns the MCP status
label, buttons and dialogs. These events were emitted by `pypost.ui.presenters.env_presenter`
before the extraction — the event names and message bodies are unchanged, but the **logger
name changed**, so grep expressions and allowlist rules pinned to the old logger must be
repointed.

Every event below is emitted by the `ui/presenters/mcp_controls_presenter` logger.

| Event | Level | Key fields |
| --- | --- | --- |
| `mcp_server_started` | INFO | `host`, `port` |
| `mcp_server_stopped` | INFO | — |
| `mcp_server_start_failed_ui` | ERROR | `message` |
| `mcp_active_env_changed` | INFO | `prev_env_id`, `new_env_id` |
| `mcp_tools_overview_opened` | INFO | `tool_count` |
| `mcp_activity_dialog_opened` | INFO | `entry_count` |
| `mcp_servers_dialog_opened` | INFO | `server_count` |
| `mcp_servers_dialog_no_controller` | WARNING | — |

`mcp_server_start_failed_ui` is the only ERROR here and is registered under its new logger
name in `tests/expected_log_allowlist.yaml`. That rule is currently dormant: the single test
that triggers the event wraps it in `unittest.assertLogs`, which turns propagation off for
the block, so the line never reaches the `--log-file` sink the CI guardrail reads. The
`do-testing` caplog contract for the event is satisfied by the `assertLogs` block itself
(clause C1), not by the allowlist entry — see
[PYPOST-1087](https://pypost.atlassian.net/browse/PYPOST-1087).

See [mcp_integration.md](mcp_integration.md) for operator workflow and
[mcp_server_registry.md](mcp_server_registry.md) for the registry's own events.

#### MCP process-mode supervisor and worker (PYPOST-1744)

Process-mode MCP workers run in isolated subprocesses managed by `McpProcessSupervisor`
(`pypost/core/mcp_process_supervisor.py`) and executed by `_WorkerSession` / `_run_uvicorn`
(`pypost/core/mcp_worker_process.py`). See
[MCP worker IPC and supervisor chain (PYPOST-1744)](#mcp-worker-ipc-and-supervisor-chain-pypost-1744)
for IPC envelope and generation-minting rules.

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `mcp_worker_spawned` | INFO | `instance_id`, `pid`, `host`, `port`, `tool_count`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_started` | INFO | `instance_id`, `pid`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_start_failed` | ERROR | `instance_id`, `pid`, `error`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_update_tools_sent` | DEBUG | `instance_id`, `tool_count`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_update_tools_send_failed` | WARNING | `instance_id`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_update_variables_send_failed` | WARNING | `instance_id`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_ipc_ack` | DEBUG | `instance_id`, `pid`, `correlating`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_ipc_error` | ERROR | `instance_id`, `pid`, `message`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_activity_decode_failed` | WARNING | `instance_id`, `error`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_activity_callback_failed` | ERROR | `instance_id`, `execution_id`, safe `traceback` | `mcp_process_supervisor` |
| `mcp_worker_heartbeat_pong` | DEBUG | `instance_id`, `pid`, `latency_s`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_heartbeat_pong_mismatch` | WARNING | `instance_id`, `expected`, `got`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_heartbeat_timeout` | ERROR | `instance_id`, `pid`, `timeout_s`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_memory_warning` | WARNING | `instance_id`, `pid`, `rss_mb`, `soft_limit_mb`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_memory_exceeded` | ERROR | `instance_id`, `pid`, `rss_mb`, `hard_limit_mb`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_unexpected_exit` | ERROR | `instance_id`, `pid`, `exitcode`, `prior_state`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_restart_counter_reset` | INFO | `instance_id`, `pid`, `uptime_s`, `previous_retry_count`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_restart_scheduled` | INFO | `instance_id`, `attempt`, `max_retries`, `delay_s`, `exitcode` (+ `reason=heartbeat_timeout`), optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_restart_exhausted` | ERROR | `instance_id`, `attempts`, `max_retries`, `exitcode`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_restart_admission_rejected` | ERROR | `instance_id`, `reason`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_restart_process_start_failed` | ERROR | `instance_id`, `error`, optional `execution_id` (`execution_id_suffix`), standard traceback | `mcp_process_supervisor` |
| `mcp_worker_restart_start_send_failed` | ERROR | `instance_id`, `error`, `execution_id`, standard traceback | `mcp_process_supervisor` |
| `mcp_worker_restarted` | INFO | `instance_id`, `pid`, `attempt`, `max_retries`, `execution_id` | `mcp_process_supervisor` |
| `mcp_worker_restart_cancelled` | INFO | `instance_id`, `attempt`, `reason` (`operator_stop\|supervisor_shutdown`), optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_stop_requested` | INFO | `instance_id`, `pid`, `budget_s`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_terminate` | WARNING | `instance_id`, `pid`, `signal=SIGTERM`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_kill` | WARNING | `instance_id`, `pid`, `signal=SIGKILL`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_stop_finished` | INFO | `instance_id`, `pid`, `alive`, `exitcode`, optional `execution_id` (`execution_id_suffix`) | `mcp_process_supervisor` |
| `mcp_worker_start_failed` | ERROR/exception | `instance_id`, `execution_id` | `mcp_worker_process` |
| `mcp_worker_update_tools_failed` | ERROR | `instance_id`, `execution_id`, `error` | `mcp_worker_process` |
| `mcp_worker_variables_updated` | DEBUG | `variable_count`, `hidden_count`, `instance_id`, `execution_id` | `mcp_worker_process` |
| `mcp_worker_template_service_initialized` | DEBUG | `server_type` (`local\|proxy`), `instance_id`, `execution_id` | `mcp_worker_process` |

Supervisor rows marked `optional execution_id (execution_id_suffix)` append `execution_id=<eid>`
whenever `record.execution_id` is bound and omit the suffix when `None` (preserving exact-string
monitor-loop characterization tests and complexity caps). All four `mcp_worker_process` rows emit
opaque `instance_id` and `execution_id` (`-` when unbound) and never log variable names, hidden
keys, secret values, or tool argument payloads. The four pinned worker log sites
(`mcp_worker_fatal`, `mcp_worker_ipc_version_rejected`, and both
`mcp_worker_debug_opcode_rejected` sites) as well as pre-mint / callback-fault / frozen
`_reap_condemned` supervisor log sites remain intentionally unchanged. For individual calls see
[MCP tool-call dispatch and observability](#mcp-tool-call-dispatch-and-observability-pypost-1746).

#### MCP tool-call dispatch and observability (PYPOST-1746)

Every row includes `execution_id` as its last field, with `-` when unbound.

| Event | Level | Other fields | Module |
| --- | --- | --- | --- |
| `mcp_tool_call_started` | DEBUG | `tool`, `transport`, `method`, `mcp_arg_count` | `mcp_observability` |
| `mcp_argument_validation_failed` | WARNING | `stage`, `transport`, `tool`, `param`, `expected_type` | `mcp_observability` |
| `mcp_response_masking_applied` | DEBUG | `method`, `tool`, `selector_count` | `mcp_server_impl` |
| `mcp_param_default_applied` | INFO | `method`, `param`, `default_applied=true`, `default_type` | `mcp_server_impl` |
| `mcp_execution_variables_merged` | DEBUG | `env_var_count`, `hidden_key_count`, `mcp_arg_count`, `defaults_applied_count` | `mcp_server_impl` |
| `MCPServerImpl: creating RequestService for MCP call` | DEBUG | — | `mcp_server_impl` |

### Metrics server

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `metrics_server_listening` | INFO | `host`, `port` | `metrics_server` |
| `metrics_server_start_failed` | ERROR/exception | `host`, `port`, `message` | `metrics_server` |
| `metrics_server_unexpected_exit` | WARNING | — | `metrics_server` |
| `metrics_server_non_localhost_bind` | WARNING | `host`, `port` | `metrics_server` |
| `metrics_server_restarting` | INFO | `host`, `port` | `main_window` |
| `metrics_server_start_failed_ui` | ERROR | `message` | `main_window` |

Legacy lifecycle strings (`Metrics server starting on %s:%d`, `Metrics server stopped`) remain
in `metrics_server.py` — migrate when touching that module.

### Alerts

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `alert_emitted` | WARNING | `request_name`, `endpoint`, `retries`, `error_category`, `webhook` | `alert_manager` |
| `alert_manager_reloaded` | INFO | `log_path`, `webhook_url_set` | `main_window` |
| `alert_webhook_ok` | DEBUG | `target`, `status` | `alert_manager` |
| `alert_webhook_failed` | WARNING | `target`, `error` | `alert_manager` |
| `alert_manager_stale_handlers_evicted` | WARNING | `count`, `log_path` | `alert_manager` |

Treat `endpoint` and webhook `target` as potentially sensitive — see
[security_audit.md](security_audit.md).

### History

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `history_entry_appended` | DEBUG | `method`, `url`, `count` | `history_manager` |
| `history_entry_recorded` | DEBUG | `method`, `url`, `status`, `response_time_ms`, `execution_id` | `request_service` |
| `history_masking_applied` | DEBUG | `method`, `hidden_key_count`, `execution_id` | `request_service` |
| `history_record_failed` | ERROR | `error` | `request_service` |
| `history_cap_enforced` | WARNING | `max` | `history_manager` |
| `history_cleared` | INFO/DEBUG | `count` | panel / manager |
| `history_curl_copied` | INFO | `method`, `url` | history panel |
| `history_load_async_dispatched` | INFO | `path` | `history_manager` |

`history_entry_recorded` and `history_masking_applied` inherit `execution_id` via
`execution_id_or_dash()` (`PYPOST-1743`); `history_record_failed` remains untouched for
`PYPOST-1669` (`TD-12`).

### Templates

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `template_compile_cache` | DEBUG | `hits`, `misses`, `size` | `template_service_render` |
| `template_expression_render_succeeded` | DEBUG | `render_path`, `token_count` | `template_service_render` |
| `template_expression_validation_failed` | INFO | — | `template_service_render` |
| `template_render_fallback_to_original` | WARNING | `render_path`, `error_type` | `template_service_render` |

### UI actions (tabs, editor, styles)

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `new_tab_action_triggered` | INFO | `source`, `tabs_before` | `tabs_presenter` |
| `new_tab_action_cancelled` | INFO | `source` | `tabs_presenter` |
| `new_tab_action_completed` | INFO | `source`, `protocol` | `tabs_presenter` |
| `restore_tabs_completed` | INFO | `restored_count` | `tabs_presenter` |
| `websocket_draft_omitted_from_open_tabs` | INFO | `connection_id` | `tabs_presenter_draft` |
| `websocket_saved_tab_persisted_in_open_tabs` | INFO | `connection_id` | `tabs_presenter_draft` |
| `open_tabs_filter` | INFO | `omitted_draft_count`, `persisted_ws_count`, `persisted_mcp_count` | `tabs_presenter_draft` |
| `websocket_draft_dirty_close_prompt` | INFO | `connection_id`, `choice` | `tabs_presenter_draft` |
| `websocket_draft_clean_close` | INFO | `connection_id` | `tabs_presenter_draft` |
| `hotkey_routed` | DEBUG | `key=f5\|ctrl_return`, `tab_kind=http\|websocket\|mcp_client\|none`, `action=connect_toggle\|send_request\|send_message\|invoke_tool\|noop` (+ `reason=target_unavailable` when the handler returned early) | `tabs_presenter_hotkeys` ([PYPOST-1285](https://pypost.atlassian.net/browse/PYPOST-1285), see [hotkeys.md](hotkeys.md#send-key-routing-f5--ctrlreturn)) |
| `copy_curl_success` | INFO | `request_id`, `length` | `tabs_presenter` |
| `save_as_flow_started` | INFO | `source_request_id` | save orchestrator |
| `save_request_new_succeeded` | INFO | `request_id`, `name`, `collection_id` | save orchestrator |
| `code_editor_async_paste_*` | DEBUG | `generation`, reason | `code_editor` |
| `response_search_typed` | DEBUG | `query_len`, `matches` | `response_view` |
| `styles_loaded` | DEBUG | `file_count`, `bytes` | `style_manager` |
| `theme_applied` | DEBUG | `theme`, style name | `style_manager` |

### Qt state and async workers

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `state_manager_save_scheduled` | DEBUG | `debounce_ms` | `state_manager` |
| `state_manager_save_debounced` | DEBUG | — | `state_manager` |
| `state_manager_save_immediate` | DEBUG | — | `state_manager` |

### WebSocket sessions and streams

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `websocket_connect_initiated` | INFO | `session_id`, `profile_id`, `url_masked`, `subprotocols` | `websocket_presenter` |
| `websocket_disconnect_initiated` | INFO | `session_id` | `websocket_presenter` |
| `websocket_connected` | INFO | `session_id`, `subprotocol`, `handshake_ms` | `websocket_presenter` |
| `websocket_closed` | INFO | `session_id`, `close_code`, `peer_initiated`, `duration_s` | `websocket_presenter` |
| `websocket_session_refused` | WARNING | `profile_id`, `reason`, `active`, `limit` | `websocket_presenter` |
| `websocket_handshake_failed` | ERROR | `session_id`, `category`, `detail_len` | `websocket_presenter` |
| `websocket_presenter_teardown` | INFO | `session_id` | `websocket_presenter` |
| `websocket_send_blocked_not_open` | WARNING | `state` | `websocket_presenter` |
| `websocket_sending_message` | DEBUG | `length` | `websocket_presenter` |
| `websocket_ephemeral_tls_exception_granted` | WARNING | `session_state` | `websocket_session` |
| `websocket_ephemeral_tls_exception_revoked` | INFO | `session_state` | `websocket_session` |
| `websocket_session_failed` | ERROR | `category`, `message`, `detail` | `websocket_session` |
| `websocket_session_tls_validation_failed` | ERROR | `url`, `error` | `websocket_session` |
| `websocket_tls_errors_encountered` | WARNING | `count`, `ignored`, `summary` | `websocket_session` |
| `websocket_transport_ssl_errors_encountered` | WARNING | `count`, `errors` | `websocket_transport` |

### Git libraries and subprocesses (PYPOST-1745)

Managed Git library operations run through `LibraryManagerService`
(`pypost/core/library_manager_service.py`) and `GitLibraryService` (`pypost/core/git_service.py`).
See [Git library operations and subprocess spawns (PYPOST-1745)](#git-library-operations-and-subprocess-spawns-pypost-1745)
and [git_library_service.md](git_library_service.md).

| Event | Level | Key fields | Module |
| --- | --- | --- | --- |
| `library_operation_started` | DEBUG | `operation`, `library_id`, `execution_id` | `library_manager_service` |
| `library_manager_get_connection_lookup` | DEBUG | `stable_id`, `execution_id` | `library_manager_service` |
| `library_clone_cleanup_skipped` | WARNING | `library_id`, `execution_id` | `library_manager_service` |
| `library_manager_list_connections_cancelled` | DEBUG | — | `library_manager_service` |
| `library_manager_get_connection_cancelled` | DEBUG | `stable_id` | `library_manager_service` |
| `library_manager_read_manifest_cancelled` | DEBUG | `stable_id` | `library_manager_service` |
| `library_clone_cleanup_failed` | ERROR | `library_id`, `error_type` | `library_manager_service` |
| `git_subprocess_spawned` | DEBUG | `subcommand`, `pid`, `execution_id` | `git_service` |
| `git_process_tree_terminated` | DEBUG | `pid`, `escalated`, `execution_id` | `git_service` |
| `git_process_tree_kill_escalated` | WARNING | `pid`, `grace_s`, `execution_id` | `git_service` |
| `git_binary_not_found` | ERROR | `binary`, `error`, `execution_id` (`TD-6`-retained) | `git_service` |
| `git_command_cancelled` | INFO | `subcommand` | `git_service` |
| `git_command_timeout` | ERROR | `subcommand`, `timeout` | `git_service` |
| `git_check_dirty_started` | DEBUG | `library_id`, `execution_id` | `git_service` |
| `git_check_dirty_skipped_no_repo` | DEBUG | `library_id`, `execution_id` | `git_service` |
| `git_status_check_failed` | WARNING | `repo`, `stderr` | `git_service` |
| `git_dirty_tree_detected` | DEBUG | `library_id`, `count`, `files`, `execution_id` | `git_service` |
| `git_dirty_tree_clean` | DEBUG | `library_id`, `execution_id` | `git_service` |
| `git_manifest_discovery_started` | DEBUG | `library_id`, `execution_id` | `git_service` |
| `git_manifest_discovered` | DEBUG | `library_id`, `path`, `execution_id` | `git_service` |
| `git_manifest_not_found` | DEBUG | `library_id` (+ `reason=no_repo_dir` when repo dir missing), `execution_id` | `git_service` |
| `git_clone_started` | INFO | `library_id`, `url` (sanitized), `branch`, `force`, `execution_id` | `git_service` |
| `git_clone_destination_not_empty` | WARNING | `path`, `execution_id` | `git_service` |
| `git_clone_force_clearing_destination` | INFO | `path`, `execution_id` | `git_service` |
| `git_clone_cancelled` | INFO | `library_id`, `path`, `cleaned_up` | `git_service` |
| `git_clone_failed` | ERROR | `url` (sanitized), `code`, `stderr` | `git_service` |
| `git_clone_success` | INFO | `library_id`, `path`, `manifest`, `execution_id` | `git_service` |
| `git_fetch_started` | INFO | `library_id`, `remote`, `execution_id` | `git_service` |
| `git_fetch_failed` | ERROR | `library_id`, `code`, `stderr` | `git_service` |
| `git_fetch_success` | INFO | `library_id`, `remote`, `execution_id` | `git_service` |
| `git_pull_started` | INFO | `library_id`, `remote`, `branch`, `force`, `execution_id` | `git_service` |
| `git_pull_blocked_dirty_tree` | WARNING | `library_id`, `files`, `execution_id` | `git_service` |
| `git_pull_failed` | ERROR | `library_id`, `code`, `stderr` | `git_service` |
| `git_pull_success` | INFO | `library_id`, `remote`, `execution_id` | `git_service` |
| `git_status_started` | DEBUG | `library_id`, `execution_id` | `git_service` |
| `git_status_completed` | DEBUG | `library_id`, `branch`, `clean`, `ahead`, `behind`, `dirty_count`, `untracked_count`, `execution_id` | `git_service` |
| `git_list_branches_started` | DEBUG | `library_id`, `execution_id` | `git_service` |
| `git_list_branches_failed` | WARNING | `library_id`, `stderr` | `git_service` |
| `git_list_branches_completed` | DEBUG | `library_id`, `count`, `execution_id` | `git_service` |
| `git_checkout_started` | INFO | `library_id`, `branch`, `create`, `force`, `execution_id` | `git_service` |
| `git_checkout_blocked_dirty_tree` | WARNING | `library_id`, `files`, `execution_id` | `git_service` |
| `git_checkout_failed` | ERROR | `library_id`, `branch`, `code`, `stderr` | `git_service` |
| `git_checkout_success` | INFO | `library_id`, `branch`, `execution_id` | `git_service` |
| `git_commit_started` | INFO | `library_id`, `execution_id` | `git_service` |
| `git_commit_success` | INFO | `library_id`, `hash`, `execution_id` | `git_service` |
| `git_push_started` | INFO | `library_id`, `remote`, `branch`, `execution_id` | `git_service` |
| `git_push_success` | INFO | `library_id`, `branch`, `execution_id` | `git_service` |
| `git_library_deleted` | INFO | `library_id` (+ `path` in `delete_library`), `execution_id` | `git_service` |
| `git_library_delete_skipped_not_found` | DEBUG | `library_id`, `path`, `execution_id` | `git_service` |

All rows listing `execution_id` above (**39** call sites total: **3** in `library_manager_service`
and **36** in `git_service`, where `git_process_tree_terminated`, `git_manifest_not_found`, and
`git_library_deleted` each span two call sites) emit `execution_id=<16-hex>` when bound and
`execution_id=-` when invoked unbound (with `_terminate_process_tree` receiving the spawning
thread's captured `eid` across cancellation threads). All **13** failure, timeout, and cancellation
rows without `execution_id` (`library_manager_list_connections_cancelled`,
`library_manager_get_connection_cancelled`, `library_manager_read_manifest_cancelled`,
`library_clone_cleanup_failed`, `git_command_cancelled`, `git_command_timeout`,
`git_status_check_failed`, `git_clone_cancelled`, `git_clone_failed`, `git_fetch_failed`,
`git_pull_failed`, `git_list_branches_failed`, and `git_checkout_failed`) remain strictly untouched
for `PYPOST-1669` (`TD-12`).

## Legacy Migration

Legacy messages fall into three patterns. **Migrate when touching a file** — no big-bang rewrite
required ([PYPOST-751](https://pypost.atlassian.net/browse/PYPOST-751) tracks bulk migration).

### Pattern A — Human-readable error prefix (HTTP client)

**Before (legacy):**

```python
logger.error(
    "Request timed out: %s %s",
    request_data.method,
    url,
)
```

**After (preferred):**

```python
logger.error(
    "http_request_timed_out method=%s url=%r",
    request_data.method,
    self._error_log_url(url, variables),
)
```

Same for `Connection failed:` → `http_connection_failed`, `Request failed:` →
`http_request_failed`. Use `_error_log_url()` for ERROR-level URLs (sanitized per
[PYPOST-741](https://pypost.atlassian.net/browse/PYPOST-741)), for the WARNING
`response_body_truncated` URL field ([PYPOST-1122](https://pypost.atlassian.net/browse/PYPOST-1122)),
and for DEBUG `sse_stream_detected` ([PYPOST-1333](https://pypost.atlassian.net/browse/PYPOST-1333)).
Timeout / connection `ExecutionError.message` values embed the same sanitized URL so
`retryable_error` / `retry_exhausted` / exhaustion alerts cannot re-leak query secrets
([PYPOST-1333](https://pypost.atlassian.net/browse/PYPOST-1333)).
Migrated in [PYPOST-751](https://pypost.atlassian.net/browse/PYPOST-751).

### Pattern B — ClassName: diagnostic prefix

Common in composition-root and worker modules:

```text
HTTPClient: using injected TemplateService id=%d
RequestWorker: propagating TemplateService id=%d
TabsPresenter: alert_manager_injected=%s
MainWindow: alert_manager_injected=%s
MCPServerImpl: creating RequestService for MCP call
```

**After (preferred):**

```text
http_client_template_service_injected id=%d
request_worker_template_service_propagated id=%d
tabs_presenter_alert_manager_injected value=%s
main_window_alert_manager_injected value=%s
mcp_server_impl_request_service_created
```

Drop the `ClassName:` prefix; encode the component in the event name.

### Pattern C — Title Case lifecycle sentences

```text
PyPost starting up
PyPost shutting down
MCP server starting on %s:%d
MCP server stopped
Metrics server starting on %s:%d
Metrics server stopped
Generating cURL for %s %s
```

**After (preferred):**

```text
app_startup
app_shutdown
mcp_server_starting host=%s port=%d
mcp_server_stopped
metrics_server_starting host=%s port=%d
metrics_server_stopped
curl_generated method=%s url=%s
```

Startup/shutdown in `main.py` migrated to `app_startup` / `app_shutdown` ([PYPOST-801](https://pypost.atlassian.net/browse/PYPOST-801)).

### Migration checklist

When editing a module with legacy logs:

1. Pick a **snake_case event name** describing the action (not the class).
2. Move variable context into **`key=value`** pairs after the event name.
3. Keep **`%` formatting**; preserve log level semantics.
4. Update **tests** that assert message prefixes (`caplog`, allowlist YAML if ERROR).
5. For URLs at ERROR/WARNING, use sanitized helpers — never log raw query strings with secrets.

### CI allowlist

ERROR-level legacy prefixes (for example `Connection failed`) are listed in
`tests/expected_log_allowlist.yaml`. When renaming ERROR events, update the allowlist rule
prefix to match the new event name.

## Sensitive Data

| Field | Guidance |
| --- | --- |
| `url`, `endpoint` | Use masked/sanitized forms at WARNING+; DEBUG may include full URLs |
| `key_id` | Safe to log; never log key values |
| MCP args | Log counts only (`mcp_arg_count`), never argument values |
| MCP outbound headers | Log counts only (`header_count`); never keys or values |
| Webhook auth | Never logged; `webhook=true/false` flag only |

Full matrix: [security_audit.md](security_audit.md) and
[sensitive_data_masking_policy.md](sensitive_data_masking_policy.md).

## Maintaining the Catalog

Regenerate a rough inventory after large logging changes:

```bash
# Count calls by level
rg -o 'logger\.(debug|info|warning|error|exception)' pypost/ | sort | uniq -c

# List unique message prefixes (first string literal)
rg -o 'logger\.(info|debug|warning|error)\(\s*["\x27]([^"\x27]+)' pypost/ -r '$2' | sort -u

# Find legacy ClassName: patterns
rg 'logger\.\w+\(\s*["\'][A-Z][a-zA-Z]+:' pypost/
```

Update this document when adding new domains or stable public events operators rely on.

## Related Documentation

| Document | Topic |
| --- | --- |
| [http_path_segment_rejection.md](http_path_segment_rejection.md) | `.` / `..` / blank path reject + `dot_path_segment_rejected` / `blank_path_segment_rejected` (PYPOST-1346 / PYPOST-1332) |
| [observability_audit.md](observability_audit.md) | Audit summary, metrics, MCP activity, gaps |
| [agent_lifecycle.md](agent_lifecycle.md) | Agent launch → ready → shutdown (PYPOST-833) |
| [agent_e2e_seed.md](agent_e2e_seed.md) | Agent e2e seeded workspace (PYPOST-857) |
| [agent_e2e.md](agent_e2e.md) | Agent UI e2e packaging + fixtures (PYPOST-858) |
| [agent_e2e_http.md](agent_e2e_http.md) | Deterministic HTTP stubs (PYPOST-859) |
| [agent_e2e_failure_artifacts.md](agent_e2e_failure_artifacts.md) | Failure snapshot dumps (PYPOST-860 / 875 / 876) |
| [testing.md](testing.md) | pytest `log_cli`, CI guardrails |
| [mcp_integration.md](mcp_integration.md) | MCP activity viewer |
| [git_library_service.md](git_library_service.md) | Git collection library lifecycle, hybrid auth, and subprocess execution |
| [security_audit.md](security_audit.md) | Secrets in logs |
