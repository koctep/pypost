# PYPOST-1745: Observability Implementation

`PYPOST-1745` (`EID-5`, child of epic `PYPOST-1663` / `TD-6` / `F-P1-007`) closes observability
audit § 8.4's **Partial** rating for the Git library clone / pull / push operational chain by
propagating a single canonical 16-character lowercase hex `execution_id` (`^[0-9a-f]{16}$`) across:

- `pypost/core/library_manager_service.py` (**3** in-scope log sites: **1** new
  `library_operation_started` emitted via `_library_operation_context` across all **10** wrapped
  public entry points + **2** enriched existing sites; **4** `TD-12` sites strictly untouched), and
- `pypost/core/git_service.py` (**36** in-scope log sites: **1** new Epic AC-4
  `git_subprocess_spawned` emitted immediately post-`subprocess.Popen` + **35** enriched existing
  sites including cross-thread `_terminate_process_tree` and `TD-6`-retained `git_binary_not_found`,
  across all **19** wrapped public Git operations [12 primary + 7 `*_at` delegates]; **9** `TD-12`
  sites strictly untouched).

Together, the two modules carry **39 in-scope log sites** (2 new call sites + 37 enriched existing
sites) and **13 strictly untouched `TD-12` (`PYPOST-1669`) sites** (`39 + 13 = 52` total `logger.*`
calls), with **zero log-level changes**, **zero Prometheus metrics**, **zero OpenTelemetry spans**,
and **zero edits** to `tests/expected_log_allowlist.yaml`, `pypost/core/library_manager_protocol.py`,
or `doc/dev/logging.md`.

## Logging Implementation

### Added Logs

Two new `DEBUG` correlation events (`library_operation_started` and `git_subprocess_spawned`) were
added, and all 37 existing in-scope log sites were enriched with trailing `execution_id=%s` while
preserving their established syslog-compatible severities across
`pypost.core.library_manager_service` and `pypost.core.git_service`:

- **EMERG**: None — application has no emergency-level Git library events.
- **ALERT**: None — operator alerting is handled separately by `AlertManager` (untouched).
- **CRIT**: None — no critical system-wide failures in the Git library operational chain.
- **ERR** (1 in-scope site — `TD-6`-retained):
  - `pypost/core/git_service.py:231` (`_run_git`, `ERROR`) —
    `git_binary_not_found binary=%s error=%s execution_id=%s`: missing `git` executable
    (`FileNotFoundError`), explicitly retained by `TD-6` per `ai-tasks/PYPOST-1617/60-tech-debt.md:163`.
- **WARNING** (5 in-scope sites: 1 facade + 4 Git service):
  - `pypost/core/library_manager_service.py:422` (`clone`) —
    `library_clone_cleanup_skipped library_id=%s execution_id=%s`
  - `pypost/core/git_service.py:165` (`_terminate_process_tree`) —
    `git_process_tree_kill_escalated pid=%s grace_s=%s execution_id=%s` (cross-thread safe)
  - `pypost/core/git_service.py:499` (`clone`) —
    `git_clone_destination_not_empty path=%s execution_id=%s`
  - `pypost/core/git_service.py:691` (`pull`) —
    `git_pull_blocked_dirty_tree library_id=%s files=%s execution_id=%s`
  - `pypost/core/git_service.py:1003` (`checkout`) —
    `git_checkout_blocked_dirty_tree library_id=%s files=%s execution_id=%s`
- **NOTICE**: None — Python stdlib `logging` maps operational lifecycle milestones to `INFO`.
- **INFO** (15 in-scope sites, all `pypost/core/git_service.py`):
  - `:488` (`clone`) — `git_clone_started`
  - `:511` (`clone`) — `git_clone_force_clearing_destination`
  - `:566` (`clone`) — `git_clone_success`
  - `:605` (`fetch`) — `git_fetch_started`
  - `:634` (`fetch`) — `git_fetch_success`
  - `:675` (`pull`) — `git_pull_started`
  - `:730` (`pull`) — `git_pull_success`
  - `:987` (`checkout`) — `git_checkout_started`
  - `:1045` (`checkout`) — `git_checkout_success`
  - `:1082` (`commit`) — `git_commit_started`
  - `:1140` (`commit`) — `git_commit_success`
  - `:1181` (`push`) — `git_push_started`
  - `:1221` (`push`) — `git_push_success`
  - `:1249` (`delete_library`) — `git_library_deleted` (with `path`)
  - `:1271` (`delete_library_at`) — `git_library_deleted`
- **DEBUG** (18 in-scope sites: 2 facade [1 new + 1 existing] + 16 Git service [1 new + 15 existing]):
  - **Facade (`pypost/core/library_manager_service.py` — 2):**
    - `:74` (`_library_operation_context`, **new**) —
      `library_operation_started operation=%s library_id=%s execution_id=%s`
    - `:116` (`get_connection`) —
      `library_manager_get_connection_lookup stable_id=%s execution_id=%s`
  - **Git service (`pypost/core/git_service.py` — 16):**
    - `:157` (`_terminate_process_tree`) — `git_process_tree_terminated` (`escalated=False`)
    - `:172` (`_terminate_process_tree`) — `git_process_tree_terminated` (`escalated=True`)
    - `:243` (`_run_git`, **new, Epic AC-4**) —
      `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s`
    - `:368` (`check_dirty`) — `git_check_dirty_started`
    - `:377` (`check_dirty`) — `git_check_dirty_skipped_no_repo`
    - `:405` (`check_dirty`) — `git_dirty_tree_detected`
    - `:413` (`check_dirty`) — `git_dirty_tree_clean`
    - `:423` (`discover_manifest`) — `git_manifest_discovery_started`
    - `:430` (`discover_manifest`) — `git_manifest_not_found` (`reason=no_repo_dir`)
    - `:440` (`discover_manifest`) — `git_manifest_discovered`
    - `:447` (`discover_manifest`) — `git_manifest_not_found`
    - `:760` (`status`) — `git_status_started`
    - `:841` (`status`) — `git_status_completed`
    - `:902` (`list_branches`) — `git_list_branches_started`
    - `:952` (`list_branches`) — `git_list_branches_completed`
    - `:1256` (`delete_library`) — `git_library_delete_skipped_not_found`

**Log-level appropriateness:** Every existing event retains its exact pre-existing level, and both
new correlation events (`library_operation_started` and `git_subprocess_spawned`) run at `DEBUG` so
default `INFO` production logs remain concise while full per-hop and per-subprocess tracing is
available at `DEBUG`. High-frequency inspections (`status`, `list_branches`, `check_dirty`, manifest
discovery, subprocess spawns, and clean process-tree termination) stay at `DEBUG`; user-visible
repository lifecycle mutations (`clone`, `fetch`, `pull`, `checkout`, `commit`, `push`, `delete`)
stay at `INFO`; safety guards and kill escalations stay at `WARNING`; and missing `git` binary stays
at `ERROR`.

### Complete 39-Site In-Scope Event Audit

#### 1. Library Manager Facade (`pypost/core/library_manager_service.py` — 3 in-scope sites)

Context wrapping: `_library_operation_context(self, operation: str, library_id: str)` (`:71-80`)
wraps `ensure_execution_context() as eid` across all **10** public entry points — `inspect` (`:232`),
`status` (`:338`), `clone` (`:378`), `check_dirty` (`:436`), `list_branches` (`:443`), `pull`
(`:460`), `commit` (`:469`), `push` (`:483`), `switch_branch` (`:499`), and `delete` (`:516`) —
so nested calls share one outer 16-hex `execution_id` and reset the `ContextVar` in `finally`.

| # | Event Name | Live Line & Function | Level | Exact Lazy `%` Format & Correlation Source | PII / Secret Safety |
| ---: | --- | --- | --- | --- | --- |
| 1 | `library_operation_started` (**new**) | `:74` `_library_operation_context` | `DEBUG` | `library_operation_started operation=%s library_id=%s execution_id=%s` (`operation`, `library_id`, `eid`) | Closed literal `operation` + opaque `library_id` + 16-hex `eid`; never logs URLs, `GitAuthConfig`, commit messages, or paths |
| 2 | `library_manager_get_connection_lookup` | `:116` `get_connection` | `DEBUG` | `library_manager_get_connection_lookup stable_id=%s execution_id=%s` (`stable_id`, `execution_id_or_dash()`) | Opaque `stable_id` + `eid` (`-` when standalone); preserves substring prefix in `test_forward_cancellation_nested_helpers_repro.py:237` |
| 3 | `library_clone_cleanup_skipped` | `:422` `clone` | `WARNING` | `library_clone_cleanup_skipped library_id=%s execution_id=%s` (`clone_id`, `execution_id_or_dash()`) | Opaque `clone_id` + inherited `clone` `eid` |

#### 2. Git Library Service (`pypost/core/git_service.py` — 36 in-scope sites)

Context wrapping: all **19** public Git operations wrap their body in `with ensure_execution_context():`
— **12** primary (`check_dirty` `:356`, `discover_manifest` `:420`, `clone` `:454`, `fetch` `:583`,
`pull` `:648`, `status` `:744`, `list_branches` `:886`, `checkout` `:960`, `commit` `:1060`,
`push` `:1157`, `delete_library` `:1236`, `delete_library_at` `:1264`) and **7** path-aware `*_at`
delegates (`commit_at` `:1278`, `push_at` `:1298`, `check_dirty_at` `:1320`, `status_at` `:1327`,
`pull_at` `:1332`, `checkout_at` `:1354`, `list_branches_at` `:1376`).

Cross-thread cancellation correlation: `_run_git` captures `subcommand = args[0] if args else "unknown"`
(`:208`) and `eid = execution_id_or_dash()` (`:209`) on the spawning thread before `subprocess.Popen`
(`:219`), emits `git_subprocess_spawned` (`:243`) before registering `_on_cancel` (`:264`), and passes
`execution_id=eid` explicitly to `_terminate_process_tree(proc, execution_id=eid)` from both
`_on_cancel` (`:262`) and timeout handling (`:286`). `_terminate_process_tree` resolves
`eid = execution_id_or_dash(execution_id)` (`:134`), preventing cross-thread `"-"` fallback or
cancelling-thread context bleed.

| # | Event Name | Live Line & Function | Level | Exact Lazy `%` Format & Correlation Source | PII / Secret Safety |
| ---: | --- | --- | --- | --- | --- |
| 1 | `git_process_tree_terminated` | `:157` `_terminate_process_tree` | `DEBUG` | `git_process_tree_terminated pid=%s escalated=%s execution_id=%s` (`proc.pid`, `False`, `eid`) | Integer `pid`, bool `False`, captured `eid` (cross-thread safe) |
| 2 | `git_process_tree_kill_escalated` | `:165` `_terminate_process_tree` | `WARNING` | `git_process_tree_kill_escalated pid=%s grace_s=%s execution_id=%s` (`proc.pid`, `grace_s`, `eid`) | Integer `pid`, float `grace_s`, captured `eid` (cross-thread safe) |
| 3 | `git_process_tree_terminated` | `:172` `_terminate_process_tree` | `DEBUG` | `git_process_tree_terminated pid=%s escalated=%s execution_id=%s` (`proc.pid`, `True`, `eid`) | Integer `pid`, bool `True`, captured `eid` (cross-thread safe) |
| 4 | `git_binary_not_found` (**`TD-6`-retained**) | `:231` `_run_git` | `ERROR` | `git_binary_not_found binary=%s error=%s execution_id=%s` (`self.git_binary`, `exc`, `eid`) | Binary path, OS `FileNotFoundError`, captured `eid`; zero credentials |
| 5 | `git_subprocess_spawned` (**new, Epic AC-4**) | `:243` `_run_git` | `DEBUG` | `git_subprocess_spawned subcommand=%s pid=%s execution_id=%s` (`subcommand`, `proc.pid`, `eid`) | Git verb `args[0]` only (verified across all 20 `_run_git` call sites; never raw URLs/args/auth) + integer `pid` + `eid` |
| 6 | `git_check_dirty_started` | `:368` `check_dirty` | `DEBUG` | `git_check_dirty_started library_id=%s execution_id=%s` (`library_id`, `execution_id_or_dash()`) | Opaque IDs only |
| 7 | `git_check_dirty_skipped_no_repo` | `:377` `check_dirty` | `DEBUG` | `git_check_dirty_skipped_no_repo library_id=%s execution_id=%s` (`library_id`, `execution_id_or_dash()`) | Opaque IDs only |
| 8 | `git_dirty_tree_detected` | `:405` `check_dirty` | `DEBUG` | `git_dirty_tree_detected library_id=%s count=%d files=%s execution_id=%s` | Opaque IDs + count + relative porcelain filenames; no file contents |
| 9 | `git_dirty_tree_clean` | `:413` `check_dirty` | `DEBUG` | `git_dirty_tree_clean library_id=%s execution_id=%s` (`library_id`, `execution_id_or_dash()`) | Opaque IDs only |
| 10 | `git_manifest_discovery_started` | `:423` `discover_manifest` | `DEBUG` | `git_manifest_discovery_started library_id=%s execution_id=%s` | Opaque IDs only |
| 11 | `git_manifest_not_found` | `:430` `discover_manifest` | `DEBUG` | `git_manifest_not_found library_id=%s reason=no_repo_dir execution_id=%s` | Opaque IDs + static reason token |
| 12 | `git_manifest_discovered` | `:440` `discover_manifest` | `DEBUG` | `git_manifest_discovered library_id=%s path=%s execution_id=%s` | Local manifest path + opaque IDs; no manifest contents |
| 13 | `git_manifest_not_found` | `:447` `discover_manifest` | `DEBUG` | `git_manifest_not_found library_id=%s execution_id=%s` | Opaque IDs only |
| 14 | `git_clone_started` | `:488` `clone` | `INFO` | `git_clone_started library_id=%s url=%s branch=%s force=%s execution_id=%s` | Uses `sanitized_url = sanitize_git_url(url)` (`:487`, masks credentials, sensitive query keys, fragments); never logs `auth` |
| 15 | `git_clone_destination_not_empty` | `:499` `clone` | `WARNING` | `git_clone_destination_not_empty path=%s execution_id=%s` | Local dir path + opaque `eid` |
| 16 | `git_clone_force_clearing_destination` | `:511` `clone` | `INFO` | `git_clone_force_clearing_destination path=%s execution_id=%s` | Local dir path + opaque `eid` |
| 17 | `git_clone_success` | `:566` `clone` | `INFO` | `git_clone_success library_id=%s path=%s manifest=%s execution_id=%s` | Local paths + opaque IDs |
| 18 | `git_fetch_started` | `:605` `fetch` | `INFO` | `git_fetch_started library_id=%s remote=%s execution_id=%s` | Remote alias (`origin`) + opaque IDs; never logs `auth` |
| 19 | `git_fetch_success` | `:634` `fetch` | `INFO` | `git_fetch_success library_id=%s remote=%s execution_id=%s` | Remote alias + opaque IDs |
| 20 | `git_pull_started` | `:675` `pull` | `INFO` | `git_pull_started library_id=%s remote=%s branch=%s force=%s execution_id=%s` | Remote alias, branch, bool + opaque IDs; never logs `auth` |
| 21 | `git_pull_blocked_dirty_tree` | `:691` `pull` | `WARNING` | `git_pull_blocked_dirty_tree library_id=%s files=%s execution_id=%s` | Relative dirty filenames + opaque IDs |
| 22 | `git_pull_success` | `:730` `pull` | `INFO` | `git_pull_success library_id=%s remote=%s execution_id=%s` | Remote alias + opaque IDs |
| 23 | `git_status_started` | `:760` `status` | `DEBUG` | `git_status_started library_id=%s execution_id=%s` | Opaque IDs only |
| 24 | `git_status_completed` | `:841` `status` | `DEBUG` | `git_status_completed library_id=%s branch=%s clean=%s ahead=%d behind=%d dirty_count=%d untracked_count=%d execution_id=%s` | Branch + scalar counts + opaque IDs; never logs `commit_message` or `remote_url` |
| 25 | `git_list_branches_started` | `:902` `list_branches` | `DEBUG` | `git_list_branches_started library_id=%s execution_id=%s` | Opaque IDs only |
| 26 | `git_list_branches_completed` | `:952` `list_branches` | `DEBUG` | `git_list_branches_completed library_id=%s count=%d execution_id=%s` | Scalar branch count + opaque IDs |
| 27 | `git_checkout_started` | `:987` `checkout` | `INFO` | `git_checkout_started library_id=%s branch=%s create=%s force=%s execution_id=%s` | Branch, bool flags + opaque IDs; never logs `auth` |
| 28 | `git_checkout_blocked_dirty_tree` | `:1003` `checkout` | `WARNING` | `git_checkout_blocked_dirty_tree library_id=%s files=%s execution_id=%s` | Relative dirty filenames + opaque IDs |
| 29 | `git_checkout_success` | `:1045` `checkout` | `INFO` | `git_checkout_success library_id=%s branch=%s execution_id=%s` | Branch + opaque IDs |
| 30 | `git_commit_started` | `:1082` `commit` | `INFO` | `git_commit_started library_id=%s execution_id=%s` | Opaque IDs only (never logs commit `message`, `files`, or `auth`) |
| 31 | `git_commit_success` | `:1140` `commit` | `INFO` | `git_commit_success library_id=%s hash=%s execution_id=%s` | Commit SHA + opaque IDs (never logs commit `message`) |
| 32 | `git_push_started` | `:1181` `push` | `INFO` | `git_push_started library_id=%s remote=%s branch=%s execution_id=%s` | Remote alias, branch + opaque IDs; never logs `auth` |
| 33 | `git_push_success` | `:1221` `push` | `INFO` | `git_push_success library_id=%s branch=%s execution_id=%s` | Branch + opaque IDs |
| 34 | `git_library_deleted` | `:1249` `delete_library` | `INFO` | `git_library_deleted library_id=%s path=%s execution_id=%s` | Local path + opaque IDs |
| 35 | `git_library_delete_skipped_not_found` | `:1256` `delete_library` | `DEBUG` | `git_library_delete_skipped_not_found library_id=%s path=%s execution_id=%s` | Local path + opaque IDs |
| 36 | `git_library_deleted` | `:1271` `delete_library_at` | `INFO` | `git_library_deleted library_id=%s execution_id=%s` | Opaque IDs only |

#### 3. Strictly Untouched `TD-12` (`PYPOST-1669`) Sites (13 sites verified)

All **13** `M-10`-classified failure, timeout, and cancellation call sites remain untouched without
`execution_id=` (only indentation/line-wrapping under `with ensure_execution_context():` changed),
while their enclosing operations now execute inside an active `execution_context` ready for
`PYPOST-1669`:

- **`pypost/core/library_manager_service.py` (4 sites):**
  - `:104` (`DEBUG`) `library_manager_list_connections_cancelled`
  - `:129` (`DEBUG`) `library_manager_get_connection_cancelled`
  - `:153` (`DEBUG`) `library_manager_read_manifest_cancelled`
  - `:428` (`ERROR`) `library_clone_cleanup_failed`
- **`pypost/core/git_service.py` (9 sites):**
  - `:275` (`INFO`) `git_command_cancelled`
  - `:292` (`ERROR`) `git_command_timeout`
  - `:390` (`WARNING`) `git_status_check_failed`
  - `:536` (`INFO`) `git_clone_cancelled`
  - `:552` (`ERROR`) `git_clone_failed`
  - `:621` (`ERROR`) `git_fetch_failed`
  - `:717` (`ERROR`) `git_pull_failed`
  - `:916` (`WARNING`) `git_list_branches_failed`
  - `:1031` (`ERROR`) `git_checkout_failed`

### Log Structure

- **Structured logs**: yes — plain-text `<event_name> <key>=<value> ...` following
  `doc/dev/logging.md`, carrying `execution_id=<eid>` (matching the observability audit `M-10`
  identifier pattern `\b([a-z_]*_id|generation|pid)=`).
- **Formatting discipline**: 100% lazy `%` formatting across all 39 in-scope sites (zero f-strings
  in `logger.*` calls; zero `print()` statements — `flake8` `T201` clean).
- **Includes context**: yes — every managed library operation or direct Git operation binds a
  16-character lowercase hex `execution_id` via `ensure_execution_context()` with guaranteed
  `finally` token reset; nested calls share the single outer `execution_id`; consecutive operations
  mint distinct identifiers; unbound direct helper calls cleanly emit `execution_id=-` via
  `execution_id_or_dash()`; cross-thread cancellation callbacks pass captured `execution_id=eid`
  explicitly into `_terminate_process_tree`.
- **Log levels**: `DEBUG` (18), `INFO` (15), `WARNING` (5), `ERROR` (1) — 100% syslog-compatible
  and unchanged on all existing sites.

### PII and Secret-Safety Audit

Audited all 39 in-scope log sites and all context wrappers in
`pypost/core/library_manager_service.py` and `pypost/core/git_service.py`:

1. **Opaque identifiers only:** `execution_id` is a random 16-hex token (`uuid.uuid4().hex[:16]`,
   64 bits of randomness, `"-"` when unbound); `library_id` / `stable_id` are opaque library IDs;
   `operation` is a closed literal (`inspect`, `status`, `clone`, `check_dirty`, `list_branches`,
   `pull`, `commit`, `push`, `switch_branch`, `delete`); `pid` is an OS integer.
2. **Safe subprocess spawn logging (`:243`):** `subcommand = args[0] if args else "unknown"` was
   verified across all **20** `self._run_git(...)` call sites in `git_service.py` (`:384`, `:525`,
   `:612`, `:708`, `:770`, `:776`, `:782`, `:788`, `:805`, `:820`, `:876`, `:881`, `:910`, `:1022`,
   `:1103`, `:1115`, `:1132`, `:1135`, `:1193`, `:1206`) — every caller passes a Git subcommand
   verb (`status`, `clone`, `fetch`, `pull`, `branch`, `rev-parse`, `log`, `rev-list`, `remote`,
   `ls-remote`, `checkout`, `add`, `commit`, `push`), never raw URLs, credentials, or commit text.
3. **Credential masking preserved:** `git_clone_started` (`:488`) continues to log
   `sanitize_git_url(url)` (masking `user:pass@`, sensitive query parameters, and URL fragments).
   Neither module ever logs `GitAuthConfig`, transient auth env vars (`transient_git_auth_env`),
   tokens, passwords, SSH keys, or commit message bodies (`commit` `:1082`, `:1140`; `status`
   `:841`; `_library_operation_context` `:74`).
4. **No large data structures logged:** every added field is a scalar opaque string, closed verb, or
   integer PID.
5. **Qt-free core boundary preserved:** grep confirmed zero `PySide6` imports in
   `pypost/core/library_manager_service.py` and `pypost/core/git_service.py`.

### Test-Log Guardrails and Allowlist Alignment

- **`tests/expected_log_allowlist.yaml` untouched:** `baseline_error_count: 255` and
  `error_margin: 5` remain unchanged, with **0** allowlist rules for
  `pypost.core.library_manager_service` or `pypost.core.git_service`.
- **Zero root-logger `ERROR` drift (`+0`):** both tests in
  `tests/test_git_execution_id_propagation.py` that intentionally trigger `ERROR` logs —
  `test_git_binary_not_found_emits_execution_id_isolated` (`:727`, triggering
  `git_binary_not_found`) and `test_td12_excluded_failure_and_cancel_events_remain_untouched`
  (`:768`, triggering `git_clone_failed`) — capture records through `_capture_isolated_logs`
  (`:69`, setting `target_logger.propagate = False` and restoring `propagate`, `level`, and handler
  list in `finally`), previously verified at **0 root-logger ERROR lines** (`+0` drift) with
  `--log-file-level=WARNING`.

### Explicit Scope Boundaries

Verified via `git diff --name-only` and code inspection:

- **All 13 `TD-12` (`PYPOST-1669`) sites untouched:** 4 in `library_manager_service.py` and 9 in
  `git_service.py` carry zero `execution_id=` additions (verified by automated boundary assertions
  in `tests/test_git_execution_id_propagation.py`).
- **No distributed tracing or OpenTelemetry spans:** zero `opentelemetry` imports, spans,
  `traceparent` propagation, or tracing exporters introduced (`NFR-6`).
- **No high-cardinality Prometheus metric labels:** zero Prometheus metrics or labels added
  (`execution_id` must never be attached as a metric label; Git failure counters belong to
  `PYPOST-1662` / `TD-5`).
- **`doc/dev/logging.md` untouched in Step 6:** documentation updates are reserved for Step 8
  (`td-70-dev-docs`).
- **Unrelated modules untouched:** `tests/expected_log_allowlist.yaml`,
  `pypost/core/library_manager_protocol.py`, `pypost/core/git_auth.py`,
  `pypost/ui/presenters/library_presenter.py`, and `pypost/core/qt/library_operation_worker.py`
  have zero diffs.

## Metrics Implementation (if applicable)

### Performance Metrics

None added in `PYPOST-1745`:

- **Response time**: N/A — Git operation latency histograms and `elapsed_ms` on failure/timeout
  events belong to `PYPOST-1669` (`TD-12`) / future metric work.
- **Throughput**: N/A — Git operation counters belong to `PYPOST-1662` (`TD-5`).
- **Error rate**: N/A — bounded-reason Git failure counters belong to `PYPOST-1662` (`TD-5`).

### Business Metrics

- None — `execution_id` is a per-operation high-cardinality correlation token and must **never** be
  attached as a Prometheus metric label (would cause unbounded time-series cardinality explosion).

### System Health Metrics

- **Resource usage**: Existing process-tree termination and SIGKILL escalation logging
  (`git_process_tree_terminated` `:157`, `:172`; `git_process_tree_kill_escalated` `:165`) now
  correlates directly to the spawning operation via `execution_id`. Runtime overhead is one
  `ContextVar` 16-char `str` token per operation, deterministically reset in `finally`.
- **Component status**: Existing `LibraryManagerService` and `GitLibraryService` lifecycle and
  cancellation semantics remain unchanged; no new threads, queues, or daemons introduced.

## Monitoring Integration

Integration with monitoring systems:

- [ ] Prometheus metrics — N/A for `PYPOST-1745` (high-cardinality `execution_id` excluded from
  metric labels; Git outcome counters tracked in `PYPOST-1662` / `TD-5`).
- [ ] Grafana dashboards — N/A directly in `PYPOST-1745` (log queries can now filter an entire
  library operation — facade start, connection lookup, nested Git checks, every spawned `git`
  subprocess PID, cross-thread process-tree termination, and completion — by
  `execution_id=<16-hex>`).
- [ ] Alerting rules — N/A (`AlertManager` unchanged).
- [x] Log aggregation / grep correlation — all 39 in-scope Git and library events now emit uniform,
  parseable `execution_id=<16-hex>` (`execution_id=-` when unbound), linking
  `LibraryManagerService` → `GitLibraryService` → spawned `git` subprocess PIDs → cross-thread
  process-tree termination and closing audit § 8.4's Git library **Partial** chain.
- Distributed tracing / OpenTelemetry spans (`traceparent`, exporters) remain explicitly out of
  scope (`NFR-6`).

## Validation Results

Validation results:

- [x] All 39 in-scope log sites (3 in `pypost/core/library_manager_service.py`, 36 in
  `pypost/core/git_service.py`, including new `DEBUG library_operation_started`, new Epic AC-4
  `DEBUG git_subprocess_spawned subcommand=%s pid=%s execution_id=%s`, cross-thread
  `_terminate_process_tree`, and `TD-6`-retained `ERROR git_binary_not_found`) audited for exact
  live line numbers, syslog levels, lazy `%` formatting, and `execution_id=%s`.
- [x] All 13 `TD-12` (`PYPOST-1669`) excluded failure, timeout, and cancellation sites verified
  untouched (`4` in `library_manager_service.py`, `9` in `git_service.py`).
- [x] PII and secret-safety audit passed (opaque 16-hex `execution_id`, `library_id`, closed
  `operation`, Git verb `subcommand`, integer `pid`, masked `sanitize_git_url(url)`; zero auth
  credentials, tokens, or commit message bodies leaked; Qt-free core modules verified).
- [x] Large data structures are not logged (scalar fields only added).
- [x] `tests/expected_log_allowlist.yaml` untouched (`baseline_error_count: 255`,
  `error_margin: 5`), with `+0` root-logger `ERROR` drift via isolated capture (`propagate = False`,
  restored in `finally`) on forced `ERROR` tests.
- [x] Scope boundaries verified: zero OTel spans, zero high-cardinality Prometheus metric labels,
  and zero edits to production code, tests, `tests/expected_log_allowlist.yaml`, or
  `doc/dev/logging.md`.
- [x] `make verify-ai-tasks` and `make lint` pass after creating this artifact.

## Notes

- **Zero code, test, allowlist, or `doc/dev/logging.md` modifications in Step 6:** the Step 4/5
  implementation satisfied every observability, Epic AC-4, PII-safety, allowlist, and `TD-12`
  boundary requirement on audit, so Step 6 required no production or test edits.
- **Downstream readiness (`PYPOST-1669` / `TD-12`):** all 13 excluded failure, timeout, and
  cancellation sites already execute inside `ensure_execution_context()` across
  `LibraryManagerService` and `GitLibraryService`, so `PYPOST-1669` can enrich them directly via
  `execution_id_or_dash()` without adding new context-propagation plumbing.
- **Next steps:** Step 7 (`td-60-tech-debt` → `ai-tasks/PYPOST-1745/60-tech-debt.md`) and Step 8
  (`td-70-dev-docs` → mark **Library / Git operation** implemented and document the Git library and
  subprocess correlation chain and catalog in `doc/dev/logging.md`).
