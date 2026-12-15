# PYPOST-1673: Observability Implementation

## Verdict

**Jira/planning-only decomposition task — zero runtime code changes, zero logs or metrics added by
this task.**

`PYPOST-1673` produced planning Markdown and 5 Jira `Debt` children (`PYPOST-1742`–`PYPOST-1746`
under epic [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663), Sprint 2134). At base
HEAD `31548c5f`, zero files under `pypost/`, `tests/`, `Makefile`, or `doc/` changed (`AC-9`;
`40-code-cleanup.md` § Scope), so the template's runtime sections (syslog levels added by this
task, Prometheus series, Grafana dashboards, alerting rules) are `N/A` for `PYPOST-1673` itself.

This task's observability consists of three parts:

1. **Process observability**: step artifacts, Jira worklogs, AC-6 JQL verification, per-issue
   checks, and `make` gate runs.
2. **Downstream observability & logging contract**: the canonical `execution_id` contract,
   sensitive-data hygiene rules, `TD-12` (`PYPOST-1669`) boundary, and
   `tests/expected_log_allowlist.yaml` guardrail handed off to `PYPOST-1742`–`PYPOST-1746`.
3. **Per-child log-site & test-allowlist expectations**: exact live call sites at HEAD `31548c5f`
   and allowlist expectations for each child issue.

## Process Observability

| Signal | Source | What it records |
| --- | --- | --- |
| Task roadmap & artifacts | `ai-tasks/PYPOST-1673/00-roadmap.md`, `10-requirements.md`, `20-architecture.md`, `25-failing-repro.md`, `30-development.md`, `40-code-cleanup.md`, `50-observability.md` | Full Top-Down audit trail (requirements, architecture, Step 3 N/A, Step 4 Jira output, cleanup, observability) |
| Worklogs | Per-subagent worklogs on `PYPOST-1673` (`tokens_used`, `role`, `step`, `step_name`), plus Step 4 estimation worklogs on `PYPOST-1742` (`185m`) and `PYPOST-1743` (`380m`); `PYPOST-1744`–`PYPOST-1746` skipped at `tokens_used: 0` | Effort and token accounting per step and role (execution, review, estimation) |
| AC-6 JQL verification | `00-roadmap.md` § STEP 4 and `30-development.md` § 5 | Positive Sprint 2134 query → `5` (`PYPOST-1742`–`PYPOST-1746`); negative missing-sprint/SP query → `0` |
| Per-issue Jira checks | `jira_get_issue` after every create, Sprint 2134 add, and link update (`30-development.md` § 2–4) | Type `Debt`, parent `PYPOST-1663`, priority `High`, 3 labels, exact summaries, SP (`20` total), Sprint `2134`, `23/23` links (`9 Blocks` + `14 Relates`) |
| Decomposition record | `ai-tasks/PYPOST-1663/decomposition-notes.md` | Provisional `EID-*` → Jira key mapping, SP, DAG order, guardrails, `TD-12` tables, and links |
| Repository gates | `make lint` and `make verify-ai-tasks` (Steps 1–6; `make check` at COMMIT) | Deterministic pass/fail verification via `Makefile` targets only (`AGENTS.md`) |

Every created Jira key, link total, and JQL count is recorded in the repository artifacts so the
run can be audited without chat history.

## Logging Implementation

### Added Logs (This Task)

None (`N/A` — zero production or test files edited by `PYPOST-1673`):

- **EMERG / ALERT / CRIT / ERR / WARNING / NOTICE / INFO / DEBUG**: none added by `PYPOST-1673`.

### Log Structure (Contract Handed Off to `PYPOST-1742`–`PYPOST-1746`)

- **Structured logs**: yes — plain-text PyPost `key=value` convention (`doc/dev/logging.md`),
  using `%` formatting (never f-strings, never `print()`).
- **Canonical correlation field**: `execution_id=%s` (`EXECUTION_ID_FIELD = "execution_id"` in new
  Qt-free module `pypost/core/execution_context.py`). Matches the audit `M-10` identifier regex
  `\b([a-z_]*_id|generation|pid)=` and collides with zero existing entity IDs (`request_id`,
  `instance_id`, `library_id`, `session_id`, `teardown_id`, `generation`, `pid`).
- **Identifier format**: 16-character lowercase hex (`^[0-9a-f]{16}$`, 64-bit random token from
  `uuid.uuid4().hex[:16]`).
- **Missing-context & characterization formatting**:
  - `execution_id_or_dash()` emits `"-"` when no execution context is active so `%s` placeholders
    never fail in isolated unit tests.
  - `execution_id_suffix(eid)` emits `" execution_id=<id>"` when present and `""` when `None`,
    preserving exact log strings in `tests/test_mcp_monitor_loop_characterization.py`.
- **Includes context**: yes — minted once at each of the four operation starts (GUI HTTP send, MCP
  worker start, library operation, MCP tool call) and propagated via `contextvars` within threads
  and AnyIO `run_in_threadpool`, and via explicit handoff across Qt `QThread`, Qt signal closures,
  `threading.Thread`, and `multiprocessing.Pipe` (`MSG_V = 1` optional additive `"execution_id"`).
- **Log levels added across all 5 children**: `DEBUG` only (**3** new events total:
  `library_operation_started`, `git_subprocess_spawned`, `mcp_tool_call_started`); **0** new
  `INFO`, `WARNING`, or `ERROR` events.
- **No secrets, PII, or large data structures**:
  - `execution_id` is an opaque random hex token containing zero user data, URLs, credentials, or
    PII.
  - Existing sensitive-data rules in `doc/dev/logging.md` § Sensitive Data remain binding:
    sanitized URLs via `_error_log_url()` at `WARNING+` and `sse_stream_detected`, counts only for
    MCP args/headers/variables, never raw payloads or large objects.
  - `git_subprocess_spawned` logs `subcommand`, integer `pid`, and `execution_id` only — never raw
    `argv` or remote credentials.
  - `library_operation_started` logs `operation`, `library_id`, and `execution_id` only.
  - `mcp_tool_call_started` logs scalar metadata/counts only — never argument values or secret
    variables.

### Strict `TD-12` (`PYPOST-1669`) Failure / Timeout / Cancel Exclusion

On the § 8.2 HTTP-chain (`PYPOST-1743`) and Git-chain (`PYPOST-1745`) modules, every event matched
by the audit `M-10` classifier (`fail|error|exhaust|abort|crash`, `cancel`, `time(d_)?out`) is
strictly excluded from `PYPOST-1663` and owned by downstream
[PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) (`TD-12`):

- **`PYPOST-1743` (`EID-2`)**: **20** HTTP-chain failure/timeout/cancel log sites (plus
  `request_send_rejected` at `tabs_presenter.py:819`, a pre-mint teardown gate) stay untouched.
- **`PYPOST-1745` (`EID-5`)**: **13** Git/library failure/timeout/cancel log sites (**4** in
  `library_manager_service.py` + **9** in `git_service.py`) stay untouched.
- **Reusability**: every excluded site executes inside an active `execution_context(...)` (or has
  the captured GUI `execution_id`), so `PYPOST-1669` simply reads `execution_id_or_dash()` without
  adding a second propagation mechanism.
- **MCP chain exception**: `mcp_worker_process.py` is outside the HTTP/Git `TD-12` partition;
  `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`) are explicitly
  mandated by `PYPOST-1663` Epic AC-3 (`PYPOST-1744`).

### Test-Allowlist Guardrail Contract (`tests/expected_log_allowlist.yaml`)

At HEAD `31548c5f`, `tests/expected_log_allowlist.yaml` enforces `baseline_error_count: 255` with
`error_margin: 5` (ceiling `260`) via `scripts/verify_test_log_guardrails.py`. Every child issue
`PYPOST-1742`–`PYPOST-1746` must uphold three rules:

1. **Preserve existing prefix rules**: append `execution_id=%s` *after* the existing event name so
   all existing `message_prefix` rules continue to match unchanged (`RequestWorker unexpected
   error`, `dot_path_segment_rejected`, `blank_path_segment_rejected`, and the 8
   `pypost.core.mcp_process_supervisor` rules).
2. **Zero untracked new `ERROR` records**: no child PR may introduce unlisted `ERROR` lines into
   the pytest `--log-file` or silently consume/exceed the allowlist margin. Any test deliberately
   triggering an `ERROR` log must satisfy `do-testing` (`C1`–`C5`): assert the record with
   `caplog` and, if the `ERROR` propagates to the root `--log-file`, register the exact structured
   `logger` + `message_prefix` rule and documented `baseline_error_count` delta in
   `tests/expected_log_allowlist.yaml` in the same PR.
3. **Child-specific risk (`PYPOST-1744`)**: `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1745`, and
   `PYPOST-1746` new tests exercise happy-path/stop/concurrent flows (`DEBUG`/`INFO`) and should
   add **0** `ERROR` records. `PYPOST-1744` deliberately forces `mcp_worker_start_failed` (`:140`)
   and `mcp_worker_update_tools_failed` (`:298`) on `pypost.core.mcp_worker_process`, which
   currently has **0** allowlist rules (and supervisor `:814` `mcp_worker_start_failed` / `:828`
   `mcp_worker_ipc_error` are also unlisted); `PYPOST-1744` must explicitly track any root
   `ERROR` lines in `tests/expected_log_allowlist.yaml` or verify zero root leakage via
   `scripts/verify_test_log_guardrails.py`.

## Per-Child Log-Site & Test-Allowlist Expectations

Inventory re-verified at HEAD `31548c5f` across all 13 existing production modules plus 1 new
module (`pypost/core/execution_context.py`):

| Child (`ID`) | Owned Production Modules | New Logs | Updated Sites | `TD-12` Excluded | New Metrics | Allowlist (`ERROR`) Expectation |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`EID-1`) | `execution_context.py` (new) | 0 | 0 | N/A | 0 | 0 new `ERROR` records |
| [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) (`EID-2`) | `tabs_presenter.py`, `tabs_presenter_worker.py`, `qt/worker.py`, `request_service.py`, `http_client.py` | 0 | 20 | 20 (+1 gate) | 0 | 0 new `ERROR` records; existing prefixes preserved |
| [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (`EID-3`) | `mcp_worker_ipc.py`, `mcp_process_supervisor.py`, `mcp_worker_process.py` | 0 | IPC/lifecycle + monitor | N/A (MCP; AC-3) | 0 | Track forced worker/supervisor `ERROR` tests explicitly |
| [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (`EID-5`) | `library_manager_service.py`, `git_service.py` | 2 (`DEBUG`) | 37 | 13 | 0 | 0 new `ERROR` records (happy-path local Git tests) |
| [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (`EID-4`) | `mcp_server_impl.py`, `mcp_observability.py`, `mcp_activity_log.py` | 1 (`DEBUG`) | 6 | N/A (MCP) | 0 | 0 new `ERROR` records; child logs go to `tmp_path` file |

### `PYPOST-1742` (`EID-1`) — Context Helper & Logging Contract Foundation

- **Log sites**: `0` new, `0` updated (`pypost/core/execution_context.py` is a pure stdlib,
  Qt-free helper module).
- **Documentation**: adds the `Execution Identifiers` section to `doc/dev/logging.md` defining
  `execution_id`, 16-hex format, all four operation starts, boundary rules, and `TD-12` reuse.
- **Allowlist**: `tests/test_execution_context.py` emits `0` `ERROR` records.

### `PYPOST-1743` (`EID-2`) — GUI HTTP Send Chain

- **Updated existing sites (20 across 5 modules)**:
  - `tabs_presenter.py` (2): `request_stop_requested` (`:825` INFO), `request_send_initiated`
    (`:835` INFO). Excluded: `request_send_rejected` (`:819`, pre-mint teardown gate).
  - `tabs_presenter_worker.py` (4): `request_finished` (`:98` INFO), `script_output` (`:165`
    DEBUG), `script_output_ignored` (`:167` WARNING), `stale_worker_cleared` (`:231` DEBUG).
    Excluded (`TD-12`, 5 sites): `request_cancelled` (`:132,140`), `request_error` (`:134,147`),
    `script_error` (`:173`).
  - `core/qt/worker.py` (4, `<= 180` LOC): `worker_stop_requested` (`:97` DEBUG),
    `worker_run_started` (`:105` DEBUG), `worker_run_completed` (`:165` DEBUG),
    `RequestWorker unexpected error: %s` (`:173` ERROR, retained by `TD-6` unless `PYPOST-1659`
    renames it first). Excluded (`TD-12`, 1 site): `worker_run_cancelled` (`:156`).
  - `request_service.py` (6): `retry_policy_resolved` (`:118` DEBUG), `http_attempt` (`:140`
    DEBUG), `retryable_status` (`:188` WARNING), `retry_backoff` (`:209` DEBUG),
    `history_masking_applied` (`:282` DEBUG), `history_entry_recorded` (`:292` DEBUG). Excluded
    (`TD-12`, 6 sites): `retryable_error` (`:166`), `retry_cancelled_during_backoff` (`:219`),
    `retry_loop_invariant_failed` (`:233`), `history_record_failed` (`:328`), `retry_exhausted`
    (`:339`), `request_execution_failed` (`:391`).
  - `http_client.py` (4, `<= 418` LOC): `%s method=%s url=%r` (`:162` ERROR for
    `dot_path_segment_rejected` / `blank_path_segment_rejected`, retained by `TD-6`),
    `sse_stream_detected` (`:344` DEBUG), `response_body_truncated` (`:373` WARNING),
    `request_complete` (`:383` DEBUG). Excluded (`TD-12`, 8 sites):
    `yaml_to_json_conversion_failed` (`:200`), `template_integer_conversion_failed` (`:269`),
    `http_request_aborted_by_cancellation` (`:282,300,318`), `http_request_timed_out` (`:287`),
    `http_connection_failed` (`:305`), `http_request_failed` (`:323`).
- **Allowlist**: both in-scope `ERROR` sites (`worker.py:173`, `http_client.py:162`) are already
  allowlisted by prefix; appending `execution_id=%s` keeps them matched. New offscreen Qt GUI test
  (`tests/test_http_execution_id_propagation.py`, GUI leg of Epic AC-6) runs happy-path send and
  stop (`0` new `ERROR` records).

### `PYPOST-1744` (`EID-3`) — MCP IPC Envelope, Supervisor, and Worker

- **IPC & supervisor (`mcp_worker_ipc.py`, `mcp_process_supervisor.py`)**:
  - `mcp_worker_ipc.py` (`0` log sites): keeps `MSG_V = 1`; adds optional `"execution_id"` on
    `make_message` (omitted when `None`) and `message_execution_id(message)`.
  - Uncapped lifecycle/IPC sites updated with `execution_id=%s`: `mcp_worker_spawned`
    (`:380,1438` INFO), `mcp_worker_update_tools_sent` (`:437` DEBUG),
    `mcp_worker_stop_requested` (`:562` INFO), `mcp_worker_stop_finished` (`:603` INFO),
    `mcp_worker_started` (`:803` INFO), `mcp_worker_start_failed` (`:814` ERROR),
    `mcp_worker_ipc_ack` (`:821` DEBUG), `mcp_worker_ipc_error` (`:828` ERROR),
    `mcp_worker_heartbeat_pong` (`:849` DEBUG), `mcp_worker_heartbeat_pong_mismatch` (`:856`
    WARNING), `mcp_worker_restarted` (`:1384` INFO).
  - Capped monitor helpers (26 functions in `function-complexity-caps.toml`): append
    `execution_id_suffix(record.execution_id)` (`+0 CC, +0 ND`), keeping all 30+ exact strings in
    `test_mcp_monitor_loop_characterization.py` and all 8 `pypost.core.mcp_process_supervisor`
    allowlist prefixes intact.
- **Worker (`mcp_worker_process.py`, 17 capped functions)**:
  - Keep `logging.basicConfig(level=logging.WARNING)` at `:151` untouched (`PYPOST-1660` owns
    replacing it).
  - Update `mcp_worker_start_failed` (`:140` EXCEPTION, Epic AC-3),
    `mcp_worker_update_tools_failed` (`:298` ERROR, Epic AC-3), `mcp_worker_variables_updated`
    (`:315` DEBUG), and `mcp_worker_template_service_initialized` (`:399` DEBUG) to include
    `instance_id=%s execution_id=%s`, resolving audit § 8.4 `Unlinked` → Linked.
  - Attach `execution_id=get_execution_id()` to `ACTIVITY_RECORDED` in `worker_activity_log`'s
    `on_append`.
- **Allowlist**: `tests/test_mcp_worker_execution_id_propagation.py` deliberately forces
  `mcp_worker_start_failed` (`:140`) and `mcp_worker_update_tools_failed` (`:298`). Neither
  `pypost.core.mcp_worker_process` nor supervisor `:814` / `:828` has an allowlist rule today; any
  root-propagated `ERROR` records emitted by the new tests must be registered with an explicit
  `baseline_error_count` update in `tests/expected_log_allowlist.yaml` in the same PR.

### `PYPOST-1745` (`EID-5`) — Git Library Operations & Subprocess Spawns

- **New `DEBUG` log sites (2)**:
  - `library_manager_service.py`: `library_operation_started operation=%s library_id=%s
    execution_id=%s` (`DEBUG`) at public operation entry points (`clone`, `pull`, `commit`, `push`,
    `switch_branch`, `status`, `inspect`, `check_dirty`, `list_branches`, `delete`).
  - `git_service.py:207` (Epic AC-4): `git_subprocess_spawned subcommand=%s pid=%s
    execution_id=%s` (`DEBUG`) immediately after `subprocess.Popen`.
- **Updated existing sites (37 across 2 modules)**:
  - `library_manager_service.py` (2): `library_manager_get_connection_lookup` (`:101` DEBUG),
    `library_clone_cleanup_skipped` (`:397` WARNING). Excluded (`TD-12`, 4 sites): `:89`, `:110`,
    `:134`, `:401`.
  - `git_service.py` (35 sites across 32 event names): `git_process_tree_terminated`
    (`:150,163`), `git_process_tree_kill_escalated` (`:157`), `git_binary_not_found` (`:219`
    ERROR, retained by `TD-6`), and all start/progress/success/blocked/delete events (`:345`,
    `:348`, `:372`, `:379`, `:384`, `:387`, `:393`, `:399`, `:435`, `:445`, `:451`, `:502`,
    `:539`, `:563`, `:598`, `:611`, `:649`, `:673`, `:748`, `:807`, `:849`, `:882`, `:895`,
    `:936`, `:967`, `:1015`, `:1050`, `:1085`, `:1107`, `:1109`, `:1122`). Excluded (`TD-12`, 9
    sites): `:253`, `:270`, `:357`, `:472`, `:488`, `:550`, `:636`, `:815`, `:922`.
- **Allowlist**: `tests/test_git_execution_id_propagation.py` runs real local Git `clone` / `pull`
  happy paths (`0` new `ERROR` records). `pypost.core.git_service` has `0` allowlist rules today,
  so any negative test triggering `git_binary_not_found` (`:219`) would require an explicit
  allowlist entry.

### `PYPOST-1746` (`EID-4`) — MCP Tool Call Chain & Process-Mode Correlation Test

- **New `DEBUG` log site (1)**:
  - `mcp_observability.py`: `mcp_tool_call_started` (`DEBUG`, helper called from
    `MCPServerImpl.call_tool` to preserve `mcp_server_impl.py <= 407` LOC).
- **Updated existing sites (6 across 3 modules)**:
  - `mcp_server_impl.py` (4): `mcp_response_masking_applied` (`:222` DEBUG),
    `mcp_param_default_applied` (`:285` INFO), `mcp_execution_variables_merged` (`:297` DEBUG),
    `MCPServerImpl: creating RequestService for MCP call` (`:318` DEBUG).
  - `mcp_observability.py` (1): `mcp_argument_validation_failed` (`:93` WARNING).
  - `mcp_activity_log.py` (1): `mcp_activity_recorded` (`:164` INFO via
    `execution_id_or_dash(entry.execution_id)`).
- **Process-mode correlation test (Epic AC-6 MCP leg)**:
  - `tests/test_mcp_tool_call_execution_id_propagation.py` wraps `worker_main` in a test-only
    picklable helper attaching a `logging.FileHandler(tmp_path / "worker.log")` at `DEBUG` before
    calling unmodified `worker_main(conn)` (relying on stdlib `logging.basicConfig` no-op when
    root already has a handler), proving >= 4 components share `call_eid` with zero dependency on
    `PYPOST-1660` and zero production logging hacks.
- **Allowlist**: `0` new `ERROR` sites and `0` new `ERROR` records emitted to the parent pytest
  `--log-file`.

## Metrics Implementation (if applicable)

### Performance / Business / System Health Metrics

- **Added by `PYPOST-1673`**: none (`N/A` — planning-only task).
- **Handed off to `PYPOST-1742`–`PYPOST-1746`**: none (`0` new Prometheus metric series). Metric
  forwarding and bounded failure counters are explicitly owned by neighbouring tickets
  `PYPOST-1661` (`TD-4`), `PYPOST-1662` (`TD-5`), and `PYPOST-1665` (`TD-8`).

## Monitoring Integration

- [ ] Prometheus metrics: N/A (no runtime change; `PYPOST-1663` adds no metric series)
- [ ] Grafana dashboards: N/A
- [ ] Alerting rules: N/A
- [ ] Log aggregation: N/A here (downstream children preserve all existing event names and append
  `execution_id=%s`, keeping existing grep/aggregation queries backward-compatible)
- [x] Process audit trail: `00-roadmap.md`, `30-development.md`, `decomposition-notes.md`,
  per-step worklogs, and AC-6 JQL verification (`5` / `0`)
- [x] Child traceability: `EID-1`..`EID-5` → `PYPOST-1742`–`PYPOST-1746` with `23/23` Jira links
- [x] Downstream observability contract, `TD-12` boundary, and allowlist expectations documented
  per child above

## Validation Results

- [x] Logs are correctly formatted: N/A for `PYPOST-1673` (no logs added); canonical
  `execution_id=%s` (`[0-9a-f]{16}`, `%` formatting, no secrets/PII) defined for children
- [x] Metrics are collected correctly: N/A (no metrics added by this task or its children)
- [x] Logging works in error scenarios: N/A for `PYPOST-1673`; `TD-12` boundary and
  `tests/expected_log_allowlist.yaml` (`255 + 5`) rules verified against live HEAD `31548c5f`
- [x] Large data structures are not logged: N/A for `PYPOST-1673`; bounded scalar/count rules
  specified for all 3 new child `DEBUG` events and all updated call sites
- [x] Metrics are available for monitoring: N/A
- [x] Live log-site inventory re-verified at HEAD `31548c5f` across all 13 target modules and
  `tests/expected_log_allowlist.yaml` (`scripts/verify_test_log_guardrails.py`)
- [x] `make lint`: exit 0 — test lint OK (`408` accepted legacy occurrences), `flake8 --jobs=1
  pypost/` clean, Markdown lint OK (`17` files checked), relative link check OK (`19` files
  checked)
- [x] `make verify-ai-tasks`: exit 0 — `ai-tasks artifacts baseline OK (572 completed tasks; 2
  grandfathered legacy gaps)`

## Notes

- **Neighbour coordination**: `PYPOST-1660` (`TD-3`) replaces
  `logging.basicConfig(level=logging.WARNING)` at `mcp_worker_process.py:151` and adds `log_level`
  to `START` under `MSG_V = 1`; `PYPOST-1744` and `PYPOST-1746` remain fully independent of it.
  Legacy message renames (`PYPOST-1659` / `PYPOST-1668`) and allowlist baseline reduction
  (`PYPOST-1645`) remain separate tickets.
- STEP 6 remains `[/]` in `ai-tasks/PYPOST-1673/00-roadmap.md`; the orchestrator marks `[x]` after
  the Step 6 review gate returns PASS.
