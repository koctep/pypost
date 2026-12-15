# PYPOST-1742: Add `execution_id` context helper and document propagation contract

## Goals

Epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) ("Create an execution
identifier at each operation start and propagate it across signals, IPC and services", Epic, High)
addresses follow-up debt `TD-6` from the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (finding `F-P1-007`, P1 — High).
Today no execution identifier crosses any component boundary in PyPost (`correlation_id`,
`operation_id`, `trace_id`, `span_id`, `run_id`, `job_id`, and `call_id` occur zero times across
`pypost/`), while existing identifiers (`generation`, `request_id`, `instance_id`, `pid`,
`library_id`, `session_id`) remain local or entity-scoped. As a result, operators and developers
diagnosing a failed, cancelled, or slow operation cannot stitch together log records across UI,
worker thread, service, IPC, worker-process, and subprocess boundaries.

In [PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673), epic `PYPOST-1663` was
decomposed into five non-overlapping child issues in **Sprint 2134 ("Execution ID Propagation")**.
This task ([PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742), child `EID-1`, Debt,
High, 2 SP) delivers the shared, pure-additive foundation required before any operational chain is
wired:

1. One canonical, headless (Qt-free) execution-identifier context helper usable across GUI, core
   services, async MCP handlers, and spawned worker processes.
2. One documented execution-identifier and propagation contract in `doc/dev/logging.md` naming the
   canonical field, token format, all four operation starts, and cross-boundary rules.
3. Automated tests proving identifier generation, scoping, formatting, async/threadpool isolation
   and propagation, and absence of GUI framework dependencies.

**Business value:** establishes a single consistent, grep-friendly correlation contract across
PyPost before any runtime chain is modified; eliminates duplicated or incompatible ad-hoc helpers;
unblocks parallel, zero-file-overlap execution of the four operational-chain tickets
(`PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`) in Sprint 2134; and gives downstream
failure-context enrichment (`TD-12` /
[PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)) a stable mechanism to reuse
verbatim.

**Implementation language:** Python (core context helper module and pytest verification suite),
plus Markdown (`doc/dev/logging.md`).

## User Stories

- As an **operator or developer diagnosing a PyPost failure or slowdown**, I want one canonical
  `execution_id` field name, compact opaque token format, and documented propagation contract in
  `doc/dev/logging.md`, so that I know what identifier to search for and which operation starts
  mint it across all chains.
- As an **engineer implementing an operational chain** (`PYPOST-1743` GUI HTTP send, `PYPOST-1744`
  MCP IPC/worker lifecycle, `PYPOST-1745` Git library/subprocess, `PYPOST-1746` MCP tool call) or
  **downstream failure-context enrichment** (`PYPOST-1669` / `TD-12`), I want a single shared,
  Qt-free context helper with clear bind, reuse, optional-bind, and formatting operations, so that
  I can propagate identifiers without breaking existing service protocols or pulling `PySide6`
  into headless worker processes.
- As a **maintainer and reviewer**, I want comprehensive automated tests verifying token format,
  context cleanup on exceptions, optional no-op behavior, concurrent async isolation, threadpool
  propagation, and Qt-free importability, so that the foundation is proven safe before any runtime
  caller depends on it.

## Definition of Done

Acceptance criteria below map 1:1 to Jira `PYPOST-1742` and the `EID-1` portion of parent epic
`PYPOST-1663` (Epic AC-1 shared foundation and Epic AC-5 foundation).

- **AC-1 — Execution-ID context helper implemented (Qt-free):** `pypost/core/execution_context.py`
  exists, uses standard-library capabilities only with **zero `PySide6` imports**, defines the
  canonical field constant `EXECUTION_ID_FIELD` (`"execution_id"`), and exposes:
  - `new_execution_id`: generates a fresh opaque 16-character lowercase hexadecimal identifier;
  - `get_execution_id`: returns the active execution identifier for the current context, or `None`
    when none is bound;
  - `execution_id_or_dash`: returns an explicitly supplied identifier, otherwise the active
    context identifier, otherwise `"-"`;
  - `execution_id_suffix`: returns `" execution_id=<id>"` when an explicit or active identifier is
    present, otherwise `""`;
  - `execution_context`: binds the supplied identifier (or mints a fresh one when omitted / `None`)
    for the enclosed scope and restores the prior context on exit, including when an exception is
    raised;
  - `ensure_execution_context`: reuses an already-active execution identifier unless an explicit
    override is provided, mints a fresh one if absent, and restores prior state on exit;
  - `optional_execution_context`: binds the supplied identifier when not `None` and restores on
    exit, and acts as a no-op leaving the current context unchanged (an unset context stays unset,
    without minting a random ID) when `None`.
- **AC-2 — Automated verification suite:** `tests/test_execution_context.py` (with
  `@pytest.mark.timeout(15)` and bounded operations per `do-testing`) verifies:
  - format (16 lowercase hex characters) and uniqueness of `new_execution_id`;
  - `execution_context` bind, nested override, and restoration on normal exit and on exception;
  - `ensure_execution_context` reuse of an active identifier vs fresh mint when unbound vs
    explicit override;
  - `optional_execution_context` binding when provided vs no-op (leaving context unset) when
    `None`;
  - `execution_id_or_dash` and `execution_id_suffix` with explicit argument, active context, and
    no active context;
  - isolation across concurrent `asyncio.gather` tasks and propagation into
    `starlette.concurrency.run_in_threadpool`;
  - confirmation that importing `pypost.core.execution_context` does not import `PySide6`.
- **AC-3 — Propagation contract documented:** `doc/dev/logging.md` defines an
  `Execution Identifiers` section documenting the canonical `execution_id` field name, the
  16-character lowercase hex opaque format, fallback formatting when unbound, all four operation
  starts that mint an identifier (GUI HTTP send, MCP tool call, library/Git operation, MCP worker
  start), and propagation rules across synchronous calls, async/threadpool hops, Qt threads and
  signals, standard threads, and multiprocessing IPC boundaries.
- **AC-4 — Pure additive scope boundary:** zero existing production runtime callers under
  `pypost/` are modified, zero existing tests are broken or altered, and zero distributed tracing
  or OpenTelemetry spans/exporters are added.
- **AC-5 — Quality gates:** `make lint`, `make check-complexity`, `make typecheck`,
  `make check-baseline-metrics`, `make verify-ai-tasks`, and `make test` pass with zero
  regressions and zero increases to `FILE_CAPS`, `function-complexity-caps.toml`, or
  `mypy-baseline.json` totals (all executed exclusively through `make` targets per `AGENTS.md`).

## Task Description

### Problem Statement

In `PYPOST-1617` (`ai-tasks/PYPOST-1617/30-audit-report.md` § 8.4 and finding `F-P1-007`), PyPost
had zero cross-component execution identifiers across all four operational chains:

- **GUI HTTP send / cancel** (`TabsPresenter` → `RequestWorker` → `RequestService` → `HTTPClient`)
- **MCP worker lifecycle (process mode)** (`McpProcessSupervisor` → IPC pipe → `_WorkerSession`)
- **MCP tool call** (`MCPServerImpl` → `RequestService` → `HTTPClient` → `McpActivityLog`)
- **Git library operations** (`LibraryManagerService` → `GitLibraryService` → `git` subprocess)

At HEAD `8db39cc3`, neither `pypost/core/execution_context.py` nor
`tests/test_execution_context.py` exists, and `doc/dev/logging.md` (648 LOC) documents general
`key=value` formatting and domain event catalogs without defining any execution-identifier field
or cross-boundary propagation convention.

Before wiring any of the four operational chains, PyPost needs a single canonical contract and
context helper so every downstream ticket (`PYPOST-1743`–`PYPOST-1746` and `PYPOST-1669`) shares
identical naming, token formatting, scoping rules, and headless compatibility.

### Scope (In Scope)

- Create the shared execution-identifier context helper module
  `pypost/core/execution_context.py`.
- Add the `Execution Identifiers` convention and propagation contract section to
  `doc/dev/logging.md`.
- Create the automated unit and concurrency test suite `tests/test_execution_context.py`.

### Out of Scope & Boundaries

- **Zero runtime caller edits:** modifying `tabs_presenter.py`, `tabs_presenter_worker.py`,
  `core/qt/worker.py`, `request_service.py`, `http_client.py`, `mcp_worker_ipc.py`,
  `mcp_process_supervisor.py`, `mcp_worker_process.py`, `library_manager_service.py`,
  `git_service.py`, `mcp_server_impl.py`, `mcp_activity_log.py`, `mcp_observability.py`, or any
  other existing module under `pypost/`. Those chains are owned by `PYPOST-1743`, `PYPOST-1744`,
  `PYPOST-1745`, and `PYPOST-1746`.
- **Per-chain log catalog row edits:** updating existing HTTP, MCP, or Git domain event catalog
  tables in `doc/dev/logging.md` for events not yet carrying `execution_id` (owned by
  `PYPOST-1743`–`PYPOST-1746`).
- **`TD-12` (`PYPOST-1669`) failure/timeout/cancel enrichment:** adding identifiers, causes, or
  `elapsed_ms` to `M-10`-classified HTTP- and Git-chain failure, timeout, or cancel events. That
  work is owned by `PYPOST-1669`, which reuses this helper verbatim.
- **Qt / GUI dependencies:** importing `PySide6` or any Qt module inside
  `pypost/core/execution_context.py`.
- **Distributed tracing / OpenTelemetry:** traces, spans, W3C `traceparent` propagation, or
  external tracing exporters (explicitly out of scope for `PYPOST-1663`).
- **Unrelated logging or protocol changes:** modifying root log formatters, log levels, redaction
  policies, IPC `MSG_V`, or existing public protocols (`ExecuteRequestProtocol`,
  `HTTPClientProtocol`).

### Functional Requirements

- **FR-1 — Canonical field and identifier generation:** define the canonical field constant
  `EXECUTION_ID_FIELD` with value `"execution_id"` (matching the audit `M-10` identifier pattern
  `\b([a-z_]*_id|generation|pid)=` and colliding with no existing entity identifier) and generate
  fresh identifiers as 16-character lowercase hexadecimal strings (`^[0-9a-f]{16}$`). Generated
  identifiers must be opaque, non-secret, and unique across repeated calls.
- **FR-2 — Context lookup and log-formatting helpers:**
  - `get_execution_id` returns the currently bound identifier, or `None` when none is active.
  - `execution_id_or_dash` resolves the explicit identifier argument first, then the active
    context identifier, falling back to `"-"` when neither is present, so log message placeholders
    remain uniform even when called outside an operation start (for example in isolated unit
    tests).
  - `execution_id_suffix` resolves the explicit identifier argument first, then the active context
    identifier, returning `" execution_id=<id>"` when present and `""` when absent, so optional
    suffixes can be appended without branching at call sites (preserving strict complexity caps
    and legacy characterization contracts in downstream tasks).
- **FR-3 — Explicit scoped binding (`execution_context`):** entering `execution_context` with an
  explicit identifier binds that identifier for the scope and yields it; entering without an
  identifier (or `None`) mints a fresh identifier, binds it, and yields it. Nested scopes override
  the outer identifier for their duration and restore the exact previous value (including `None`)
  on both normal exit and exception propagation.
- **FR-4 — Reuse-or-mint binding (`ensure_execution_context`):** entering
  `ensure_execution_context` without an explicit override reuses the already-active identifier
  when present (so facade → service → helper calls share one identifier) or mints and binds a
  fresh one when absent. Providing an explicit non-`None` identifier overrides the active value
  for the scope. Prior context state is restored on normal exit and on exception.
- **FR-5 — Optional binding (`optional_execution_context`):** entering
  `optional_execution_context` with a non-`None` identifier behaves like binding that identifier
  and restoring prior state on exit. Entering with `None` is a strict no-op that yields `None`
  without binding or minting any identifier and leaves the current context unchanged (an unset
  context stays unset, and any already-active outer context stays intact — required so downstream
  optional IPC and worker paths preserve backward-compatible characterization behavior when callers
  omit `execution_id`).
- **FR-6 — Concurrent async isolation and threadpool propagation:** concurrent asynchronous tasks
  running under `asyncio.gather` each observe only their own bound `execution_id` without
  cross-talk, and synchronous work offloaded via `starlette.concurrency.run_in_threadpool`
  observes the caller's active `execution_id` automatically.
- **FR-7 — Headless / Qt-free importability:** importing and using
  `pypost.core.execution_context` must rely strictly on the Python standard library and must
  never import `PySide6`, ensuring zero GUI dependency footprint in spawned MCP worker processes
  and headless daemon/core tests.
- **FR-8 — Developer logging convention documentation:** add an `Execution Identifiers` section
  to `doc/dev/logging.md` that clearly states:
  - the canonical field name `execution_id` and `execution_id=<value>` key=value log shape;
  - the 16-character lowercase hex format and opaque/non-secret rule;
  - the `"-"` placeholder convention when unbound and optional suffix convention;
  - all four operation starts that mint a fresh `execution_id`:
    1. GUI HTTP send (`tabs_presenter.py`),
    2. MCP tool call (`mcp_server_impl.py`),
    3. library / Git operation (`library_manager_service.py` / `git_service.py`),
    4. MCP worker start (`mcp_process_supervisor.py`);
  - the boundary propagation contract across:
    - same-thread synchronous calls (automatic context propagation / reuse),
    - async coroutine to threadpool hops (`run_in_threadpool`, automatic context copy and
      per-task isolation),
    - Qt `QThread` and `threading.Thread` boundaries (explicit handoff + binding at thread entry),
    - Qt signal callbacks (explicit capture in signal closure or object attribute),
    - multiprocessing IPC pipes (explicit `execution_id` field on IPC envelopes and forwarded
      activity records);
  - note that downstream `TD-12` (`PYPOST-1669`) reuses this same mechanism for HTTP- and
    Git-chain failure, timeout, and cancel events, and that distributed tracing / OTel spans are
    out of scope.

### Non-Functional Requirements

- **NFR-1 — Headless / zero Qt footprint:** `pypost/core/execution_context.py` has zero third-party
  or `PySide6` imports so child worker processes incur no GUI memory or import overhead.
- **NFR-2 — Security and privacy:** execution identifiers are random opaque tokens containing zero
  user data, URLs, credentials, headers, or secret material, and are safe to log at all levels.
- **NFR-3 — Zero blast radius & backward compatibility:** pure additive delivery; zero existing
  runtime modules, service protocols, IPC envelopes, or existing tests are modified.
- **NFR-4 — Context hygiene:** scoped context managers always clean up on normal exit and
  exception paths so stale identifiers never bleed into subsequent unrelated operations.
- **NFR-5 — Quality gates & Make-only workflow:** all verification runs exclusively via `make`
  targets (`AGENTS.md`); strict type annotations with zero increases to `mypy-baseline.json` (175),
  `FILE_CAPS`, or `function-complexity-caps.toml`; every new test declares
  `@pytest.mark.timeout(15)` with bounded operations (`do-testing`).
- **NFR-6 — No tracing scope creep:** execution identifiers are lightweight correlation tokens for
  structured plain-text logs and IPC envelopes, not OpenTelemetry spans or distributed traces.

### Constraints and Assumptions

- **Dependencies:** no prerequisite tickets (`PYPOST-1742` is Phase 1 of Sprint 2134). Landing
  `PYPOST-1742` unblocks `PYPOST-1743` (`EID-2`), `PYPOST-1744` (`EID-3`), `PYPOST-1745` (`EID-5`),
  `PYPOST-1746` (`EID-4`), and downstream `PYPOST-1669` (`TD-12`).
- **Downstream contract stability:** `PYPOST-1743`–`PYPOST-1746` and `PYPOST-1669` expect the
  exact public names listed in AC-1 and the strict no-op behavior of
  `optional_execution_context(None)` so existing worker and monitor characterization tests remain
  unchanged when those tickets land.
- **Runtime environment:** Python 3.11+ standard library and existing project dependencies
  (`pytest`, `starlette` / `anyio`) are already present in the repository environment; no new
  package dependencies are introduced.
- **Documentation link & lint rules:** `doc/dev/logging.md` edits must follow `lsr-markdown`
  conventions and keep `make lint` green.

### Main Business Entities

| Entity | Description |
| --- | --- |
| Execution identifier (`execution_id`) | Opaque, non-secret 16-character lowercase hex correlation token identifying one end-to-end operation across component boundaries. |
| Execution context | Logical per-execution-flow slot holding the currently active `execution_id` (or unbound/`None`) for the active synchronous or asynchronous call chain. |
| Operation start | One of the four entry points where a fresh `execution_id` is created: GUI HTTP send, MCP tool call, library/Git operation, or MCP worker start. |
| Propagation boundary | Transition point between execution contexts: same-thread sync call, async-to-threadpool hop, Qt `QThread` / standard thread spawn, Qt signal callback, or multiprocessing IPC pipe. |
| Propagation contract | Authoritative rules in `doc/dev/logging.md` defining token format, field naming, operation starts, unbound placeholder behavior, and cross-boundary handoff requirements. |
| Downstream chains | Follow-up Sprint 2134 tickets (`PYPOST-1743`–`PYPOST-1746`) and `PYPOST-1669` (`TD-12`) that consume this foundation without inventing parallel mechanisms. |

### User Scenarios (Use Cases)

1. **Nested synchronous operation reuse:** a facade starts an operation using
   `ensure_execution_context()`, then calls a service and helper that also use
   `ensure_execution_context()`; all three observe the identical `execution_id`, and once the
   facade finishes, the context returns to unbound (`None`).
2. **Thread or worker boundary handoff with error safety:** a worker thread receives an explicit
   `execution_id` from its caller and wraps execution in `execution_context(eid)`. Logs inside the
   worker read `execution_id_or_dash()` and emit the forwarded ID; if the worker raises an
   exception, the context still resets cleanly to its previous state.
3. **Optional IPC correlation:** an IPC handler receives a message whose `execution_id` is absent
   (`None`) and wraps dispatch in `optional_execution_context(None)`. The context remains unbound
   (`get_execution_id() is None`), `execution_id_or_dash()` returns `"-"`, and
   `execution_id_suffix()` returns `""`, avoiding synthetic random IDs on legacy calls.
4. **Concurrent async MCP calls with threadpool offload:** multiple concurrent async tasks enter
   `execution_context()` in parallel via `asyncio.gather` and offload synchronous execution via
   `starlette.concurrency.run_in_threadpool`; each offloaded call observes its own task's
   `execution_id` with zero cross-task leakage.
5. **Headless worker import:** a spawned process imports `pypost.core.execution_context` in a fresh
   Python interpreter without loading `PySide6`.
6. **Developer & operator reference:** an engineer adding a log event or an operator grepping
   application logs consults the `Execution Identifiers` section of `doc/dev/logging.md` to confirm
   the `execution_id=<16-hex>` field name, the four operation starts, and the boundary handoff
   rules.

## Q&A

- **Q: Why deliver the context helper and documentation as a standalone 2 SP ticket before wiring
  any operational chain?**
  **A:** Separating the shared contract (`EID-1` / `PYPOST-1742`) keeps blast radius minimal and
  unblocks `PYPOST-1743` (GUI HTTP), `PYPOST-1744` (MCP IPC/worker), and `PYPOST-1745` (Git
  library) to run independently with zero production file overlap.
- **Q: Why must `optional_execution_context(None)` leave the context unset instead of minting a
  fresh identifier?**
  **A:** Downstream MCP worker and monitor characterization suites invoke handlers without an
  `execution_id` on legacy/minimal IPC envelopes and assert exact replies and log lines. Leaving
  the context unset when `None` lets `PYPOST-1744` omit `"execution_id"` on replies and suffixes
  for legacy calls while propagating real identifiers whenever the supervisor supplies them.
- **Q: Why is zero `PySide6` import an explicit acceptance criterion?**
  **A:** Process-mode MCP workers run in isolated `spawn` subprocesses designed to stay free of Qt
  runtime overhead. Importing `pypost.core.execution_context` from `mcp_worker_process.py` must
  not pull `PySide6` into worker RSS.
- **Q: How does `PYPOST-1742` relate to `PYPOST-1669` (`TD-12`) and distributed tracing?**
  **A:** `PYPOST-1669` (`TD-12`) owns failure, timeout, and cancel log enrichment on HTTP and Git
  chains and will reuse `pypost/core/execution_context.py` verbatim. Distributed tracing
  (OpenTelemetry traces/spans, `traceparent`, tracing exporters) is explicitly out of scope for
  epic `PYPOST-1663` and all its children.
- **Q: Does `PYPOST-1742` modify any existing production modules or existing log events?**
  **A:** No. `PYPOST-1742` is purely additive (new helper module, new test file, and new
  `Execution Identifiers` section in `doc/dev/logging.md`). Existing runtime callers and domain
  event catalog rows are updated only in `PYPOST-1743`–`PYPOST-1746`.

## Sources

- Jira `PYPOST-1742` (Debt, High, 2 SP, parent `PYPOST-1663`, Sprint 2134, 4 acceptance criteria,
  0 comments; links blocking `PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745`, `PYPOST-1746`, and
  `PYPOST-1669`).
- `ai-tasks/PYPOST-1663/decomposition-notes.md` (epic overview, guardrails, and `PYPOST-1742` /
  `EID-1` specification).
- `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1 Execution Identifier & Context Propagation
  Contract, § 6 `EID-1`).
- `doc/dev/logging.md` (existing logging event naming convention and domain catalogs at HEAD
  `8db39cc3`).
