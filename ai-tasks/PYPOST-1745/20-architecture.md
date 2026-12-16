# PYPOST-1745: Propagate `execution_id` across Git library operations and subprocess spawns

## Research

### Inputs and Verified Codebase Baseline

Inspected live HEAD `10ae2823` alongside approved requirements
(`ai-tasks/PYPOST-1745/10-requirements.md`), epic decomposition architecture
(`ai-tasks/PYPOST-1673/20-architecture.md`), epic decomposition notes
(`ai-tasks/PYPOST-1663/decomposition-notes.md`), sibling chain precedent
(`ai-tasks/PYPOST-1743/20-architecture.md`, `tests/test_http_execution_id_propagation.py`),
`doc/dev/logging.md`, and the landed `EID-1` foundation (`pypost/core/execution_context.py`,
102 LOC):

| File | Live LOC | `FILE_CAPS` | Capped Functions (`function-complexity-caps.toml`) | Existing `logger.*` Sites |
| --- | ---: | --- | ---: | --- |
| `pypost/core/execution_context.py` | 102 | Uncapped | 0 | 0 (read-only dependency from `PYPOST-1742`) |
| `pypost/core/library_manager_service.py` | 525 | Uncapped | 0 | **6** (2 in-scope, 4 `TD-12` excluded) |
| `pypost/core/git_service.py` | 1,224 | Uncapped | 0 | **44** (35 in-scope, 9 `TD-12` excluded) |
| `pypost/core/library_manager_protocol.py` | 23 | Uncapped | 0 | 0 (read-only; must not change) |

Verified repository gates and hygiene constraints:

- `.flake8`: `max-line-length = 100`, `extend-select = T201` (zero `print()` in `pypost/`).
- `pyproject.toml` `[tool.mypy]`: `python_version = "3.11"`, `check_untyped_defs = true`,
  `no_implicit_optional = true`, `warn_return_any = true`; `mypy-baseline.json` error count is
  `175` (zero raises permitted).
- `scripts/audit_baseline_metrics.py` and `function-complexity-caps.toml`: neither
  `library_manager_service.py` nor `git_service.py` is capped (`0` entries); zero raises permitted
  anywhere.
- `tests/expected_log_allowlist.yaml`: baseline `255`, margin `5`, and **0 rules** for
  `pypost.core.library_manager_service` or `pypost.core.git_service`; any new test forcing an
  `ERROR` log (such as `git_binary_not_found` or `TD-12` failure boundary checks) must isolate
  logger propagation (`propagate = False`, restored in `finally`) so root `--log-file` ERROR drift
  stays strictly `+0`.

### Runtime Context Propagation Findings (`contextvars`, Threads, and `subprocess.Popen`)

Verification against Python 3.11 standard library documentation
([`contextvars`][py-contextvars], [`subprocess`][py-subprocess]) and live `git_service.py`
confirmed three runtime rules that directly govern the Git library design:

1. **Same-thread synchronous nesting inherits `ContextVar` automatically:**
   `LibraryManagerService` calls `GitLibraryService` synchronously on the same thread (whether on
   the caller thread or inside a background `LibraryOperationWorker` thread). Wrapping entry points
   in `ensure_execution_context()` guarantees that nested hops (`LibraryManagerService.status` →
   `get_connection` + `inspect` → `GitLibraryService.status`, or `LibraryManagerService.pull` →
   `GitLibraryService.pull_at` → `pull` → `check_dirty` → `_run_git` × N) reuse the single outer
   16-hex `execution_id` and always reset the `ContextVar` token in `finally` on return or
   exception.
2. **Cross-thread cancellation callbacks do NOT inherit `contextvars`:**
   In `pypost/core/git_service.py:231-240`, `cancellation_token.register_callback(_on_cancel)`
   registers `_on_cancel`, which is typically invoked from a **different** thread (for example the
   Qt main thread calling `CancellationTokenSource.cancel(...)` while `GitLibraryService._run_git`
   is blocked in `proc.communicate(timeout=t)` on a worker thread). Python `contextvars` are
   thread-local and do not cross into the cancelling thread — and worse, the cancelling thread may
   either have no active context (`None`) or carry an unrelated operation's `execution_id`.
   Capturing `eid = execution_id_or_dash()` on the spawning thread **before** defining `_on_cancel`
   and passing `execution_id=eid` directly into `_terminate_process_tree(proc, execution_id=eid)`
   ensures process-tree termination logs (`git_process_tree_terminated`,
   `git_process_tree_kill_escalated`) always record the spawning operation's exact `execution_id`
   (or `"-"` when the spawning thread itself was unbound, immune to contamination from any
   unrelated `execution_id` on the cancelling thread).
3. **OS subprocesses share zero Python memory or `contextvars`, and `args[0]` is always the Git
   subcommand:**
   `subprocess.Popen` (`git_service.py:207`) isolates child processes into a dedicated process
   group (`start_new_session=True` on POSIX; `CREATE_NEW_PROCESS_GROUP` on Windows) so
   `_terminate_process_tree` can signal the full tree via `os.killpg` / `proc.terminate()`.
   Inspecting all **20** `_run_git(...)` call sites in `git_service.py` (`:352`, `:456`, `:542`,
   `:623`, `:678`, `:684`, `:690`, `:696`, `:713`, `:728`, `:783`, `:788`, `:810`, `:907`,
   `:978`, `:980`, `:995`, `:1009`, `:1012`, `:1059`, `:1062`) confirmed every single caller
   passes the Git subcommand verb (`status`, `clone`, `fetch`, `pull`, `branch`, `rev-parse`,
   `log`, `rev-list`, `remote`, `ls-remote`, `checkout`, `add`, `commit`, `push`) as `args[0]`
   (never leading global flags like `-C` or `-c`, and never raw URLs/secrets in `args[0]`).
   Hoisting the existing `subcommand = args[0] if args else "unknown"` expression (`:242`) above
   `subprocess.Popen` lets `git_subprocess_spawned` emit `subcommand=%s pid=%s execution_id=%s`
   immediately after `Popen` succeeds with zero secret exposure and guaranteed chronological
   ordering ahead of any cancellation termination log.

[py-contextvars]: https://docs.python.org/3/library/contextvars.html
[py-subprocess]: https://docs.python.org/3/library/subprocess.html

### Existing Test-Contract Audit (Zero-Regression Findings)

Grep audit across the entire `tests/` tree and direct inspection of all six covering suites
confirmed **zero** exact-string log equality assertions on any in-scope Git or library event:

| Existing Suite | Relevant Contract Verified | Impact of `PYPOST-1745` |
| --- | --- | --- |
| `tests/test_git_library_service_repro.py` | Substring assertions on event names (`:658-665`: `git_clone_started`, `git_clone_success`, `git_status_started`, `git_status_completed`, `git_check_dirty_started`, `git_list_branches_started`, `git_manifest_discovery_started`, `git_library_deleted`; `:674`: `git_clone_failed`) plus secret-masking assertions (`:676-678`: no `mysecretpass` in logs). | **0 regressions:** appending `execution_id=%s` at the end preserves all substrings and URL sanitization; opaque 16-hex `execution_id` never leaks credentials. |
| `tests/test_forward_cancellation_nested_helpers_repro.py` | Substring assertion (`:237`: `"library_manager_get_connection_lookup stable_id=lib-alpha" in r.message`) and `TD-12` cancel log assertions (`:270-278`: `library_manager_get_connection_cancelled`, `library_manager_list_connections_cancelled`, `library_manager_read_manifest_cancelled`). | **0 regressions:** appending `execution_id=%s` after `stable_id=%s` preserves `:237`; the 3 cancel events are `TD-12`-excluded and untouched. |
| `tests/test_library_manager_protocol_repro.py` | `@runtime_checkable LibraryManagerProtocol` structural check (`list_connections`, `get_connection` with `cancellation_token`). | **0 regressions:** zero signature changes to `LibraryManagerService` or `LibraryManagerProtocol`. |
| `tests/test_library_presenter_cancel_repro.py` | `LibraryPresenter` cooperative cancel/teardown signals and `library_presenter_*` logs (`MagicMock(spec=GitLibraryService)`). | **0 regressions:** `GitLibraryService` public signatures and `LibraryPresenter` remain unchanged. |
| `tests/test_ui_library_manager.py` | `LibraryPresenter` & dialog tests using `MagicMock(spec=GitLibraryService)` and `GitLibraryService(base_dir=tmp_path)`. | **0 regressions:** zero API or return-model changes. |
| `tests/integration/test_git_cancel_process_tree.py` | Live `git clone` process-tree kill verification via `_StallingGitServer` and `/proc`. | **0 regressions:** process-group creation and termination semantics stay identical. |

## Implementation Plan

### Ordered Sequencing (Research → Red Test → Green Implementation → Docs & Gates)

1. **Step 3 — Failing Repro Test (`tests/test_git_execution_id_propagation.py`):**
   Write the offline, deterministic pytest suite (details below) before modifying any production
   code. Run via `make test PYTEST_ARGS="tests/test_git_execution_id_propagation.py"` and verify it
   fails red for the missing `library_operation_started`, `git_subprocess_spawned`, cross-thread
   termination `execution_id`, and `execution_id=<eid>` log fields.
2. **Step 4 — Production Implementation (Qt-free, zero signature breaks, zero `TD-12` edits):**
   - `pypost/core/library_manager_service.py`:
     - Import `Iterator` (`collections.abc`), `contextlib`, and `ensure_execution_context`,
       `execution_id_or_dash` from `pypost.core.execution_context`.
     - Add private `@contextlib.contextmanager` helper
       `_library_operation_context(self, operation: str, library_id: str) -> Iterator[str]` that
       enters `ensure_execution_context() as eid` and emits
       `DEBUG library_operation_started operation=%s library_id=%s execution_id=%s`.
     - Wrap all **10** public library operation entry points (`inspect`, `status`, `clone`,
       `check_dirty`, `list_branches`, `pull`, `commit`, `push`, `switch_branch`, `delete`) in
       `with self._library_operation_context(...):`.
     - Append `execution_id=%s` (using `execution_id_or_dash()`) to the **2** existing in-scope
       log sites (`library_manager_get_connection_lookup` at `:101`,
       `library_clone_cleanup_skipped` at `:397`).
     - Leave all **4** `TD-12`-excluded sites (`:89`, `:110`, `:134`, `:401`) strictly untouched.
   - `pypost/core/git_service.py`:
     - Import `ensure_execution_context` and `execution_id_or_dash` from
       `pypost.core.execution_context`.
     - Wrap all **19** public operation entry points (12 primary: `check_dirty`,
       `discover_manifest`, `clone`, `fetch`, `pull`, `status`, `list_branches`, `checkout`,
       `commit`, `push`, `delete_library`, `delete_library_at`; 7 `*_at` delegates: `commit_at`,
       `push_at`, `check_dirty_at`, `status_at`, `pull_at`, `checkout_at`, `list_branches_at`) in
       `with ensure_execution_context():`.
     - Update `_terminate_process_tree(self, proc, grace_s=0.5, execution_id: Optional[str] = None)`
       to resolve `eid = execution_id_or_dash(execution_id)` and append `execution_id=%s` on all
       3 termination log sites (`:150`, `:157`, `:163`).
     - In `_run_git`: hoist `subcommand = args[0] if args else "unknown"` and capture
       `eid = execution_id_or_dash()` before `try:` (`:206`); emit `execution_id=%s` on
       `TD-6`-retained `git_binary_not_found` (`:219`); immediately after `subprocess.Popen`
       succeeds (before registering `_on_cancel`), emit
       `DEBUG git_subprocess_spawned subcommand=%s pid=%s execution_id=%s`; pass
       `execution_id=eid` into `_terminate_process_tree(proc, execution_id=eid)` from both
       `_on_cancel` (`:238`) and the timeout handler (`:264`).
     - Append `execution_id=%s` (using `execution_id_or_dash()`) to the remaining **31** in-scope
       existing log sites across `check_dirty`, `discover_manifest`, `clone`, `fetch`, `pull`,
       `status`, `list_branches`, `checkout`, `commit`, `push`, `delete_library`, and
       `delete_library_at`.
     - Leave all **9** `TD-12`-excluded sites (`:253`, `:270`, `:357`, `:472`, `:488`, `:550`,
       `:636`, `:815`, `:922`) strictly untouched.
3. **Steps 5–8 — Cleanup, Observability, Tech Debt, Dev Docs, and Gates:**
   - Verify formatting, flake8 (`T201`, line length <= 100), typing (`mypy-baseline.json` <= 175),
     and observability (`50-observability.md`).
   - Record any residual follow-ups in `60-tech-debt.md`.
   - Update `doc/dev/logging.md` (mark **Library / Git operation** implemented for `PYPOST-1745`,
     add `### Git library and subprocess chain (PYPOST-1745)` subsection, and add the
     `### Git libraries (PYPOST-1745)` Domain Event Catalog table with the explicit 13-event
     `TD-12` boundary).
   - Run full Make-only verification gates.

### Mandatory — Failing Repro (next Step 3)

- **File:** `tests/test_git_execution_id_propagation.py` (new).
- **Determinism, timeouts, and allowlist hygiene (`do-testing`, `NFR-4`, `NFR-5`):**
  - Module-level `pytestmark = pytest.mark.timeout(30)`.
  - Zero external network calls: uses a local bare Git remote (`git init --bare -b main`) and seed
    worktree under `tmp_path` with explicit `GIT_AUTHOR_*` / `GIT_COMMITTER_*` environment
    variables (matching `tests/test_git_library_service_repro.py:51-65`).
  - Guard real-`git` tests with `@pytest.mark.skipif(shutil.which("git") is None, reason="git executable not available")`.
  - Bounded waits only (`Event.wait(timeout=5.0)`, `thread.join(timeout=5.0)`, bounded poll loop
    with `time.monotonic()` deadline <= `5.0s`).
  - Helper `_capture_isolated_logs(logger_name, level=logging.DEBUG)` (matching
    `tests/test_http_execution_id_propagation.py:193-226`: attaches an in-memory handler, sets
    `target_logger.propagate = False`, and restores `propagate` and `level` in `finally`) used by
    every test that forces an `ERROR` log (`git_binary_not_found`, `git_clone_failed`,
    `library_clone_cleanup_failed`) so root `--log-file` ERROR drift stays strictly `+0`.
- **Test cases (all fail red before Step 4, verify every AC in `10-requirements.md`):**
  1. `test_library_manager_clone_and_pull_share_single_execution_id_across_subprocesses`:
     - Uses a real `LibraryManagerService` backed by real `GitLibraryService`,
       `LibraryConnectionStore`, and `LocalOverlayManager` under `tmp_path` (with
       `include_predefined=False`).
     - Runs `manager.clone(url=str(bare_origin), library_id="lib-corr")` and asserts:
       - `library_operation_started` (`operation=clone`, `library_id=lib-corr`),
         `git_clone_started`, every `git_subprocess_spawned` (`subcommand=clone`, integer
         `pid > 0`), `git_manifest_discovery_started`, `git_manifest_discovered`, and
         `git_clone_success` all carry the **exact same** 16-hex `execution_id=<eid_clone>`.
       - `get_execution_id() is None` after `clone` returns.
     - Pushes an upstream commit from the seed worktree into `bare_origin`, clears `caplog`, looks
       up the registered `record`, and runs `manager.pull(record)`. Asserts:
       - `library_operation_started` (`operation=pull`, `library_id=lib-corr`),
         `git_pull_started`, nested `git_check_dirty_started`, `git_dirty_tree_clean`, every
         `git_subprocess_spawned` (including both `subcommand=status` and `subcommand=pull`, each
         with integer `pid > 0`), and `git_pull_success` all carry the **exact same** 16-hex
         `execution_id=<eid_pull>`.
       - `eid_clone != eid_pull` and `get_execution_id() is None` after `pull` returns.
  2. `test_consecutive_library_manager_operations_mint_distinct_ids_and_correlate_nested_calls`:
     - Runs consecutive `clone`, `status`, `pull`, and `delete(record, confirmed=True)` through
       `LibraryManagerService`.
     - Asserts all 4 operations mint distinct 16-hex `execution_id` values (`len(set) == 4`).
     - Asserts `status` shares one `execution_id` across `library_operation_started operation=status`,
       `library_manager_get_connection_lookup`, nested `library_operation_started operation=inspect`,
       `git_status_started`, every `git_subprocess_spawned`, and `git_status_completed`.
     - Asserts `delete` shares one `execution_id` across `library_operation_started operation=delete`,
       `library_manager_get_connection_lookup`, and `git_library_deleted`.
  3. `test_direct_git_service_calls_mint_distinct_ids_and_inherit_outer_context`:
     - Invokes `GitLibraryService` directly (`check_dirty_at`, `list_branches_at`, `status_at`,
       `pull_at`) without `LibraryManagerService`:
       - Each direct call mints a valid 16-hex `execution_id` shared across its start log, every
         `git_subprocess_spawned` record (with integer `pid`), nested `check_dirty` (for
         `pull_at`), and completion log; resets `get_execution_id() is None` on exit (including
         when `pull_at` raises `GitDiagnosticError` on a dirty working tree); consecutive direct
         calls mint distinct IDs.
     - Invokes `check_dirty_at`, `list_branches_at`, and `status_at` inside
       `with execution_context("0123456789abcdef"):` and asserts all logs and
       `git_subprocess_spawned` records inherit `"0123456789abcdef"` without minting an inner ID.
  4. `test_cross_thread_cancellation_correlates_process_tree_termination`:
     - Creates a tiny executable local Python stub script (`chmod 0o755`) passed as
       `git_binary=str(fake_git)` that writes its PID to a `ready_file` under `tmp_path` and sleeps
       for 10s (deterministic, <50ms startup, zero sockets).
     - Runs `service.clone(...)` on Worker Thread A inside `with execution_context(op_eid):` with a
       `CancellationTokenSource`.
     - Waits (bounded 5.0s poll) until `ready_file` appears so the child subprocess is live and
       `_on_cancel` is registered, then cancels from Canceller Thread B while Thread B holds a
       **different** `with execution_context("deadbeefcafebabe"):`.
     - Joins Worker Thread A (bounded `timeout=5.0`), verifies `OperationCancelledError` was raised,
       and asserts:
       - `git_subprocess_spawned` (`subcommand=clone`, integer `pid`) carries `execution_id=<op_eid>`;
       - `git_process_tree_terminated` carries `pid=<same pid>` and `execution_id=<op_eid>` (never
         `"-"` and never `"deadbeefcafebabe"`);
       - `TD-12`-excluded `git_command_cancelled` and `git_clone_cancelled` omit `execution_id=`.
     - Also verifies escalation (`git_process_tree_kill_escalated` + `git_process_tree_terminated
       escalated=True`) carries `execution_id=<op_eid>` using a tiny SIGTERM-ignoring stub script
       and `grace_s=0.1` (`WARNING` / `DEBUG` only — `+0` ERROR drift).
  5. `test_git_binary_not_found_emits_execution_id_isolated`:
     - Uses `_capture_isolated_logs("pypost.core.git_service", level=logging.DEBUG)` (`propagate =
       False`, restored in `finally`) so root `--log-file` ERROR drift is strictly `+0`.
     - Instantiates `GitLibraryService(base_dir=tmp_path, git_binary=str(tmp_path / "missing-git"))`.
     - Bound call inside `with execution_context(bound_eid):` (`service.fetch("lib-missing")`)
       raises `GitDiagnosticError(GIT_NOT_INSTALLED)` and emits `git_binary_not_found` with
       `execution_id=<bound_eid>`.
     - Unbound direct call (`service._run_git(["status"])`) raises `GitDiagnosticError` and emits
       `git_binary_not_found` with `execution_id=-`.
  6. `test_td12_excluded_failure_and_cancel_events_remain_untouched`:
     - Uses `_capture_isolated_logs` on both `pypost.core.git_service` and
       `pypost.core.library_manager_service` (`propagate = False`) so forced `ERROR` logs add `+0`
       to root `--log-file`.
     - Triggers `git_clone_failed` (cloning a missing local directory) and pre-cancelled
       `library_manager_list_connections_cancelled`, `library_manager_get_connection_cancelled`,
       and `library_manager_read_manifest_cancelled`.
     - Asserts every emitted `TD-12` record is present and does **not** contain `"execution_id="`.
- **Why it fails red before Step 4:** neither `library_manager_service.py` nor `git_service.py`
  currently imports `execution_context`, emits `library_operation_started` or
  `git_subprocess_spawned`, passes `execution_id` across `_on_cancel`, or appends `execution_id=%s`
  on any of the 37 existing in-scope log sites, so the suite fails deterministically on the exact
  missing correlation behavior while remaining 100% offline and bounded.

## Architecture

### System Module Diagram

```mermaid
flowchart LR
    EC["pypost/core/execution_context.py<br/>(Qt-free ContextVar helpers, PYPOST-1742)"]
    LMS["pypost/core/library_manager_service.py<br/>(LibraryManagerService: 10 wrapped entry points,<br/>_library_operation_context, 2 existing + 1 new event)"]
    GLS["pypost/core/git_service.py<br/>(GitLibraryService: 19 wrapped public ops,<br/>_run_git post-Popen spawn + _on_cancel capture,<br/>35 existing + 1 new event)"]
    GIT["OS git subprocess & process group<br/>(subprocess.Popen at :207; pid + subcommand)"]
    T12["Downstream PYPOST-1669 (TD-12)<br/>(13 untouched M-10 failure/timeout/cancel events)"]
    DOC["doc/dev/logging.md<br/>(Operation starts, Git correlation, catalog)"]

    EC --> LMS
    EC --> GLS
    LMS -->|"ensure_execution_context() reuses outer eid"| GLS
    GLS -->|"Popen -> git_subprocess_spawned(subcommand, pid, eid)"| GIT
    GLS -.->|"active ContextVar ready for reuse"| T12
    LMS -.->|"active ContextVar ready for reuse"| T12
    LMS -.documented in.-> DOC
    GLS -.documented in.-> DOC
```

### Cross-Component and Cross-Thread Propagation Flow

```mermaid
sequenceDiagram
    participant Caller as Caller / LibraryOperationWorker Thread
    participant LMS as LibraryManagerService
    participant GLS as GitLibraryService
    participant Proc as OS git Process Group
    participant Cancel as Cancelling Thread (e.g. Qt UI)

    Caller->>LMS: pull(record) [or clone / status / delete / ...]
    LMS->>LMS: with _library_operation_context("pull", record.stable_id) -> ensure_execution_context() as eid
    LMS->>LMS: DEBUG library_operation_started operation=pull library_id=... execution_id=eid
    LMS->>GLS: pull_at(...) / pull(...)
    GLS->>GLS: with ensure_execution_context() [reuses outer eid]
    GLS->>GLS: INFO git_pull_started ... execution_id=eid
    GLS->>GLS: nested check_dirty(...) -> ensure_execution_context() [reuses outer eid]
    GLS->>GLS: DEBUG git_check_dirty_started ... execution_id=eid
    GLS->>GLS: _run_git(["status", ...]): capture subcommand & eid = execution_id_or_dash()
    GLS->>Proc: subprocess.Popen(cmd, start_new_session=True)
    GLS->>GLS: DEBUG git_subprocess_spawned subcommand=status pid=P1 execution_id=eid
    GLS->>GLS: DEBUG git_dirty_tree_clean ... execution_id=eid
    GLS->>GLS: _run_git(["pull", ...]): capture subcommand & eid = execution_id_or_dash()
    GLS->>Proc: subprocess.Popen(cmd, start_new_session=True)
    GLS->>GLS: DEBUG git_subprocess_spawned subcommand=pull pid=P2 execution_id=eid
    alt Cancelled from another thread
        Cancel->>GLS: CancellationToken.cancel() -> _on_cancel() [captures eid]
        GLS->>Proc: _terminate_process_tree(proc, execution_id=eid) -> killpg
        GLS->>GLS: DEBUG git_process_tree_terminated pid=P2 escalated=... execution_id=eid
        Note over GLS: TD-12 git_command_cancelled left untouched for PYPOST-1669
    else Completes normally
        GLS->>GLS: INFO git_pull_success ... execution_id=eid
    end
    GLS-->>LMS: return GitOperationResult (inner ContextVar reset)
    LMS-->>Caller: return GitOperationResult (outer ContextVar reset)
```

### Module Responsibilities and Dependencies

| Module | Role in `PYPOST-1745` | Dependencies | Qt-Free? |
| --- | --- | --- | --- |
| `pypost/core/execution_context.py` *(read-only)* | Owns `_current_execution_id` `ContextVar`, `ensure_execution_context()`, and `execution_id_or_dash()`. | Stdlib only (`contextlib`, `contextvars`, `uuid`) | Yes |
| `pypost/core/library_manager_service.py` | Wraps all 10 public library operation entry points in `_library_operation_context` (ensuring one outer `execution_id` and logging `library_operation_started`), enriches its 2 in-scope existing log sites, and leaves its 4 `TD-12` sites untouched. | `pypost.core.execution_context`, `pypost.core.git_service` | Yes |
| `pypost/core/git_service.py` | Wraps all 19 public Git operations in `ensure_execution_context()`, emits `git_subprocess_spawned` immediately post-`Popen` (`:207`), passes captured `eid` across `_on_cancel` into `_terminate_process_tree`, enriches all 35 existing in-scope log sites (including `TD-6`-retained `git_binary_not_found`), and leaves all 9 `TD-12` sites untouched. | `pypost.core.execution_context` | Yes |
| `doc/dev/logging.md` | Marks **Library / Git operation** as implemented (`PYPOST-1745`), documents the Git library & subprocess correlation rules, and adds the `### Git libraries (PYPOST-1745)` Domain Event Catalog table with the 13-event `TD-12` boundary. | Markdown docs | N/A |

### Architectural Patterns and Key Decisions

| # | Decision | Justification |
| --- | --- | --- |
| D-1 | **Use `ensure_execution_context()` at both `LibraryManagerService` (10 entry points) and `GitLibraryService` (19 public operations)** | Layered facade/service pattern (`doc/dev/logging.md:296`): facade calls mint one outer 16-hex `execution_id` that every nested facade call (`status` → `inspect`), connection lookup (`get_connection`), Git delegate (`*_at` → primary), nested Git helper (`pull`/`checkout` → `check_dirty`, `clone` → `discover_manifest`, `clone` error cleanup → `delete_library_at`), and `_run_git` spawn reuses verbatim; direct `GitLibraryService` calls mint their own ID; caller-provided `execution_context(...)` is respected; `try...finally` token reset guarantees zero leakage across consecutive operations or exceptions. |
| D-2 | **Encapsulate `LibraryManagerService` wrapping + start logging in private `_library_operation_context(self, operation: str, library_id: str)`** | Avoids repeating 10 identical `with ensure_execution_context() as eid: logger.debug(...)` blocks, guarantees uniform field order (`operation=%s library_id=%s execution_id=%s`), logs strictly scalar/opaque fields (never URLs, `GitAuthConfig`, commit messages, or paths), and keeps `LibraryManagerService` signatures and `LibraryManagerProtocol` 100% unchanged. |
| D-3 | **Emit `git_subprocess_spawned` immediately after `subprocess.Popen` succeeds (`git_service.py:207`) and before `_on_cancel` registration** | Satisfies Epic AC-4 directly at the spawn site, uses `subcommand = args[0] if args else "unknown"` (verified across all 20 `_run_git` call sites to be the Git verb with zero secret exposure), and guarantees `git_subprocess_spawned` is always logged chronologically before `git_process_tree_terminated` even if a racing cancellation fires synchronously inside `register_callback`. |
| D-4 | **Capture `eid = execution_id_or_dash()` on the spawning thread and pass `execution_id=eid` explicitly to `_terminate_process_tree(proc, execution_id=eid)`** | Strictly safer than `optional_execution_context(get_execution_id())` inside `_on_cancel`: when bound (`eid = "<16-hex>"`), `_terminate_process_tree` emits the spawning operation's exact ID across threads; when unbound (`eid = "-"`), passing `execution_id="-"` prevents `_terminate_process_tree` from accidentally picking up an unrelated `execution_id` bound on the cancelling thread. Keeping `execution_id: Optional[str] = None` with default `None` preserves 100% compatibility for direct calls `_terminate_process_tree(proc[, grace_s])`. |
| D-5 | **Uniform `execution_id=%s` trailing field via `execution_id_or_dash()` on all 37 existing in-scope sites; zero edits to the 13 `TD-12` sites** | All existing Git/library test log assertions use substring matching on leading event names and `stable_id=...`, so no `execution_id_suffix` special case is needed. Preserves strict rule-based `TD-6` vs `TD-12` (`PYPOST-1669`) ownership while leaving all 13 `TD-12` sites executing inside an active `execution_context` ready for `PYPOST-1669`. |
| D-6 | **Isolate forced `ERROR` logs in `tests/test_git_execution_id_propagation.py` with `propagate = False` (restored in `finally`)** | `pypost.core.git_service` and `pypost.core.library_manager_service` have 0 rules in `tests/expected_log_allowlist.yaml`. Isolation keeps root `--log-file` ERROR drift at strictly `+0` while still directly verifying `TD-6`-retained `git_binary_not_found` and `TD-12` boundary invariants. |

### Exact Context-Wrapping Specification

#### 1. `LibraryManagerService` (`pypost/core/library_manager_service.py`)

Helper added on `LibraryManagerService`:

```python
@contextlib.contextmanager
def _library_operation_context(self, operation: str, library_id: str) -> Iterator[str]:
    """Ensure an active execution context and emit library_operation_started."""
    with ensure_execution_context() as eid:
        logger.debug(
            "library_operation_started operation=%s library_id=%s execution_id=%s",
            operation,
            library_id,
            eid,
        )
        yield eid
```

All **10** wrapped public entry points (exact method, live line, `operation`, `library_id`, and
secret-hygiene check):

| # | Method (Live Line) | Context Wrapper Call | Fields Logged (`DEBUG`) | Secret / PII Safety |
| ---: | --- | --- | --- | --- |
| 1 | `inspect` (`:213`) | `with self._library_operation_context("inspect", record.stable_id):` | `operation=inspect library_id=<stable_id> execution_id=<eid>` | Opaque IDs only; no path/manifest contents |
| 2 | `status` (`:315`) | `with self._library_operation_context("status", stable_id):` | `operation=status library_id=<stable_id> execution_id=<eid>` | Opaque IDs only; nested `get_connection` + `inspect` reuse outer `eid` |
| 3 | `clone` (`:354`) | `with self._library_operation_context("clone", library_id):` | `operation=clone library_id=<library_id> execution_id=<eid>` | Never logs `url` or `auth`; `git_clone_started` logs `sanitize_git_url(url)` |
| 4 | `check_dirty` (`:409`) | `with self._library_operation_context("check_dirty", record.stable_id):` | `operation=check_dirty library_id=<stable_id> execution_id=<eid>` | Opaque IDs only |
| 5 | `list_branches` (`:415`) | `with self._library_operation_context("list_branches", record.stable_id):` | `operation=list_branches library_id=<stable_id> execution_id=<eid>` | Never logs `auth` |
| 6 | `pull` (`:431`) | `with self._library_operation_context("pull", record.stable_id):` | `operation=pull library_id=<stable_id> execution_id=<eid>` | Never logs `auth` |
| 7 | `commit` (`:439`) | `with self._library_operation_context("commit", record.stable_id):` | `operation=commit library_id=<stable_id> execution_id=<eid>` | Never logs commit `message`, `files`, or `auth` |
| 8 | `push` (`:452`) | `with self._library_operation_context("push", record.stable_id):` | `operation=push library_id=<stable_id> execution_id=<eid>` | Never logs `auth` |
| 9 | `switch_branch` (`:467`) | `with self._library_operation_context("switch_branch", record.stable_id):` | `operation=switch_branch library_id=<stable_id> execution_id=<eid>` | Never logs `auth` |
| 10 | `delete` (`:483`) | `with self._library_operation_context("delete", record.stable_id):` | `operation=delete library_id=<stable_id> execution_id=<eid>` | Opaque IDs only; nested `get_connection` + `delete_library_at` reuse outer `eid` |

Unwrapped read/store helpers (`base_dir`, `list_connections`, `get_connection`, `resolve_path`,
`read_manifest`, `list_manifest_collections`, `read_collection`, `connect_local_directory`,
`copy_predefined_library`, `disconnect`) keep identical signatures and `LibraryManagerProtocol`
conformance. When `get_connection` runs inside `status` or `delete`,
`library_manager_get_connection_lookup` inherits the outer `execution_id`; when called standalone,
`execution_id_or_dash()` emits `execution_id=-`.

#### 2. `GitLibraryService` (`pypost/core/git_service.py`)

All **19** public operation entry points wrap their body in `with ensure_execution_context():`:

- **12 primary public operations:** `check_dirty` (`:334`), `discover_manifest` (`:382`),
  `clone` (`:402`), `fetch` (`:518`), `pull` (`:572`), `status` (`:658`), `list_branches`
  (`:792`), `checkout` (`:856`), `commit` (`:946`), `push` (`:1027`), `delete_library` (`:1095`),
  `delete_library_at` (`:1116`).
- **7 path-aware `*_at` delegates:** `commit_at` (`:1125`), `push_at` (`:1144`),
  `check_dirty_at` (`:1165`), `status_at` (`:1171`), `pull_at` (`:1175`), `checkout_at`
  (`:1196`), `list_branches_at` (`:1217`).
- **2 pure utility methods (unwrapped, unchanged):** `get_library_dir` (`:104`),
  `is_git_installed` (`:120`).

#### 3. `_run_git` and `_terminate_process_tree` Exact Wiring (`pypost/core/git_service.py`)

```python
def _terminate_process_tree(
    self,
    proc: subprocess.Popen[str],
    grace_s: float = 0.5,
    execution_id: Optional[str] = None,
) -> None:
    """Terminate a spawned git process and its entire child process tree."""
    if proc.poll() is not None:
        return
    eid = execution_id_or_dash(execution_id)
    ...
    # :150 -> logger.debug("git_process_tree_terminated pid=%s escalated=%s execution_id=%s", proc.pid, False, eid)
    # :157 -> logger.warning("git_process_tree_kill_escalated pid=%s grace_s=%s execution_id=%s", proc.pid, grace_s, eid)
    # :163 -> logger.debug("git_process_tree_terminated pid=%s escalated=%s execution_id=%s", proc.pid, True, eid)
```

In `_run_git` (`:196-265`):

```python
subcommand = args[0] if args else "unknown"
eid = execution_id_or_dash()
...
with transient_git_auth_env(auth) as env:
    try:
        proc = subprocess.Popen(...)
    except FileNotFoundError as exc:
        logger.error(
            "git_binary_not_found binary=%s error=%s execution_id=%s",
            self.git_binary,
            exc,
            eid,
        )
        raise GitDiagnosticError(...) from exc

    logger.debug(
        "git_subprocess_spawned subcommand=%s pid=%s execution_id=%s",
        subcommand,
        proc.pid,
        eid,
    )

    proc_lock = threading.Lock()
    proc_done = False
    cancelled_flag = threading.Event()
    unregister: Optional[Callable[[], None]] = None

    if cancellation_token is not None:

        def _on_cancel() -> None:
            cancelled_flag.set()
            with proc_lock:
                if proc_done:
                    return
                self._terminate_process_tree(proc, execution_id=eid)

        unregister = cancellation_token.register_callback(_on_cancel)
    ...
    except subprocess.TimeoutExpired as exc:
        with proc_lock:
            if not proc_done:
                self._terminate_process_tree(proc, execution_id=eid)
        ...
```

### Complete Event Matrix (37 Existing + 2 New In-Scope; 13 Strictly Untouched `TD-12`)

Every existing `logger.*` call site in `library_manager_service.py` (**6**) and `git_service.py`
(**44**) is accounted for below (`37 + 13 = 50`, zero overlap, zero omissions), plus the **2** new
event types.

#### A. In-Scope Events (`PYPOST-1745` — 2 New Event Types + 37 Existing Call Sites)

##### `pypost/core/library_manager_service.py` (1 New Event Type + 2 Existing Call Sites)

| # | Live Line | Level | Target Format | PII / Credential Safety |
| ---: | ---: | --- | --- | --- |
| N1 | *(new, `_library_operation_context`)* | `DEBUG` | `library_operation_started operation=%s library_id=%s execution_id=%s` | Closed literal `operation` + opaque `library_id` + opaque `execution_id`; zero URLs/auth/messages |
| 1 | 101 | `DEBUG` | `library_manager_get_connection_lookup stable_id=%s execution_id=%s` | Opaque `stable_id` + `execution_id`; preserves leading substring (`test_forward_cancellation_nested_helpers_repro.py:237`) |
| 2 | 397 | `WARNING` | `library_clone_cleanup_skipped library_id=%s execution_id=%s` | Opaque `library_id` + `execution_id` |

##### `pypost/core/git_service.py` (1 New Call Site + 35 Existing Call Sites)

| # | Live Line | Level | Target Format | PII / Credential Safety |
| ---: | ---: | --- | --- | --- |
| N2 | 207 *(new, post-Popen)* | `DEBUG` | `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` | **Epic AC-4:** Git verb `args[0]` only (never raw URL/args/auth) + integer `pid` + opaque `execution_id` |
| 3 | 150 | `DEBUG` | `git_process_tree_terminated pid=%s escalated=%s execution_id=%s` | Integer `pid`, bool `False`, captured `eid` (cross-thread safe) |
| 4 | 157 | `WARNING` | `git_process_tree_kill_escalated pid=%s grace_s=%s execution_id=%s` | Integer `pid`, scalar `grace_s`, captured `eid` (cross-thread safe) |
| 5 | 163 | `DEBUG` | `git_process_tree_terminated pid=%s escalated=%s execution_id=%s` | Integer `pid`, bool `True`, captured `eid` (cross-thread safe) |
| 6 | 219 | `ERROR` | `git_binary_not_found binary=%s error=%s execution_id=%s` | **`TD-6`-retained** (`60-tech-debt.md:163`); binary path + OS error + `eid` |
| 7 | 345 | `DEBUG` | `git_check_dirty_started library_id=%s execution_id=%s` | Opaque IDs only |
| 8 | 348 | `DEBUG` | `git_check_dirty_skipped_no_repo library_id=%s execution_id=%s` | Opaque IDs only |
| 9 | 372 | `DEBUG` | `git_dirty_tree_detected library_id=%s count=%d files=%s execution_id=%s` | Relative repo paths only; no credentials |
| 10 | 379 | `DEBUG` | `git_dirty_tree_clean library_id=%s execution_id=%s` | Opaque IDs only |
| 11 | 384 | `DEBUG` | `git_manifest_discovery_started library_id=%s execution_id=%s` | Opaque IDs only |
| 12 | 387 | `DEBUG` | `git_manifest_not_found library_id=%s reason=no_repo_dir execution_id=%s` | Opaque IDs + static reason |
| 13 | 393 | `DEBUG` | `git_manifest_discovered library_id=%s path=%s execution_id=%s` | Local manifest path + opaque IDs |
| 14 | 399 | `DEBUG` | `git_manifest_not_found library_id=%s execution_id=%s` | Opaque IDs only |
| 15 | 435 | `INFO` | `git_clone_started library_id=%s url=%s branch=%s force=%s execution_id=%s` | Preserves `sanitized_url = sanitize_git_url(url)` credential masking |
| 16 | 445 | `WARNING` | `git_clone_destination_not_empty path=%s execution_id=%s` | Local dir path + opaque `execution_id` |
| 17 | 451 | `INFO` | `git_clone_force_clearing_destination path=%s execution_id=%s` | Local dir path + opaque `execution_id` |
| 18 | 502 | `INFO` | `git_clone_success library_id=%s path=%s manifest=%s execution_id=%s` | Local paths + opaque IDs |
| 19 | 539 | `INFO` | `git_fetch_started library_id=%s remote=%s execution_id=%s` | Remote alias (`origin`) + opaque IDs |
| 20 | 563 | `INFO` | `git_fetch_success library_id=%s remote=%s execution_id=%s` | Remote alias + opaque IDs |
| 21 | 598 | `INFO` | `git_pull_started library_id=%s remote=%s branch=%s force=%s execution_id=%s` | Remote alias, branch, bool + opaque IDs |
| 22 | 611 | `WARNING` | `git_pull_blocked_dirty_tree library_id=%s files=%s execution_id=%s` | Relative dirty filenames + opaque IDs |
| 23 | 649 | `INFO` | `git_pull_success library_id=%s remote=%s execution_id=%s` | Remote alias + opaque IDs |
| 24 | 673 | `DEBUG` | `git_status_started library_id=%s execution_id=%s` | Opaque IDs only |
| 25 | 748 | `DEBUG` | `git_status_completed library_id=%s branch=%s clean=%s ahead=%d behind=%d dirty_count=%d untracked_count=%d execution_id=%s` | Branch + scalar counts + opaque IDs |
| 26 | 807 | `DEBUG` | `git_list_branches_started library_id=%s execution_id=%s` | Opaque IDs only |
| 27 | 849 | `DEBUG` | `git_list_branches_completed library_id=%s count=%d execution_id=%s` | Count + opaque IDs |
| 28 | 882 | `INFO` | `git_checkout_started library_id=%s branch=%s create=%s force=%s execution_id=%s` | Branch + flags + opaque IDs |
| 29 | 895 | `WARNING` | `git_checkout_blocked_dirty_tree library_id=%s files=%s execution_id=%s` | Relative dirty filenames + opaque IDs |
| 30 | 936 | `INFO` | `git_checkout_success library_id=%s branch=%s execution_id=%s` | Branch + opaque IDs |
| 31 | 967 | `INFO` | `git_commit_started library_id=%s execution_id=%s` | Opaque IDs only (never logs commit message) |
| 32 | 1015 | `INFO` | `git_commit_success library_id=%s hash=%s execution_id=%s` | Commit SHA + opaque IDs |
| 33 | 1050 | `INFO` | `git_push_started library_id=%s remote=%s branch=%s execution_id=%s` | Remote alias, branch + opaque IDs |
| 34 | 1085 | `INFO` | `git_push_success library_id=%s branch=%s execution_id=%s` | Branch + opaque IDs |
| 35 | 1107 | `INFO` | `git_library_deleted library_id=%s path=%s execution_id=%s` | Local path + opaque IDs |
| 36 | 1109 | `DEBUG` | `git_library_delete_skipped_not_found library_id=%s path=%s execution_id=%s` | Local path + opaque IDs |
| 37 | 1122 | `INFO` | `git_library_deleted library_id=%s execution_id=%s` | Opaque IDs only |

#### B. Strictly Untouched Partition (`TD-12` / `PYPOST-1669` `M-10` — 13 Events / 13 Call Sites)

All 13 events below remain **byte-for-byte untouched** in `PYPOST-1745`. Because their enclosing
operations now run inside `ensure_execution_context()`, `PYPOST-1669` will enrich them directly via
`execution_id_or_dash()` with zero extra propagation plumbing.

| # | Module | Live Line | Level | Event Name | `M-10` Category / Owner |
| ---: | --- | ---: | --- | --- | --- |
| 1 | `pypost/core/library_manager_service.py` | 89 | `DEBUG` | `library_manager_list_connections_cancelled` | Cancel — `PYPOST-1669` (`TD-12`) |
| 2 | `pypost/core/library_manager_service.py` | 110 | `DEBUG` | `library_manager_get_connection_cancelled` | Cancel — `PYPOST-1669` (`TD-12`) |
| 3 | `pypost/core/library_manager_service.py` | 134 | `DEBUG` | `library_manager_read_manifest_cancelled` | Cancel — `PYPOST-1669` (`TD-12`) |
| 4 | `pypost/core/library_manager_service.py` | 401 | `ERROR` | `library_clone_cleanup_failed` | Failure — `PYPOST-1669` (`TD-12`) |
| 5 | `pypost/core/git_service.py` | 253 | `INFO` | `git_command_cancelled` | Cancel — `PYPOST-1669` (`TD-12`) |
| 6 | `pypost/core/git_service.py` | 270 | `ERROR` | `git_command_timeout` | Timeout — `PYPOST-1669` (`TD-12`) |
| 7 | `pypost/core/git_service.py` | 357 | `WARNING` | `git_status_check_failed` | Failure — `PYPOST-1669` (`TD-12`) |
| 8 | `pypost/core/git_service.py` | 472 | `INFO` | `git_clone_cancelled` | Cancel — `PYPOST-1669` (`TD-12`) |
| 9 | `pypost/core/git_service.py` | 488 | `ERROR` | `git_clone_failed` | Failure — `PYPOST-1669` (`TD-12`) |
| 10 | `pypost/core/git_service.py` | 550 | `ERROR` | `git_fetch_failed` | Failure — `PYPOST-1669` (`TD-12`) |
| 11 | `pypost/core/git_service.py` | 636 | `ERROR` | `git_pull_failed` | Failure — `PYPOST-1669` (`TD-12`) |
| 12 | `pypost/core/git_service.py` | 815 | `WARNING` | `git_list_branches_failed` | Failure — `PYPOST-1669` (`TD-12`) |
| 13 | `pypost/core/git_service.py` | 922 | `ERROR` | `git_checkout_failed` | Failure — `PYPOST-1669` (`TD-12`) |

### Interfaces and Compatibility Guarantees

- **`LibraryManagerProtocol` (`pypost/core/library_manager_protocol.py`):** untouched (`list_connections`, `get_connection` signatures unchanged).
- **`LibraryManagerService` public API:** all 10 wrapped methods and 10 unwrapped helpers keep
  100% identical parameter names, defaults, types, and return values.
- **`GitLibraryService` public API:** all 19 public operations and 2 utilities keep 100% identical
  parameter names, defaults, types, and return values. Private helper `_terminate_process_tree`
  adds optional trailing `execution_id: Optional[str] = None` (backward-compatible).
- **Qt-free core boundary:** neither `library_manager_service.py` nor `git_service.py` imports
  `PySide6` (`pypost/core/execution_context.py` is stdlib-only).

### Developer Documentation Plan (Step 8 — `doc/dev/logging.md`)

1. Update the `## Execution Identifiers` intro paragraph (`:69-73`) to note `PYPOST-1745` landed
   alongside `PYPOST-1743` and `PYPOST-1744` (leaving `PYPOST-1746` remaining).
2. Update the `### Operation starts` table (`:148`) to mark **Library / Git operation** as
   `PYPOST-1745 (implemented)`.
3. Add `### Git library and subprocess chain (PYPOST-1745)` detailing:
   - `LibraryManagerService` 10-entry-point `_library_operation_context` + `library_operation_started`;
   - `GitLibraryService` 19-operation `ensure_execution_context()` wrapping (nested reuse + direct
     minting);
   - Post-`Popen` `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` (Epic AC-4);
   - Cross-thread `_on_cancel` → `_terminate_process_tree(proc, execution_id=eid)` handoff;
   - Strict 13-event `TD-12` (`PYPOST-1669`) exclusion boundary vs `TD-6`-retained
     `git_binary_not_found`.
4. Add `### Git libraries (PYPOST-1745)` under `## Domain Event Catalog` listing the in-scope
   `library_manager_service` and `git_service` events and explicitly enumerating the 13 excluded
   `TD-12` (`PYPOST-1669`) events.

### Make-Only Verification Strategy (`AGENTS.md`)

All verification runs strictly through `make` targets (never raw `pytest`, `flake8`, or `mypy`):

| Step / Gate | Make Command | Expected Outcome |
| --- | --- | --- |
| Step 3 red repro | `make test PYTEST_ARGS="tests/test_git_execution_id_propagation.py"` | Fails red on missing `execution_id` propagation |
| Step 4 green repro & regression suites | `make test PYTEST_ARGS="tests/test_git_execution_id_propagation.py tests/test_git_library_service_repro.py tests/test_library_manager_protocol_repro.py tests/test_library_presenter_cancel_repro.py tests/test_ui_library_manager.py tests/test_forward_cancellation_nested_helpers_repro.py"` | 100% pass (existing suites unchanged) |
| Live process-tree cancel integration | `make test-slow PYTEST_ARGS="tests/integration/test_git_cancel_process_tree.py"` | 100% pass unchanged |
| Static analysis & doc lint | `make lint` | Exit `0` (flake8 `max-line-length=100`, `T201`, markdown lint) |
| Complexity gate | `make check-complexity` | Exit `0` (zero cap raises) |
| Static typing gate | `make typecheck` | Exit `0` (`mypy-baseline.json` <= `175`) |
| Baseline file-size metrics | `make check-baseline-metrics` | Exit `0` (zero `FILE_CAPS` raises) |
| AI-tasks artifact integrity | `make verify-ai-tasks` | Exit `0` |
| Combined full quality gate | `make check` | Exit `0` (`lint`, `check-complexity`, `test`, `verify-ai-tasks`, `+0` ERROR allowlist drift) |

## Q&A

- **Q: Why wrap the 7 `*_at` delegates in `GitLibraryService` with `ensure_execution_context()` when
  their underlying primary methods (`commit`, `push`, `check_dirty`, `status`, `pull`, `checkout`,
  `list_branches`) already wrap themselves?**
  **A:** `ensure_execution_context()` is an O(1) idempotent `ContextVar` reuse when an outer context
  is already active. Wrapping all 19 public operations ensures the invariant holds at every public
  boundary even if a subclass or test double intercepts the inner method, and matches `AC-1` /
  `FR-3` in `ai-tasks/PYPOST-1745/10-requirements.md`.
- **Q: Why pass `execution_id=eid` explicitly to `_terminate_process_tree` instead of binding
  `optional_execution_context(raw_eid)` inside `_on_cancel`?**
  **A:** If `_run_git` was invoked unbound (`raw_eid is None`) and cancelled from another thread
  that happens to have an unrelated `execution_context` active, `optional_execution_context(None)`
  is a no-op and `_terminate_process_tree` would erroneously log the cancelling thread's unrelated
  `execution_id`. Capturing `eid = execution_id_or_dash()` on the spawning thread (`"<16-hex>"`
  when bound, `"-"` when unbound) and passing `execution_id=eid` explicitly makes cross-thread
  termination correlation exact in both bound and unbound cases while keeping the default
  `execution_id: Optional[str] = None` backward-compatible for direct callers.
- **Q: Why extract `subcommand = args[0] if args else "unknown"` instead of parsing global flags or
  logging `"-"`?**
  **A:** All 20 `_run_git` call sites in `pypost/core/git_service.py` pass the Git subcommand verb
  as `args[0]` with zero leading global flags, and line `:242` already uses
  `subcommand = args[0] if args else "unknown"` for cancellation/timeout logs (`FR-4` in
  `ai-tasks/PYPOST-1745/10-requirements.md:318`). Reusing that exact expression keeps
  `git_subprocess_spawned` consistent with `git_command_cancelled` / `git_command_timeout` and
  guarantees zero URL/credential/commit-message leakage.
- **Q: Why should `library_operation_started` omit `url`, `auth`, and commit `message`?**
  **A:** `library_operation_started` is a high-level correlation marker carrying only
  `operation=%s library_id=%s execution_id=%s`. Omitting `url` (already logged via
  `sanitize_git_url` in `git_clone_started`), `auth`, and commit `message` prevents any possibility
  of credential or user-content leakage at `DEBUG` (`NFR-2`).
