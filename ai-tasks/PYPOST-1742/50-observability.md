# PYPOST-1742: Observability Implementation

`pypost/core/execution_context.py` is the shared, pure-stdlib, Qt-free correlation primitive for
epic `PYPOST-1663` (`TD-6` / `F-P1-007`). By design, it emits **zero log records** and **zero
Prometheus metrics** directly; instead, it provides the canonical `execution_id=<16-hex>` context
storage and formatting helpers that downstream operational chains (`PYPOST-1743`–`PYPOST-1746`)
and failure-context enrichment (`PYPOST-1669` / `TD-12`) use to correlate logs across component
boundaries.

## Logging Implementation

### Added Logs

`pypost/core/execution_context.py` intentionally adds **zero** logging calls across all
syslog-compatible levels:

- **EMERG**: None — low-level correlation primitive emits no direct logs.
- **ALERT**: None — low-level correlation primitive emits no direct logs.
- **CRIT**: None — low-level correlation primitive emits no direct logs.
- **ERR**: None — low-level correlation primitive emits no direct logs.
- **WARNING**: None — low-level correlation primitive emits no direct logs.
- **NOTICE**: None — low-level correlation primitive emits no direct logs.
- **INFO**: None — low-level correlation primitive emits no direct logs.
- **DEBUG**: None — low-level correlation primitive emits no direct logs.

**Why zero direct log emissions:**

1. **Recursion hazard:** `get_execution_id()`, `execution_id_or_dash()`, and
   `execution_id_suffix()` are invoked *inside* log call sites and around context boundaries.
   Logging from `pypost/core/execution_context.py` would risk re-entrant / recursive logging if any
   logger, filter, formatter, or handler reads the active execution context.
2. **Noise and hot-path overhead:** context entry, lookup, and exit happen on every operation start
   and boundary hop. Emitting log lines from the primitive itself would flood operational logs and
   add overhead to every formatting call.
3. **Pure-stdlib, zero-runtime-blast-radius foundation:** `PYPOST-1742` is a purely additive
   foundation (`AC-4`) that modifies zero existing runtime callers under `pypost/` and imports only
   Python standard library modules (`collections.abc`, `contextlib`, `contextvars`, `typing`,
   `uuid`) with zero `PySide6` or logging-subsystem coupling.

### Log Structure

Although `pypost/core/execution_context.py` does not emit logs itself, it standardizes the log
correlation structure consumed by downstream callers:

- Structured logs: yes — plain-text `key=value` correlation field `execution_id=<16-hex>` using
  `EXECUTION_ID_FIELD = "execution_id"` (matching the audit `M-10` identifier pattern
  `\b([a-z_]*_id|generation|pid)=` with zero collision against existing entity identifiers).
- Includes context: yes — active context is stored in a per-execution-flow
  `ContextVar[str | None]` (`_current_execution_id`) with automatic `asyncio` task isolation,
  one-way snapshot propagation into `starlette.concurrency.run_in_threadpool`, and `try...finally`
  `Token` reset hygiene across normal and exception paths.
- Log levels: N/A in `PYPOST-1742` (zero direct emissions; downstream callers emit `execution_id`
  at their existing domain log levels).
- Formatting helpers (zero-branch call sites, `+0 CC` / `+0 ND` for complexity-capped callers):
  - `execution_id_or_dash(execution_id=None)` — resolves explicit non-blank argument, then active
    context, falling back to `"-"` when unbound (`execution_id=-`).
  - `execution_id_suffix(execution_id=None)` — returns `" execution_id=<id>"` when explicit or
    active, otherwise `""`, allowing optional correlation suffixes without changing legacy unbound
    log lines.
  - `optional_execution_context(execution_id)` — strict no-op when `None`/blank (never mints a
    random ID, leaving unset contexts unset and active outer contexts intact).

### Downstream Correlation Enablement

`pypost/core/execution_context.py` enables end-to-end `execution_id=<16-hex>` log correlation
across all four Sprint 2134 operational chains and downstream failure-context enrichment:

| Ticket | Operational Chain / Scope | How `execution_context.py` Enables Correlation |
| --- | --- | --- |
| `PYPOST-1743` (`EID-2`) | GUI HTTP send / cancel (`TabsPresenter` -> `RequestWorker` -> `RequestService` -> `HTTPClient`) | Mints `execution_id` at GUI send start, hands it across `QThread` and Qt signal closures, binds with `execution_context(eid)` in worker execution, and formats logs via `execution_id_or_dash()` / `execution_id_suffix()`. |
| `PYPOST-1744` (`EID-3`) | MCP worker lifecycle & IPC (`McpProcessSupervisor` -> IPC pipe -> `_WorkerSession`) | Mints `execution_id` on worker start, passes optional additive `"execution_id"` over `MSG_V = 1` IPC envelopes, and binds with `optional_execution_context(eid)` in the headless Qt-free worker subprocess without altering legacy unbound calls. |
| `PYPOST-1745` (`EID-5`) | Git library operations (`LibraryManagerService` -> `GitLibraryService` -> `git` subprocess) | Uses `ensure_execution_context()` so facade -> service -> subprocess calls share one `execution_id` when nested or mint a fresh one when invoked directly. |
| `PYPOST-1746` (`EID-4`) | MCP tool call (`MCPServerImpl` -> `RequestService` -> `HTTPClient` -> `McpActivityLog` / `mcp_observability`) | Binds `execution_context()` per async MCP tool call, relies on `ContextVar` isolation across concurrent tasks and automatic propagation into `starlette.concurrency.run_in_threadpool`, and propagates `execution_id` into activity records. |
| `PYPOST-1669` (`TD-12`) | Failure, timeout, and cancel log enrichment (HTTP and Git chains) | Reuses `pypost/core/execution_context.py` verbatim to attach the active `execution_id` alongside failure causes and `elapsed_ms` on `M-10`-classified error/timeout/cancel events. |

### Sensitive-Data Safety

- **Opaque random token:** `new_execution_id()` returns `uuid.uuid4().hex[:16]` (16 lowercase hex
  characters, 64 bits of randomness, matching `^[0-9a-f]{16}$`).
- **Zero PII or secrets:** generated identifiers contain zero user data, URLs, hostnames, headers,
  request bodies, credentials, tokens, file paths, or secret material (`NFR-2`). They are safe to
  log at every level and to forward over local IPC envelopes without redaction.
- **Malformed-token prevention:** `_normalize_execution_id()` strips surrounding whitespace and
  collapses empty/whitespace-only inputs to `None`, preventing broken `execution_id=` log tokens.
- **Context hygiene:** every binding context manager restores prior state via
  `_current_execution_id.reset(token)` in a `finally` block so stale identifiers never leak across
  unrelated requests, worker threads, or async tasks.

## Metrics Implementation (if applicable)

### Performance Metrics

None added directly in `pypost/core/execution_context.py`:

- **Response time**: N/A — adding Prometheus timers inside a nanosecond-scale `ContextVar` wrapper
  would introduce third-party dependencies (`prometheus_client`), violate the pure-stdlib headless
  requirement (`AC-1` / `NFR-1`), and add disproportionate hot-path overhead.
- **Throughput**: N/A — operation throughput metrics belong to domain entry points (for example
  `mcp_observability.py`), not the correlation helper.
- **Error rate**: N/A — `execution_context.py` performs no I/O and defines no domain error states.

### Business Metrics

- None — `pypost/core/execution_context.py` is an infrastructure correlation primitive with no
  domain/business counters.

### System Health Metrics

- **Resource usage**: N/A — zero persistent collections, caches, threads, or `PySide6` imports;
  bounded per-context `ContextVar` slot (`str | None`) only.
- **Component status**: N/A — stateless stdlib module with no background loops or lifecycle state.

## Monitoring Integration

Integration with monitoring systems:

- [ ] Prometheus metrics — N/A for `PYPOST-1742` (zero direct Prometheus metrics emitted; avoids
  pulling non-stdlib dependencies into the headless correlation helper and avoids high-cardinality
  `execution_id` metric labels).
- [ ] Grafana dashboards — N/A for `PYPOST-1742` (no metrics added; log panels can filter by
  `execution_id=<16-hex>` once `PYPOST-1743`–`PYPOST-1746` wire callers).
- [ ] Alerting rules — N/A for `PYPOST-1742` (no runtime alerts changed).
- [ ] Log aggregation (ELK, Loki, etc.) — N/A directly in `PYPOST-1742`; `execution_id=<16-hex>`
  prepares grep- and parser-friendly structured correlation keys for downstream log chains.
- Distributed tracing / OpenTelemetry spans (`traceparent`, exporters) are explicitly out of scope
  for `PYPOST-1663` and `PYPOST-1742` (`AC-4` / `NFR-6`).

## Validation Results

Validation results:

- [x] Zero direct log emissions verified — `pypost/core/execution_context.py` does not import
  `logging` or emit any log records (`EMERG`–`DEBUG`), eliminating recursive-logging risk.
- [x] Zero direct Prometheus metrics verified — `pypost/core/execution_context.py` imports only
  stdlib (`collections.abc`, `contextlib`, `contextvars`, `typing`, `uuid`) and zero `PySide6` or
  metrics packages.
- [x] Sensitive-data safety verified — `new_execution_id()` produces opaque 16-char lowercase hex
  (`^[0-9a-f]{16}$`) with zero PII/secrets, and `_normalize_execution_id()` prevents empty
  `execution_id=` fragments (`tests/test_execution_context.py`).
- [x] Context hygiene in error scenarios verified — `execution_context`,
  `ensure_execution_context`, and `optional_execution_context` restore prior context on exception
  paths (`tests/test_execution_context.py`).
- [x] `tests/expected_log_allowlist.yaml` impact verified as zero — file untouched;
  `baseline_error_count: 255` and `error_margin: 5` remain unchanged with zero new allowlist rules.
- [x] `make lint` and `make verify-ai-tasks` pass after creating this artifact.

## Notes

- **Log allowlist baseline (`tests/expected_log_allowlist.yaml`):** `baseline_error_count: 255`
  (`error_margin: 5`) is completely unaffected by `PYPOST-1742` because neither
  `pypost/core/execution_context.py` nor `tests/test_execution_context.py` produces any `ERROR` or
  `WARNING` log records, and zero existing runtime callers under `pypost/` were modified.
- **No production, test, or `doc/dev/logging.md` edits in Step 6:** `pypost/core/execution_context.py`,
  `tests/test_execution_context.py`, `tests/expected_log_allowlist.yaml`, and `doc/dev/logging.md`
  were left untouched; `doc/dev/logging.md` (`## Execution Identifiers`) is scheduled for Step 8
  (`td-70-dev-docs`).
