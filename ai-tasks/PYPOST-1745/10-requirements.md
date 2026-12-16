# PYPOST-1745: Propagate `execution_id` across Git library operations and subprocess spawns

## Goals

Epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) ("Create an execution
identifier at each operation start and propagate it across signals, IPC and services", Epic, High)
addresses follow-up debt `TD-6` from the observability and logging audit
[PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (finding `F-P1-007`, P1 — High).
Audit § 8.4 rated the **Git library clone / pull / push** operational chain as **Partial** because:

- `LibraryManagerService` (`pypost/core/library_manager_service.py`) initiates library lifecycle
  operations without minting or recording an execution identifier;
- `GitLibraryService` (`pypost/core/git_service.py`) logs operation start, dirty-tree check,
  manifest discovery, process-tree termination, and completion events without any execution
  identifier; and
- `GitLibraryService` spawns OS `git` child processes (`git_service.py:207`) without logging a
  spawn correlation record linking the spawned OS `pid` and `subcommand` back to the originating
  library operation.

As a result, when a library `clone`, `pull`, `commit`, `push`, `switch_branch`, `status`,
`inspect`, `check_dirty`, `list_branches`, or `delete` operation runs multiple nested checks and
spawns several `git` subprocesses (or has its process tree terminated from another thread during
cancellation), operators and developers cannot reconstruct which high-level library action spawned
which `git` PIDs or separate log lines belonging to consecutive or concurrent library operations.

Following the five-child Sprint 2134 decomposition defined in
[PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) and the shared Qt-free
`execution_context` foundation delivered in
[PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`), this task
([PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745), child `EID-5`, Debt, High, 3 SP)
delivers end-to-end `execution_id` propagation across the Git library operational chain:

1. Establish one canonical 16-character lowercase hex `execution_id` per library or Git operation
   so nested calls (`LibraryManagerService` → `GitLibraryService` → nested helpers such as
   `check_dirty`, `discover_manifest`, `inspect`, `get_connection`, `delete_library_at`, and
   `git` subprocess spawns) share a single outer `execution_id`, while direct `GitLibraryService`
   calls also mint their own `execution_id` and consecutive operations mint distinct IDs.
2. Emit `DEBUG` `library_operation_started` at `LibraryManagerService` operation starts and emit
   `DEBUG` `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` immediately after every
   `git` subprocess creation at `git_service.py:207` (Epic AC-4), while preserving the spawning
   operation's `execution_id` across threads when process-tree termination occurs on cancellation.
3. Emit `execution_id=<eid>` on all in-scope start, success, intermediate, and `TD-6`-retained
   log events across `library_manager_service.py` and `git_service.py`, while strictly leaving all
   13 `M-10`-classified `TD-12` failure, timeout, and cancellation events untouched for
   [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669).
4. Verify end-to-end correlation with real local Git repositories in a dedicated pytest suite
   (`tests/test_git_execution_id_propagation.py`), keep all existing Git and library suites green
   unchanged, and document Git library correlation in `doc/dev/logging.md`.

**Business value:** gives operators and developers a single grep-friendly correlation key linking
high-level library operations, nested Git service calls, spawned `git` subprocess PIDs, and
cross-thread process-tree termination logs; delivers Epic AC-1 (library/Git operation start),
Epic AC-2 (Git `TD-12` boundary), Epic AC-4 (`git_service.py:207` subprocess spawn correlation),
and Epic AC-5 (Git correlation documentation); and unblocks downstream Git failure-context
enrichment ([PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) / `TD-12`).

**Implementation language:** Python (core library manager service, Git library service, and pytest
suite), plus Markdown (`doc/dev/logging.md`).

## User Stories

- As an **operator or developer diagnosing a Git library operation (`clone`, `pull`, `commit`,
  `push`, `switch_branch`, `status`, `inspect`, `check_dirty`, `list_branches`, `delete`)**, I want
  every facade start log, nested Git operation log, spawned `git` subprocess `pid` log, and
  completion log for that operation to carry the exact same 16-hex `execution_id`, so that I can
  grep one identifier and trace the entire operation end-to-end.
- As an **operator investigating a cancelled or stalled `git` command**, I want every
  `git_subprocess_spawned` log (with `subcommand` and `pid`) and every cross-thread process-tree
  termination log (`git_process_tree_terminated`, `git_process_tree_kill_escalated`) to carry the
  spawning operation's `execution_id`, so that I can link OS-level process termination back to the
  exact library action that launched it.
- As a **developer invoking `GitLibraryService` directly (including path-aware `*_at` operations)**,
  I want each direct call to mint its own 16-hex `execution_id` and share it across nested Git
  calls and subprocess spawns, while consecutive calls mint distinct identifiers.
- As an **engineer implementing downstream Git failure enrichment (`PYPOST-1669` / `TD-12`)**, I
  want the 13 `M-10`-classified Git/library failure, timeout, and cancel events left strictly
  untouched while the surrounding operations already execute inside an active execution context,
  so that `PYPOST-1669` can enrich those events with zero extra propagation plumbing or merge
  conflicts.
- As a **maintainer and reviewer**, I want an automated test suite running real local Git `clone`
  and `pull` operations to verify identical `execution_id` correlation across all hops while all
  existing Git/library suites, protocol contracts, and repository quality gates pass with zero cap
  raises and `+0` root-logger ERROR drift.

## Definition of Done

Acceptance criteria below map 1:1 to Jira `PYPOST-1745` and the `EID-5` portion of parent epic
`PYPOST-1663` (Epic AC-1 library/Git leg, Epic AC-2 Git `TD-12` boundary, Epic AC-4
`git_service.py:207` subprocess spawn correlation, and Epic AC-5 Git correlation documentation).

- **AC-1 — Operation-level execution context wrapping and single outer `execution_id`:**
  - All 10 public `LibraryManagerService` operation entry points (`clone`, `pull`, `commit`,
    `push`, `switch_branch`, `status`, `inspect`, `check_dirty`, `list_branches`, and `delete`)
    and all public `GitLibraryService` operation entry points (including path-aware `*_at`
    delegates, `discover_manifest`, `delete_library`, and `delete_library_at`) execute under an
    ensured execution context so nested operations reuse the single outer 16-character lowercase
    hex `execution_id` (`^[0-9a-f]{16}$`).
  - Direct calls to `GitLibraryService` outside `LibraryManagerService` mint their own 16-hex
    `execution_id` for the duration of the operation and reset context cleanly on exit (including
    on exceptions).
  - Consecutive operations mint distinct `execution_id` values.
- **AC-2 — Subprocess spawn correlation (Epic AC-4), cross-thread termination correlation, and
  strict `TD-12` boundary:**
  - Immediately after `subprocess.Popen` succeeds at `pypost/core/git_service.py:207`, a `DEBUG`
    event `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` is emitted with the Git
    subcommand, integer child `pid`, and active `execution_id`.
  - All 10 wrapped `LibraryManagerService` entry points emit a `DEBUG` `library_operation_started`
    event carrying `execution_id=<eid>`.
  - Process-tree termination logs (`git_process_tree_terminated` at `:150, :163` and
    `git_process_tree_kill_escalated` at `:157`) emit the spawning operation's `execution_id`,
    including when triggered from another thread via cancellation.
  - All 37 existing in-scope log call sites (2 in `library_manager_service.py`, 35 in
    `git_service.py`, including `TD-6`-retained `git_binary_not_found` at `:219`) plus both new
    event types (`library_operation_started` and `git_subprocess_spawned`) emit
    `execution_id=<eid>` (falling back to `execution_id=-` when invoked outside an active
    context).
  - All **13** `TD-12` (`PYPOST-1669`) failure, timeout, and cancellation events (4 in
    `library_manager_service.py`, 9 in `git_service.py`) listed in the Event Inventory below
    remain strictly untouched.
- **AC-3 — Automated real-Git correlation test suite
  (`tests/test_git_execution_id_propagation.py`):**
  - Every test declares `@pytest.mark.timeout(30)` and uses bounded waits (`do-testing`).
  - Drives real local Git `clone` and `pull` operations through `LibraryManagerService` →
    `GitLibraryService` → `git` subprocesses and verifies one identical 16-hex `execution_id`
    across `library_operation_started`, `git_clone_started` / `git_pull_started`,
    `git_check_dirty_started` (nested inside `pull`), every `git_subprocess_spawned` record (with
    integer `pid`), and `git_clone_success` / `git_pull_success`.
  - Verifies direct `GitLibraryService` calls (including `*_at` delegates) mint and share one
    16-hex `execution_id` across nested calls and subprocess spawns.
  - Verifies consecutive operations mint distinct `execution_id` values.
  - Verifies cross-thread cancellation process-tree termination logs carry the spawning operation's
    `execution_id` and that `TD-12`-excluded failure/timeout/cancel events do not gain
    `execution_id`.
  - Any forced `ERROR` log assertion (such as verifying `git_binary_not_found` carries
    `execution_id`) isolates logger propagation so `tests/expected_log_allowlist.yaml` ERROR count
    drift remains `+0`.
- **AC-4 — Developer documentation updated:**
  - `doc/dev/logging.md` marks the **Library / Git operation** start chain as implemented
    (`PYPOST-1745`), documents the Git library and subprocess correlation contract (including
    `library_operation_started`, `git_subprocess_spawned`, and cross-thread termination), and
    documents the Git/library event catalog with the explicit 13-event `TD-12` (`PYPOST-1669`)
    exclusion boundary.
- **AC-5 — Regression safety and Make-only quality gates:**
  - Existing Git and library test suites (`tests/test_git_library_service_repro.py`,
    `tests/test_library_manager_protocol_repro.py`, `tests/test_library_presenter_cancel_repro.py`,
    `tests/test_ui_library_manager.py`, `tests/integration/test_git_cancel_process_tree.py`, and
    `tests/test_forward_cancellation_nested_helpers_repro.py`) pass **100% unchanged**.
  - All checks run exclusively through `make` targets (`AGENTS.md`): `make check` (`make lint`,
    `make check-complexity`, `make test`, `make verify-ai-tasks`), `make typecheck`, and
    `make check-baseline-metrics` exit `0`.
  - Zero raises to `FILE_CAPS` (`scripts/audit_baseline_metrics.py`),
    `function-complexity-caps.toml`, `mypy-baseline.json` (baseline: 175), or
    `tests/expected_log_allowlist.yaml` (baseline: 255, margin: 5; `+0` ERROR drift).

## Task Description

### Problem Statement

In the live codebase (with `PYPOST-1742`'s Qt-free `pypost/core/execution_context.py`,
`PYPOST-1743`'s GUI HTTP chain, and `PYPOST-1744`'s MCP IPC/supervisor/worker chain already
merged), the Git library operational chain still has zero `execution_id` propagation across its
two core modules:

- `pypost/core/library_manager_service.py` (525 LOC, uncapped in `FILE_CAPS`, 0 capped functions):
  none of its 10 library operation entry points (`clone`, `pull`, `commit`, `push`,
  `switch_branch`, `status`, `inspect`, `check_dirty`, `list_branches`, `delete`) bind an
  execution context or emit `library_operation_started`, and its two in-scope intermediate events
  (`library_manager_get_connection_lookup` at `:101` and `library_clone_cleanup_skipped` at `:397`)
  omit `execution_id`.
- `pypost/core/git_service.py` (1,224 LOC, uncapped in `FILE_CAPS`, 0 capped functions): none of
  its public Git operations bind an execution context; `subprocess.Popen` at `:207` emits no
  `git_subprocess_spawned` event with `subcommand`, `pid`, and `execution_id`; the cancellation
  callback `_on_cancel` (`:233`) invokes `_terminate_process_tree` (`:124`) on the cancelling
  thread without carrying the spawning thread's `execution_id`; and all 35 existing in-scope
  start, success, intermediate, termination, and `TD-6`-retained (`git_binary_not_found` at `:219`)
  log sites omit `execution_id`.

### Scope (In Scope)

- `pypost/core/library_manager_service.py`
- `pypost/core/git_service.py`
- `doc/dev/logging.md` (Git library & subprocess correlation note and catalog rows)
- `tests/test_git_execution_id_propagation.py` (new pytest suite)

### Verified Public Entry-Point Inventory

#### 1. `LibraryManagerService` (`pypost/core/library_manager_service.py`, 525 LOC)

| Category | Methods (Live Line) | Execution Context Requirement |
| --- | --- | --- |
| Wrapped library operation entry points (**10**) | `inspect` (`:213`), `status` (`:315`), `clone` (`:354`), `check_dirty` (`:409`), `list_branches` (`:415`), `pull` (`:431`), `commit` (`:439`), `push` (`:452`), `switch_branch` (`:467`), `delete` (`:483`) | Ensure active execution context (reuse outer `execution_id` or mint fresh 16-hex ID) and emit `DEBUG` `library_operation_started` with `execution_id=%s`. Nested calls (`status` → `get_connection` + `inspect`, `pull` → `check_dirty`, `clone` → `delete_library_at` cleanup, `delete` → `get_connection` + `delete_library_at`) share the single outer `execution_id`. |
| Connection/manifest/local read & store helpers (unwrapped) | `base_dir` (`:63`), `list_connections` (`:67`), `get_connection` (`:92`), `resolve_path` (`:116`), `read_manifest` (`:120`), `list_manifest_collections` (`:140`), `read_collection` (`:190`), `connect_local_directory` (`:322`), `copy_predefined_library` (`:339`), `disconnect` (`:479`) | Signatures and `LibraryManagerProtocol` compatibility unchanged. When `get_connection` executes inside a wrapped operation (such as `status` or `delete`), its in-scope `library_manager_get_connection_lookup` (`:101`) inherits the outer `execution_id`; when called standalone, it emits `execution_id=-`. |

#### 2. `GitLibraryService` (`pypost/core/git_service.py`, 1,224 LOC)

| Category | Methods (Live Line) | Execution Context Requirement |
| --- | --- | --- |
| Primary public Git operations (**12**) | `check_dirty` (`:334`), `discover_manifest` (`:382`), `clone` (`:402`), `fetch` (`:518`), `pull` (`:572`), `status` (`:658`), `list_branches` (`:792`), `checkout` (`:856`), `commit` (`:946`), `push` (`:1027`), `delete_library` (`:1095`), `delete_library_at` (`:1116`) | Ensure active execution context so callers via `LibraryManagerService` (or nested calls such as `clone` → `discover_manifest`, `pull` → `check_dirty`, `checkout` → `check_dirty`) inherit the outer `execution_id`, while direct callers mint a fresh 16-hex `execution_id`. |
| Path-aware `*_at` delegates (**7**) | `commit_at` (`:1125`), `push_at` (`:1144`), `check_dirty_at` (`:1165`), `status_at` (`:1171`), `pull_at` (`:1175`), `checkout_at` (`:1196`), `list_branches_at` (`:1217`) | Ensure active execution context (whether invoked directly or from `LibraryManagerService` for registered libraries) and preserve the single outer `execution_id` across delegation. |
| Pure utility methods (non-operation) | `get_library_dir` (`:104`), `is_git_installed` (`:120`) | Pure path/PATH checks emitting no logs and spawning no Git subprocesses; unchanged. |

### Exact Event Inventory (Verified Against Live Code)

Every existing `logger.*` call site in `pypost/core/library_manager_service.py` (**6** sites) and
`pypost/core/git_service.py` (**44** sites) is accounted for below — **50** existing sites total,
partitioned with zero overlap into **37** existing in-scope sites (+ **2** new event types) and
**13** strictly excluded `TD-12` sites.

#### In-Scope Events (`PYPOST-1745` emits `execution_id=%s` — 2 New Event Types + 37 Existing Call Sites)

##### `pypost/core/library_manager_service.py` (1 New Event Type + 2 Existing Call Sites)

| # | Live Line | Level | Event Name | Notes |
| ---: | ---: | --- | --- | --- |
| 1 | *(new)* | `DEBUG` | `library_operation_started` | Emitted across all 10 wrapped `LibraryManagerService` operation entry points (`operation`, `library_id`, `execution_id`) |
| 2 | 101 | `DEBUG` | `library_manager_get_connection_lookup` | Append `execution_id=%s` after `stable_id=%s` (preserves substring assertion in `tests/test_forward_cancellation_nested_helpers_repro.py:237`) |
| 3 | 397 | `WARNING` | `library_clone_cleanup_skipped` | Append `execution_id=%s` (inherits `clone`'s `execution_id`) |

##### `pypost/core/git_service.py` (1 New Call Site + 35 Existing Call Sites)

| # | Live Line(s) | Level | Event Name | Notes |
| ---: | --- | --- | --- | --- |
| 1 | 207 *(new, post-Popen)* | `DEBUG` | `git_subprocess_spawned` | **Epic AC-4:** emitted immediately after `subprocess.Popen` succeeds with `subcommand=%s pid=%s execution_id=%s` |
| 2 | 150, 163 | `DEBUG` | `git_process_tree_terminated` | 2 call sites (`escalated=False`, `escalated=True`); carries spawning operation's `execution_id` across threads |
| 3 | 157 | `WARNING` | `git_process_tree_kill_escalated` | Carries spawning operation's `execution_id` across threads |
| 4 | 219 | `ERROR` | `git_binary_not_found` | **Retained by `TD-6`** per `PYPOST-1617/60-tech-debt.md:163` (unclassified by `M-10` token rule) |
| 5 | 345 | `DEBUG` | `git_check_dirty_started` | `check_dirty` start |
| 6 | 348 | `DEBUG` | `git_check_dirty_skipped_no_repo` | `check_dirty` early skip |
| 7 | 372 | `DEBUG` | `git_dirty_tree_detected` | `check_dirty` dirty outcome |
| 8 | 379 | `DEBUG` | `git_dirty_tree_clean` | `check_dirty` clean outcome |
| 9 | 384 | `DEBUG` | `git_manifest_discovery_started` | `discover_manifest` start |
| 10 | 387, 399 | `DEBUG` | `git_manifest_not_found` | 2 call sites (`reason=no_repo_dir` at `:387`; no candidate found at `:399`) |
| 11 | 393 | `DEBUG` | `git_manifest_discovered` | `discover_manifest` hit |
| 12 | 435 | `INFO` | `git_clone_started` | `clone` start (preserves sanitized URL masking) |
| 13 | 445 | `WARNING` | `git_clone_destination_not_empty` | `clone` guard rejection |
| 14 | 451 | `INFO` | `git_clone_force_clearing_destination` | `clone` force overwrite |
| 15 | 502 | `INFO` | `git_clone_success` | `clone` completion |
| 16 | 539 | `INFO` | `git_fetch_started` | `fetch` start |
| 17 | 563 | `INFO` | `git_fetch_success` | `fetch` completion |
| 18 | 598 | `INFO` | `git_pull_started` | `pull` start |
| 19 | 611 | `WARNING` | `git_pull_blocked_dirty_tree` | `pull` dirty-tree guard |
| 20 | 649 | `INFO` | `git_pull_success` | `pull` completion |
| 21 | 673 | `DEBUG` | `git_status_started` | `status` start |
| 22 | 748 | `DEBUG` | `git_status_completed` | `status` completion |
| 23 | 807 | `DEBUG` | `git_list_branches_started` | `list_branches` start |
| 24 | 849 | `DEBUG` | `git_list_branches_completed` | `list_branches` completion |
| 25 | 882 | `INFO` | `git_checkout_started` | `checkout` start |
| 26 | 895 | `WARNING` | `git_checkout_blocked_dirty_tree` | `checkout` dirty-tree guard |
| 27 | 936 | `INFO` | `git_checkout_success` | `checkout` completion |
| 28 | 967 | `INFO` | `git_commit_started` | `commit` start |
| 29 | 1015 | `INFO` | `git_commit_success` | `commit` completion |
| 30 | 1050 | `INFO` | `git_push_started` | `push` start |
| 31 | 1085 | `INFO` | `git_push_success` | `push` completion |
| 32 | 1107, 1122 | `INFO` | `git_library_deleted` | 2 call sites (`delete_library` at `:1107`, `delete_library_at` at `:1122`) |
| 33 | 1109 | `DEBUG` | `git_library_delete_skipped_not_found` | `delete_library` missing-path skip |

#### Excluded Events (`TD-12` / `PYPOST-1669` `M-10` Partition — 13 Events / 13 Call Sites Strictly Untouched)

| # | Module | Live Line | Level | Event Name | Reason Excluded |
| ---: | --- | ---: | --- | --- | --- |
| 1 | `pypost/core/library_manager_service.py` | 89 | `DEBUG` | `library_manager_list_connections_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| 2 | `pypost/core/library_manager_service.py` | 110 | `DEBUG` | `library_manager_get_connection_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| 3 | `pypost/core/library_manager_service.py` | 134 | `DEBUG` | `library_manager_read_manifest_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| 4 | `pypost/core/library_manager_service.py` | 401 | `ERROR` | `library_clone_cleanup_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| 5 | `pypost/core/git_service.py` | 253 | `INFO` | `git_command_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| 6 | `pypost/core/git_service.py` | 270 | `ERROR` | `git_command_timeout` | `M-10` timeout event — owned by `PYPOST-1669` (`TD-12`) |
| 7 | `pypost/core/git_service.py` | 357 | `WARNING` | `git_status_check_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| 8 | `pypost/core/git_service.py` | 472 | `INFO` | `git_clone_cancelled` | `M-10` cancel event — owned by `PYPOST-1669` (`TD-12`) |
| 9 | `pypost/core/git_service.py` | 488 | `ERROR` | `git_clone_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| 10 | `pypost/core/git_service.py` | 550 | `ERROR` | `git_fetch_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| 11 | `pypost/core/git_service.py` | 636 | `ERROR` | `git_pull_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| 12 | `pypost/core/git_service.py` | 815 | `WARNING` | `git_list_branches_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |
| 13 | `pypost/core/git_service.py` | 922 | `ERROR` | `git_checkout_failed` | `M-10` failure event — owned by `PYPOST-1669` (`TD-12`) |

### Out of Scope & Boundaries

- **`TD-12` (`PYPOST-1669`) failure/timeout/cancel enrichment:** zero edits to the 13 excluded
  events listed above; adding `execution_id`, cause fields, and `elapsed_ms` to those events
  belongs exclusively to `PYPOST-1669`.
- **UI presenter & Qt library worker modules:** `pypost/ui/presenters/library_presenter.py`,
  `pypost/core/qt/library_operation_worker.py`, and `pypost/core/git_auth.py` are not owned by
  `PYPOST-1745` and remain untouched (UI failure/traceback work belongs to `PYPOST-1654` and
  `PYPOST-1669`).
- **Other Sprint 2134 operational chains:** `PYPOST-1742` (`EID-1`), `PYPOST-1743` (`EID-2`),
  `PYPOST-1744` (`EID-3`), and `PYPOST-1746` (`EID-4`) own disjoint files and are outside this
  task.
- **Distributed tracing / OpenTelemetry:** OTel traces, spans, `traceparent`, and external
  exporters remain explicitly out of scope.
- **Adjacent Git/observability debt:** Git outcome counters (`PYPOST-1662` / `TD-5`), unified URL
  log redaction (`PYPOST-1666` / `TD-9`), Git auth/env hardening and error scrubbing
  (`PYPOST-1628`), and `LibraryOperationWorker` traceback fidelity (`PYPOST-1654`) are distinct
  tickets; this task must not rename existing events, alter log levels, add metrics, or change URL
  sanitization rules.

### Functional Requirements

- **FR-1 — Facade operation-start context & logging (`LibraryManagerService`):** all 10 wrapped
  public entry points (`clone`, `pull`, `commit`, `push`, `switch_branch`, `status`, `inspect`,
  `check_dirty`, `list_branches`, `delete`) ensure an active execution context via the shared
  `pypost.core.execution_context` helper (reusing any active outer `execution_id` or minting a
  fresh opaque 16-hex identifier) and emit `DEBUG` `library_operation_started` carrying the
  operation name, library identifier, and `execution_id`.
- **FR-2 — Single outer `execution_id` across nested calls:** when one operation invokes nested
  facade or Git operations (for example `status` → `get_connection` + `inspect` → `git.status`,
  `pull` → `git.pull` → `git.check_dirty`, `switch_branch` → `git.checkout` → `git.check_dirty`,
  `clone` → `git.clone` → `git.discover_manifest` or cleanup `delete_library_at`, or `delete` →
  `get_connection` + `delete_library_at`), every hop reuses the single outer `execution_id`
  without minting a conflicting inner ID.
- **FR-3 — Direct `GitLibraryService` operation context:** all public `GitLibraryService`
  operations (`check_dirty`, `discover_manifest`, `clone`, `fetch`, `pull`, `status`,
  `list_branches`, `checkout`, `commit`, `push`, `delete_library`, `delete_library_at`, and all
  path-aware `*_at` delegates) ensure an active execution context so direct callers without
  `LibraryManagerService` also get one canonical 16-hex `execution_id` per operation, cleanly
  reset on return or exception.
- **FR-4 — Subprocess spawn correlation (Epic AC-4):** immediately after `subprocess.Popen`
  succeeds at `git_service.py:207`, `GitLibraryService` emits `DEBUG`
  `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` recording the Git subcommand
  (`args[0]` or `"unknown"` if empty), the spawned integer OS `pid`, and the active `execution_id`.
- **FR-5 — Cross-thread cancellation process-tree correlation:** the active `execution_id` is
  captured before registering the cancellation callback so that if cancellation triggers
  process-tree termination from another thread, `git_process_tree_terminated` (`:150`, `:163`) and
  `git_process_tree_kill_escalated` (`:157`) emit the spawning operation's exact `execution_id`
  rather than `"-"` or an unrelated thread's ID.
- **FR-6 — Uniform `execution_id=%s` enrichment on all in-scope events:** all 37 existing in-scope
  log call sites across `library_manager_service.py` (2) and `git_service.py` (35, including
  `TD-6`-retained `git_binary_not_found` at `:219`) append `execution_id=%s` using the shared
  placeholder fallback (`"-"` when unbound), preserving all existing leading field prefixes and
  URL sanitization.
- **FR-7 — Strict `TD-12` boundary preservation:** all 13 `M-10`-classified failure, timeout, and
  cancellation events (4 in `library_manager_service.py`, 9 in `git_service.py`) remain untouched.
- **FR-8 — Consecutive operation isolation:** two consecutive library or Git operations mint two
  distinct 16-hex `execution_id` values and leave no stale identifier bound in context after
  completion or failure.
- **FR-9 — Developer documentation (`doc/dev/logging.md`):** update the `Operation starts` table
  to mark **Library / Git operation** as implemented (`PYPOST-1745`), add a Git library &
  subprocess correlation subsection documenting `library_operation_started`,
  `git_subprocess_spawned`, cross-thread termination propagation, and the 13-event `TD-12`
  exclusion boundary, and add matching Domain Event Catalog rows.

### Non-Functional Requirements

- **NFR-1 — Public API, protocol, and test backward compatibility:** zero breaking changes to
  `LibraryManagerProtocol`, `LibraryManagerService` public method signatures, `GitLibraryService`
  public method signatures, or any existing Git/library test suite.
- **NFR-2 — Credential safety and log hygiene:** `execution_id` is an opaque random 16-hex token
  containing no credentials, tokens, URLs, or user data; existing URL sanitization
  (`sanitize_git_url`) and credential-masking guarantees (e.g., `test_git_library_service_repro.py`)
  must remain intact, and all logging continues to use lazy `%` formatting with zero `print()`.
- **NFR-3 — Qt-free core modules:** `pypost/core/library_manager_service.py` and
  `pypost/core/git_service.py` must remain strictly Qt-free (relying on Qt-free
  `pypost/core/execution_context.py`).
- **NFR-4 — Zero baseline regressions on caps, typing, and ERROR allowlist:**
  - Zero raises to `FILE_CAPS` (`scripts/audit_baseline_metrics.py`),
    `function-complexity-caps.toml`, or `mypy-baseline.json` (175).
  - Zero drift (`+0` ERROR lines) in `tests/expected_log_allowlist.yaml` (baseline: 255, margin: 5);
    any test in `tests/test_git_execution_id_propagation.py` that forces an `ERROR` log (such as
    `git_binary_not_found`) must isolate logger propagation and restore it in `finally`.
- **NFR-5 — Hermetic, bounded, offline tests:** every test in
  `tests/test_git_execution_id_propagation.py` runs completely offline against local temporary Git
  repositories under `tmp_path` (zero external network access), declares `@pytest.mark.timeout(30)`,
  and uses bounded waits (`do-testing`).
- **NFR-6 — Make-only verification and no tracing creep:** all lint, complexity, typecheck, test,
  baseline-metrics, and artifact checks run exclusively via `make` targets (`AGENTS.md`); zero
  OpenTelemetry spans or tracing dependencies are introduced.

### Constraints and Assumptions

#### Live Baseline Metrics & Gates (Verified Against Live Code)

| File / Gate | Live Value | Cap / Baseline | Notes |
| --- | --- | --- | --- |
| `pypost/core/library_manager_service.py` | 525 LOC | Uncapped (`FILE_CAPS`) | 0 functions in `function-complexity-caps.toml`; 6 existing log sites (2 in-scope, 4 `TD-12` excluded) |
| `pypost/core/git_service.py` | 1,224 LOC | Uncapped (`FILE_CAPS`) | 0 functions in `function-complexity-caps.toml`; 44 existing log sites (35 in-scope, 9 `TD-12` excluded) |
| `pypost/core/execution_context.py` | 102 LOC | Landed (`PYPOST-1742`) | Qt-free; provides `ensure_execution_context`, `execution_id_or_dash`, `get_execution_id`, `new_execution_id` |
| `mypy-baseline.json` | 175 errors | 175 (zero raises) | Verified via `make typecheck` |
| `tests/expected_log_allowlist.yaml` | 255 baseline | Margin 5 (`+0` drift required) | 0 rules for `git_service` or `library_manager_service`; isolate any forced `ERROR` logs in new tests |

- **Prerequisite fulfilled:** `PYPOST-1742` (`EID-1`) is merged and provides
  `pypost/core/execution_context.py`.
- **Downstream readiness:** once `PYPOST-1745` merges, every Git-chain `TD-12` failure, timeout,
  and cancel log site in `library_manager_service.py` and `git_service.py` will already execute
  inside an active execution context, unblocking `PYPOST-1669` (`TD-12`).
- **Existing covering test suites that must pass 100% unchanged:**
  `tests/test_git_library_service_repro.py`, `tests/test_library_manager_protocol_repro.py`,
  `tests/test_library_presenter_cancel_repro.py`, `tests/test_ui_library_manager.py`,
  `tests/integration/test_git_cancel_process_tree.py`, and
  `tests/test_forward_cancellation_nested_helpers_repro.py`.
- **Local `git` binary assumption:** local Git integration tests rely on the `git` CLI being
  installed on `PATH` (standard in the PyPost dev/CI environment, matching
  `test_git_library_service_repro.py`).

### Main Business Entities

| Entity | Description |
| --- | --- |
| Library Operation | One user- or service-initiated collection-library lifecycle action (`clone`, `pull`, `commit`, `push`, `switch_branch`, `status`, `inspect`, `check_dirty`, `list_branches`, `delete`) coordinated by `LibraryManagerService` or invoked directly on `GitLibraryService`. |
| Execution Identifier (`execution_id`) | Opaque, non-secret 16-character lowercase hex correlation token established once at operation entry and carried across nested service calls, spawned `git` subprocesses, and cross-thread cancellation termination logs. |
| Library Manager Facade | Business facade (`LibraryManagerService`) resolving connection records, enforcing containment and manifest validation, and delegating Git operations to `GitLibraryService`. |
| Git Library Service | Core Git repository lifecycle service (`GitLibraryService`) performing clone, fetch, pull, status, branch listing, checkout, commit, push, dirty-tree guards, manifest discovery, deletion, and subprocess execution. |
| Git Subprocess & Process Tree | OS-level `git` child process (identified by `pid` and `subcommand`) spawned by `GitLibraryService` and terminated as a process tree upon timeout or cross-thread cancellation. |
| Event Ownership Partition (`TD-6` vs `TD-12`) | Rule-based split separating in-scope start, success, intermediate, spawn, termination, and `TD-6`-retained events (`PYPOST-1745`) from the 13 excluded `M-10` failure/timeout/cancel events (`PYPOST-1669`). |

### User Scenarios (Use Cases)

1. **Managed library clone via `LibraryManagerService`:** a caller invokes
   `LibraryManagerService.clone(url, library_id)`; it establishes a 16-hex `execution_id`, emits
   `library_operation_started`, delegates to `GitLibraryService.clone` (`git_clone_started`),
   spawns `git clone` (`git_subprocess_spawned subcommand=clone pid=<int>`), runs nested
   `discover_manifest` (`git_manifest_discovery_started`, `git_manifest_discovered`), and logs
   `git_clone_success`. Every emitted record carries the identical 16-hex `execution_id`.
2. **Managed library pull with nested dirty-tree check:** a caller invokes
   `LibraryManagerService.pull(record)`; it establishes a 16-hex `execution_id`, emits
   `library_operation_started`, calls `GitLibraryService.pull` (`git_pull_started`), runs nested
   `check_dirty` (`git_check_dirty_started`, `git_subprocess_spawned subcommand=status pid=<int>`,
   `git_dirty_tree_clean`), runs `git pull` (`git_subprocess_spawned subcommand=pull pid=<int>`),
   and emits `git_pull_success` — all sharing the single outer `execution_id`.
3. **Managed library status, delete, and consecutive operations:** `LibraryManagerService.status`
   chains `get_connection` (`library_manager_get_connection_lookup`), `inspect`, and
   `GitLibraryService.status` (plus all its `git` subprocess spawns) under one `execution_id`;
   `LibraryManagerService.delete` chains `get_connection` and `delete_library_at`
   (`git_library_deleted`) under one `execution_id`; a subsequent operation mints a distinct
   `execution_id`.
4. **Direct `GitLibraryService` call (including `*_at` delegates):** a caller invokes
   `GitLibraryService.status(...)` or `GitLibraryService.pull_at(...)` directly without
   `LibraryManagerService`; it mints a 16-hex `execution_id`, propagates it across nested checks
   and every `git_subprocess_spawned` record, and resets the context upon return.
5. **Cross-thread cancellation of an in-flight `git` subprocess:** while `GitLibraryService` runs
   a blocking `git` command under `eid_1`, another thread cancels the `CancellationToken`;
   `_terminate_process_tree` emits `git_process_tree_terminated` (and
   `git_process_tree_kill_escalated` if escalated) carrying `execution_id=eid_1`, while
   `TD-12`-excluded `git_command_cancelled` and `git_clone_cancelled` remain untouched.
6. **Missing Git binary (`TD-6`-retained error):** when `GitLibraryService` attempts to spawn a
   missing `git` executable inside an operation, `git_binary_not_found` (`:219`) emits
   `execution_id=<eid>` (or `-` when unbound), while `TD-12`-excluded failures such as
   `git_clone_failed` remain untouched for `PYPOST-1669`.

## Q&A

- **Q: Why is `git_binary_not_found` (`git_service.py:219`) in scope while the other 13 failure,
  timeout, and cancel events are excluded for `PYPOST-1669` (`TD-12`)?**
  **A:** Per `ai-tasks/PYPOST-1617/60-tech-debt.md:163`, ownership between `TD-6` (`PYPOST-1663`)
  and `TD-12` (`PYPOST-1669`) is partitioned strictly by the audit `M-10` event-token rule
  (`fail|error|exhaust|abort|crash`, `cancel`, `time(d_)?out`). `git_binary_not_found` does not
  match that classifier and is explicitly retained by `TD-6` (`PYPOST-1745`), whereas the 13
  listed events (4 in `library_manager_service.py`, 9 in `git_service.py`) match `M-10` and are
  owned by `PYPOST-1669`.
- **Q: Why should `GitLibraryService` public operations also ensure an execution context when
  `LibraryManagerService` already wraps its 10 entry points?**
  **A:** Callers such as `LibraryPresenter` and direct unit/integration tests invoke
  `GitLibraryService` directly without going through `LibraryManagerService`. Ensuring context at
  both layers guarantees that facade calls share one outer `execution_id` across all nested hops
  while direct `GitLibraryService` calls (including `*_at` delegates and `discover_manifest`) also
  mint and propagate a valid 16-hex `execution_id`.
- **Q: Why must the cancellation callback carry the spawning thread's `execution_id` explicitly?**
  **A:** Cancellation tokens are typically triggered from a UI or controller thread different from
  the worker thread running `_run_git`. Python `contextvars` are thread-local and do not cross into
  the cancelling thread, so process-tree termination logs (`git_process_tree_terminated`,
  `git_process_tree_kill_escalated`) would otherwise log `execution_id=-` instead of the spawning
  operation's `execution_id`.
- **Q: Will appending `execution_id=%s` break any existing Git or library test assertions?**
  **A:** No. Live inspection confirmed that `tests/test_git_library_service_repro.py:658-665` and
  `tests/test_forward_cancellation_nested_helpers_repro.py:237` use substring matching on leading
  event names and `stable_id=...`, so appending `execution_id=%s` at the end preserves every
  existing assertion 100% unchanged.
- **Q: How does `tests/test_git_execution_id_propagation.py` avoid `tests/expected_log_allowlist.yaml`
  drift if it verifies `git_binary_not_found`?**
  **A:** `pypost.core.git_service` has no rules in `tests/expected_log_allowlist.yaml`. Any new
  test that intentionally triggers an `ERROR` log must isolate logger propagation during the
  assertion (restoring propagation in `finally`) so root-logger ERROR drift stays at `+0`.
- **Q: Are distributed tracing, OpenTelemetry spans, or Git Prometheus counters in scope?**
  **A:** No. Distributed tracing/OTel spans are explicitly out of scope for `PYPOST-1663`, and Git
  failure counters belong to `PYPOST-1662` (`TD-5`).

## Sources

- Jira `PYPOST-1745` (Debt, High, 3 SP, parent `PYPOST-1663`, Sprint 2134).
- `ai-tasks/PYPOST-1663/decomposition-notes.md` (`EID-5` / `PYPOST-1745` specification, guardrails,
  and Epic AC mapping).
- `ai-tasks/PYPOST-1673/20-architecture.md` (§ 1 execution context contract, § 6 `EID-5`).
- `ai-tasks/PYPOST-1617/60-tech-debt.md` (`TD-6` at `:157`, `TD-12` at `:163`).
- Live codebase verified: `pypost/core/execution_context.py`,
  `pypost/core/library_manager_service.py`, `pypost/core/library_manager_protocol.py`,
  `pypost/core/git_service.py`, `scripts/audit_baseline_metrics.py`,
  `function-complexity-caps.toml`, `mypy-baseline.json`, `tests/expected_log_allowlist.yaml`,
  `doc/dev/logging.md`, `tests/test_git_library_service_repro.py`,
  `tests/test_library_manager_protocol_repro.py`, `tests/test_library_presenter_cancel_repro.py`,
  `tests/test_ui_library_manager.py`, `tests/integration/test_git_cancel_process_tree.py`, and
  `tests/test_forward_cancellation_nested_helpers_repro.py`.
