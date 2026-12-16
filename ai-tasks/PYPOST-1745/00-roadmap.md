# Roadmap: PYPOST-1745

## Task Metadata

- **Implementation language**: Python (core library manager service, Git library service, and
  pytest suite), plus Markdown (`doc/dev/logging.md`)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1745/10-requirements.md`.
  - Business reason: child `EID-5` of epic `PYPOST-1663` (`TD-6` / `F-P1-007` from observability
    audit `PYPOST-1617`, P1 — High; decomposed in `PYPOST-1673`). Audit § 8.4 rated the Git library
    clone / pull / push operational chain as **Partial** because `GitLibraryService` spawns `git`
    subprocesses (`git_service.py:207`) without an execution identifier and neither
    `LibraryManagerService` nor `GitLibraryService` mints or carries an execution identifier across
    facade operations, nested Git helpers, spawned `git` OS processes, or cross-thread process-tree
    termination — preventing operators from correlating one library operation end-to-end.
  - Sources read: Jira `PYPOST-1745` (Debt, High, 3 SP, parent `PYPOST-1663`, Sprint 2134),
    `ai-tasks/PYPOST-1663/decomposition-notes.md`, `ai-tasks/PYPOST-1673/20-architecture.md`,
    `ai-tasks/PYPOST-1617/60-tech-debt.md`, `pypost/core/execution_context.py`,
    `pypost/core/library_manager_service.py`, `pypost/core/library_manager_protocol.py`,
    `pypost/core/git_service.py`, `scripts/audit_baseline_metrics.py`,
    `function-complexity-caps.toml`, `mypy-baseline.json`, `tests/expected_log_allowlist.yaml`,
    `doc/dev/logging.md`, `tests/test_git_library_service_repro.py`,
    `tests/test_library_manager_protocol_repro.py`, `tests/test_library_presenter_cancel_repro.py`,
    `tests/test_ui_library_manager.py`, `tests/integration/test_git_cancel_process_tree.py`, and
    `tests/test_forward_cancellation_nested_helpers_repro.py`.
  - Baseline verified: `pypost/core/execution_context.py` (102 LOC, landed in `PYPOST-1742`) is
    available; `pypost/core/library_manager_service.py` is 525 LOC (uncapped in `FILE_CAPS`, 0
    capped functions in `function-complexity-caps.toml`, 6 existing log call sites = 2 in-scope + 4
    `TD-12` excluded); `pypost/core/git_service.py` is 1,224 LOC (uncapped in `FILE_CAPS`, 0 capped
    functions in `function-complexity-caps.toml`, 44 existing log call sites = 35 in-scope + 9
    `TD-12` excluded, plus `subprocess.Popen` at `:207` for new `git_subprocess_spawned`);
    `mypy-baseline.json` error count is 175; `tests/expected_log_allowlist.yaml` baseline is 255
    (margin 5, 0 Git/library rules); all 10 `LibraryManagerService` entry points, 19
    `GitLibraryService` public operations (12 primary + 7 `*_at` delegates), 13 excluded `TD-12`
    events, and existing test assertions verified against live code.
  - Scope boundary & dependencies: depends on `PYPOST-1742` (done); unblocks `PYPOST-1669`
    (`TD-12`). Strictly excludes the 13 `M-10`-classified `TD-12` failure/timeout/cancel events
    owned by `PYPOST-1669` (4 in `library_manager_service.py`, 9 in `git_service.py`), while
    retaining `git_binary_not_found` (`:219`) per `PYPOST-1617/60-tech-debt.md:163`. Excludes
    other Sprint 2134 chains (`PYPOST-1743`, `PYPOST-1744`, `PYPOST-1746`), `LibraryPresenter` /
    `LibraryOperationWorker` (`PYPOST-1654`), Git counters (`PYPOST-1662`), URL redaction
    (`PYPOST-1666`), Git auth hardening (`PYPOST-1628`), and distributed tracing / OTel spans.
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1745/20-architecture.md`.
  - Context wrapping: private `_library_operation_context(operation, library_id)` helper wrapping
    `ensure_execution_context()` + `DEBUG library_operation_started operation=%s library_id=%s
    execution_id=%s` across all 10 `LibraryManagerService` entry points (`inspect`, `status`,
    `clone`, `check_dirty`, `list_branches`, `pull`, `commit`, `push`, `switch_branch`, `delete`);
    `with ensure_execution_context():` across all 19 `GitLibraryService` public operations (12
    primary + 7 `*_at` delegates) so nested calls share one outer 16-hex `execution_id` and direct
    calls mint their own.
  - Subprocess spawn & cross-thread termination: hoist `subcommand = args[0] if args else "unknown"`
    and `eid = execution_id_or_dash()` before `subprocess.Popen` (`git_service.py:207`); emit
    `DEBUG git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` immediately post-`Popen`
    before `_on_cancel` registration (Epic AC-4); pass captured `execution_id=eid` into
    `_terminate_process_tree(proc, execution_id=eid)` from both `_on_cancel` and timeout paths so
    cross-thread termination logs carry the spawning operation's exact `execution_id` without
    cancelling-thread context bleed.
  - Event partition & regression audit: complete 37-existing + 2-new in-scope event matrix and
    strict 13-event untouched `TD-12` (`PYPOST-1669`) partition verified against live HEAD
    `10ae2823`; zero exact-string log assertions in existing suites.
  - Step 3 red repro designed: `tests/test_git_execution_id_propagation.py`
    (`pytestmark = pytest.mark.timeout(30)`, offline local bare repo `clone`/`pull`, consecutive
    distinct IDs, direct `GitLibraryService` + `*_at` mint/inherit, deterministic cross-thread
    `_on_cancel` → `_terminate_process_tree`, and `propagate = False` isolated ERROR capture for
    `git_binary_not_found` and `TD-12` boundary verification with `+0` root ERROR drift).
- [x] **STEP 3: Failing Repro Test**
  - Red test suite: `tests/test_git_execution_id_propagation.py` (6/6 collected, 6/6 failed red in
    4.68s via `td-log run test --task PYPOST-1745 -- make test PYTEST_ARGS="tests/test_git_execution_id_propagation.py"`,
    `make lint` exit 0).
  - Verified red failure reasons (zero import/syntax/setup errors, zero production edits, `+0`
    root ERROR drift via `_capture_isolated_logs`):
    1. `test_library_manager_clone_and_pull_share_single_execution_id_across_subprocesses`: missing
       `library_operation_started operation=clone library_id=lib-corr` on
       `pypost.core.library_manager_service`.
    2. `test_consecutive_library_manager_operations_mint_distinct_ids_and_correlate_nested_calls`:
       missing `library_operation_started operation=clone library_id=lib-seq` on
       `pypost.core.library_manager_service`.
    3. `test_direct_git_service_calls_mint_distinct_ids_and_inherit_outer_context`: missing 16-hex
       `execution_id` on `git_check_dirty_started`.
    4. `test_cross_thread_cancellation_correlates_process_tree_termination`: missing
       `git_subprocess_spawned` (and `git_process_tree_terminated` lacks `execution_id`).
    5. `test_git_binary_not_found_emits_execution_id_isolated`: missing `execution_id` on
       `git_binary_not_found`.
    6. `test_td12_excluded_failure_and_cancel_events_remain_untouched`: missing `execution_id` on
       in-scope `git_clone_started` alongside isolated `TD-12` boundary checks.
  - Note: `_make_library_manager` clears `connection_store.legacy_base_dir = None` after
    `LibraryManagerService(...)` init to work around a pre-existing unrelated bug where
    `LibraryConnectionStore.add()` calls `load()` with `legacy_base_dir`, discovering the
    just-cloned directory and raising `"already connected"` (candidate Step 7 follow-up).
- [x] **STEP 4: Development**
  - [x] Iteration 1 (`pypost/core/library_manager_service.py`): added private
    `_library_operation_context(self, operation: str, library_id: str) -> Iterator[str]` wrapping
    `ensure_execution_context()` and emitting `DEBUG library_operation_started operation=%s
    library_id=%s execution_id=%s`; wrapped all 10 public entry points (`inspect`, `status`,
    `clone`, `check_dirty`, `list_branches`, `pull`, `commit`, `push`, `switch_branch`, `delete`);
    appended `execution_id=%s` (`execution_id_or_dash()`) to the 2 existing in-scope log sites
    (`library_manager_get_connection_lookup`, `library_clone_cleanup_skipped`); left all 4
    excluded `TD-12` (`PYPOST-1669`) sites and `LibraryManagerProtocol` untouched.
  - [x] Iteration 2 (`pypost/core/git_service.py`): wrapped all 19 public Git operations (12
    primary + 7 `*_at` delegates) in `with ensure_execution_context():`; hoisted `subcommand` and
    `eid = execution_id_or_dash()` before `subprocess.Popen` in `_run_git`, emitted
    `DEBUG git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` immediately post-`Popen`
    before `_on_cancel` registration (Epic AC-4), and passed `execution_id=eid` into
    `_terminate_process_tree(proc, execution_id=eid)` from both `_on_cancel` and timeout paths;
    updated `_terminate_process_tree` with optional `execution_id: Optional[str] = None` resolving
    `eid = execution_id_or_dash(execution_id)` across all 3 termination sites; appended
    `execution_id=%s` to all 35 existing in-scope log sites (including `TD-6`-retained
    `git_binary_not_found`); left all 9 excluded `TD-12` (`PYPOST-1669`) sites strictly untouched.
  - [x] Verification (Make-only):
    - Targeted suite via `td-log run test --task PYPOST-1745 -- make test PYTEST_ARGS="... (8 files)"`:
      exit `0` (`7 passed, 1 skipped` — `tests/test_git_execution_id_propagation.py` and all 6 fast
      regression/guardrail suites green; `tests/integration/test_git_cancel_process_tree.py` also
      verified separately via `make test PYTEST_ARGS="-m slow tests/integration/test_git_cancel_process_tree.py"`
      -> `1 passed` in `2.41s`).
    - Root-logger ERROR drift check (`make test PYTEST_ARGS="tests/test_git_execution_id_propagation.py
      --log-file=... --log-file-level=WARNING"`): exit `0`, `0` root-logger `ERROR` lines (`+0` drift).
    - `make lint`: exit `0` (test lint baseline, flake8 `pypost/`, markdown lint, relative links).
    - `make check-complexity`: exit `0` (`115 entries checked, 0 violations`).
    - `make typecheck`: exit `0` (`mypy baseline OK`, 175 known errors, zero raises).
    - `make check-baseline-metrics`: exit `0` (zero `FILE_CAPS` raises).
    - `make verify-ai-tasks`: exit `0`.
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1745/40-code-cleanup.md`.
  - Scoped cleanup edits (strictly within `PYPOST-1745` diff; zero `TD-12` edits, zero protocol
    changes, `doc/dev/logging.md` untouched):
    - `pypost/core/library_manager_service.py`: grouped stdlib imports (`import contextlib`,
      `import logging`, `import shutil` before `from ... import ...`) within the modified import
      hunk.
    - `tests/test_git_execution_id_propagation.py`: added one-line docstrings to
      `_extract_hex_execution_id` and `_extract_raw_execution_id`, and typed `_tracked_register`
      with `Callable[[], None]`.
  - Audited `pypost/core/library_manager_service.py`, `pypost/core/git_service.py`, and
    `tests/test_git_execution_id_propagation.py` for unused imports/variables, dead code, debug
    prints, merge conflicts, >100-char lines, explicit pytest timeouts (`pytestmark =
    pytest.mark.timeout(30)`), and `TD-12` boundary compliance (all clean).
  - Make-only verification: `make lint` (exit `0`), `make check-complexity` (exit `0`, 115 entries,
    0 violations), `make typecheck` (exit `0`, mypy baseline 175 known errors),
    `make check-baseline-metrics` (exit `0`), `make verify-ai-tasks` (exit `0`), and targeted
    7-file test suite via `td-log run test --task PYPOST-1745 -- make test PYTEST_ARGS="..."`
    (exit `0`, `7/7` passed, `0` failed, `0` skipped in `22.21s`).
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1745/50-observability.md`.
  - Audited all **39** in-scope log sites (**3** in `pypost/core/library_manager_service.py`
    including new `DEBUG library_operation_started` at `:74` across all 10 wrapped entry points;
    **36** in `pypost/core/git_service.py` including new Epic AC-4 `DEBUG git_subprocess_spawned
    subcommand=%s pid=%s execution_id=%s` at `:243` immediately post-`Popen` at `:219`, cross-thread
    `_terminate_process_tree` at `:157`, `:165`, `:172` with captured `execution_id=eid`, and
    `TD-6`-retained `ERROR git_binary_not_found` at `:231`) for exact live line numbers, syslog
    levels (`1 ERR`, `5 WARNING`, `15 INFO`, `18 DEBUG`), 100% lazy `%` formatting, and
    `execution_id=%s` (`execution_id_or_dash()`).
  - PII / secret-safety audit passed: opaque 16-hex `execution_id` (`-` when unbound), opaque
    `library_id` / `stable_id`, closed `operation` literal, Git verb `subcommand` (`args[0]` across
    all 20 `_run_git` call sites), integer `pid`, and `sanitize_git_url(url)` masked URLs; zero
    `GitAuthConfig` credentials, auth tokens, passwords, or commit message bodies logged; core
    modules strictly Qt-free.
  - Guardrails & scope boundaries verified: `tests/expected_log_allowlist.yaml` untouched
    (`baseline_error_count: 255`, `error_margin: 5`) with `+0` root-logger `ERROR` drift (isolated
    `propagate = False` capture on forced `ERROR` tests); all **13** `TD-12` (`PYPOST-1669`)
    failure/timeout/cancel sites untouched (4 in `library_manager_service.py`, 9 in
    `git_service.py`); zero OpenTelemetry spans, zero high-cardinality Prometheus metric labels,
    zero production/test edits, and `doc/dev/logging.md` untouched in Step 6.
  - Verification (Make-only): `make verify-ai-tasks` (exit `0`, `576 completed tasks; 2 grandfathered
    legacy gaps`) and `make lint` (exit `0`, `408 accepted legacy occurrences`, `flake8 pypost/`
    clean, `17` Markdown files and `19` relative-link files clean).
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1745/60-tech-debt.md`.
  - Summary verdict: `0` P0/P1 blockers introduced by `PYPOST-1745`; `1` unticketed P2 (`High`
    priority, `NON-BLOCKER — pre-existing`) follow-up defect (`TD-1`) surfaced during Step 3.
  - Pre-existing defect verified (`TD-1`, `Jira: _none_`): `LibraryManagerService.__init__`
    (`pypost/core/library_manager_service.py:54`) sets `connection_store.legacy_base_dir =
    git_service.base_dir`; during `LibraryManagerService.clone()` (`:378-434`, called from
    `LibraryPresenter.clone_library()` at `pypost/ui/presenters/library_presenter.py:759-762`),
    `git_service.clone()` writes `<base_dir>/<clone_id>` before `connection_store.add()`
    (`pypost/core/library_connection_store.py:136-152`), whose `load()` (`:52-54`) scans
    `legacy_base_dir` (`_legacy_records` `:73-105`), discovers the just-cloned directory even with
    an already-populated JSON registry, and raises `ValueError("A library with this identity is
    already connected.")` (`:139-140`), causing `clone()`'s rollback (`:417-433`) to delete the
    freshly cloned repo.
  - Quality & testing audit: `do-testing` compliance verified (`pytestmark =
    pytest.mark.timeout(30)` at `tests/test_git_execution_id_propagation.py:27`, zero `time.sleep`,
    bounded waits, `+0` root-logger `ERROR` drift); `+0 CC` on all existing functions across both
    modules (`make check-complexity` `115/0`); `+1 ND` on wrapped methods (`LibraryManagerService.clone`
    and `GitLibraryService.status` moved `ND 4 -> 5`, uncapped, `NON-BLOCKER`); cross-referenced
    already-tracked `PYPOST-1669` (`TD-12`), `PYPOST-1746` (`EID-4`), `PYPOST-1662` (`TD-5`),
    `PYPOST-1666` (`TD-9`), `PYPOST-1654`, and `PYPOST-1628` to avoid duplicate ticketing.
  - Verification (Make-only): `make verify-ai-tasks` and `make lint` run after writing artifacts;
    zero edits to production code, tests, or `doc/`.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/logging.md`:
    - Marked **Library / Git operation** as `PYPOST-1745 (implemented)` in `## Execution Identifiers`
      overview and `### Operation starts` table (keeping `PYPOST-1746` separate).
    - Added `### Git library operations and subprocess spawns (PYPOST-1745)` documenting
      `LibraryManagerService._library_operation_context` across all 10 public entry points
      (`DEBUG library_operation_started`), `GitLibraryService` `ensure_execution_context()` across
      all 19 public operations (12 primary + 7 `*_at` delegates), Epic AC-4
      `DEBUG git_subprocess_spawned subcommand=%s pid=%s execution_id=%s`, cross-thread
      `_on_cancel` / `TimeoutExpired` capture passing `execution_id=eid` to
      `_terminate_process_tree`, the 39-site in-scope enriched set (3 facade + 36 Git service,
      including `TD-6`-retained `git_binary_not_found`), and the 13-site untouched `TD-12`
      (`PYPOST-1669`) boundary.
    - Added `### Git libraries and subprocesses (PYPOST-1745)` under `## Domain Event Catalog`
      covering all 39 in-scope enriched events and listing all 13 excluded `TD-12` (`PYPOST-1669`)
      events without `execution_id`, plus a cross-link to `doc/dev/git_library_service.md`.
  - Verification (Make-only): `make lint` (exit `0` — test lint baseline, `flake8 pypost/`,
    `17` Markdown files, `19` relative-link files clean) and `make verify-ai-tasks` (exit `0`,
    `576 completed tasks; 2 grandfathered legacy gaps`); zero edits to production code or tests.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1745/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1745/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1745/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1745/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1745/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
