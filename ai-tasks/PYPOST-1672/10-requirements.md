# PYPOST-1672: Decompose epic PYPOST-1648 into child issues in the active sprint

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) ("Decompose six
extreme-complexity functions ... into CC<15 / ND<=3 helpers", Epic, High, 13 SP, To Do) is
follow-up debt `TD-3` of the maintainability audit
[PYPOST-1616](https://pypost.atlassian.net/browse/PYPOST-1616), finding `F-P1-003` (P1 — High).
Six functions concentrate variable resolution, MCP worker supervision, worker IPC dispatch, MCP
server editing, reference reconciliation, and TLS error handling in monolithic control flow
(`CC` up to `79`, `ND` up to `10`, up to `340` LOC). That raises regression and review risk on
paths that users depend on to run MCP servers and connect securely.

An epic of 13 SP that touches six unrelated subsystems cannot be delivered, reviewed, or rolled
back as one unit. This task ([PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672),
Story, 2 SP) turns the epic into right-sized, independently testable child issues, each with a
clear owner function, estimate, ordering constraint, and acceptance criteria, and places them in
the active sprint 2133 "Decompose Complex Functions" so the sprint can run them one by one.

**Business value:** predictable sprint execution; each refactor lands behind its own
characterization tests, so a regression is traced to one small change; ordering conflicts with
neighbouring debt (`TD-2`, PYPOST-1626, PYPOST-1652) are made explicit before work starts.

## Programming Language

- **This task (PYPOST-1672):** Markdown planning artifacts and Jira process management. No
  production code or test change.
- **Child issues under PYPOST-1648:** Python (`pypost/core/`, `pypost/core/qt/`,
  `pypost/ui/dialogs/`, pytest suites under `tests/`), following `lsr-python` and `do-testing`.

## User Stories

- As a **sprint planner**, I want PYPOST-1648 split into child issues of at most 5 SP (8 SP hard
  ceiling) that are linked to the epic and sit in sprint 2133, so that the sprint can be run task
  by task and its progress is visible on the board.
- As an **engineer executing a child issue**, I want one function (or one tightly coupled pair)
  per issue, with its location, audit metrics, callers, covering tests, and ordering constraints
  stated, so that I can start Step 1 without re-doing the audit research.
- As a **reviewer**, I want each child to prove behaviour preservation with characterization
  tests written before the refactor and to prove the complexity target with a repeatable
  measurement, so that "decomposed" is a checked fact and not an opinion.
- As an **owner of neighbouring debt** (`TD-2` PYPOST-1647, PYPOST-1626, PYPOST-1652,
  PYPOST-1569), I want the overlap with my ticket recorded on the child, so that two tickets do
  not rewrite the same function in conflicting ways.

## Definition of Done

PYPOST-1672 is done when all acceptance criteria below hold.

- **AC-1 Epic analysed:** the scope and the four acceptance criteria of PYPOST-1648 are
  analysed; every one of the six functions is mapped to exactly one child issue (no gaps, no
  double ownership), and the mapping is recorded in `20-architecture.md`.
- **AC-2 Sizing:** every child issue has a Fibonacci estimate (1, 2, 3, 5; 8 only with a written
  reason) set in `customfield_10016`; no child exceeds 8 SP.
- **AC-3 Independently testable:** every child names its characterization tests, its covering
  test files, and the make targets that prove it, and can pass its own gate without another
  child being merged (declared ordering dependencies excepted).
- **AC-4 Jira creation:** each child exists in project PYPOST with issue type, summary,
  description, labels, priority, and estimate per FR-4..FR-8, and its parent field is
  `PYPOST-1648` (done in Step 4 by the orchestrator).
- **AC-5 Sprint placement:** every created child is in sprint 2133 (done in Step 4).
- **AC-6 JQL verification:** both queries below are run after creation and recorded in the
  roadmap with their result.
  - `project = PYPOST AND parent = PYPOST-1648 AND key != PYPOST-1672 AND sprint = 2133`
    returns exactly the created children (count equals the number created).
  - `project = PYPOST AND parent = PYPOST-1648 AND key != PYPOST-1672 AND (sprint != 2133 OR
    sprint is EMPTY OR cf[10016] is EMPTY)` returns zero issues.
- **AC-7 No duplicates:** no child duplicates an open issue that already owns the same function;
  overlaps found in § Duplicate and Ownership Check are recorded on the affected child.
- **AC-8 Artifacts and gates:** `00-roadmap.md`, `10-requirements.md`, and the later step
  artifacts exist; `make lint` and `make verify-ai-tasks` exit 0 (`make check` at commit).
- **AC-9 No product change:** no file under `pypost/` or `tests/` is modified by this task.

## Task Description

### Problem Statement

The PYPOST-1616 audit measured the six functions below. Values are quoted from the audit, not
recomputed: `doc/dev/maintainability_audit.md` § Complexity Hotspots (rows 1–5),
`ai-tasks/PYPOST-1616/30-audit-report.md` § `F-P1-003` and line 235 (row 6), and the PYPOST-1648
description. `CC` and `ND` use the AST formulas in `ai-tasks/PYPOST-1616/20-architecture.md`
§ Architecture (McCabe `CC`; max control-flow nesting `ND`, `elif` chains flat).

### Evidence Inventory of the Six Functions

Location and size were re-checked on detached HEAD `ef032ce3` with read-only `grep` / `awk`
(start line and span match the audit LOC exactly; no file changed since the audit).

| # | Function (owner class) | Module:line | LOC / `CC` / `ND` |
| - | ---------------------- | ----------- | ----------------- |
| 1 | `resolve` (`LibraryVariableResolver`) | `variable_resolver.py:43` | 267 / 79 / 5 |
| 2 | `_monitor_loop` (`McpProcessSupervisor`) | `mcp_process_supervisor.py:743` | 340 / 65 / 10 |
| 3 | `worker_main` (module function) | `mcp_worker_process.py:149` | 209 / 45 / 5 |
| 4 | `__init__` (`_McpServerEditor`) | `mcp_servers_dialog.py:458` | 229 / 43 / 4 |
| 5 | `reconcile_references` (`MCPServerRegistry`) | `mcp_server_registry.py:720` | 169 / 40 / 4 |
| 6 | `_on_ssl_errors` (`QtWebSocketTransport`) | `websocket_transport.py:88` | 63 / 19 / 6 |

Module directories: rows 1, 2, 3, 5 in `pypost/core/`; row 4 in `pypost/ui/dialogs/`; row 6 in
`pypost/core/qt/`.

Spans: (1) 43–309, (2) 743–1082, (3) 149–357, (4) 458–686, (5) 720–888, (6) 88–150. Row 4 also
has `16` parameters (`60-tech-debt.md` line 32). Target for every row and every extracted helper:
`CC < 15` and `ND <= 3` (PYPOST-1648 AC-1; `60-tech-debt.md` § TD-3 Acceptance Criteria).

Host module sizes (`wc -l`): `variable_resolver.py` 386, `mcp_process_supervisor.py` 1,303,
`mcp_worker_process.py` 363, `mcp_servers_dialog.py` 1,520, `mcp_server_registry.py` 1,714,
`websocket_transport.py` 228.

#### Callers

1. `resolve`: `LibraryRuntimeResolver._resolve` (`core/library_runtime_resolver.py:165`), the
   only production caller.
2. `_monitor_loop`: thread target started in `McpProcessSupervisor.__init__`
   (`core/mcp_process_supervisor.py:146`); no direct callers.
3. `worker_main`: process target in `McpProcessSupervisor.spawn_worker` (`:266`) and
   `_attempt_restart` (`:1119`); tests call it directly.
4. `_McpServerEditor.__init__`: `McpServersDialog._add` (`mcp_servers_dialog.py:267`) and
   `_edit` (`:306`); type-only use in `ui/mcp_builtin_collection_copy.py:15,24`; 13 test files
   construct it.
5. `reconcile_references`: `McpControlsPresenter.refresh_tools` (`:214`) and
   `McpControlsPresenter.reconcile_references` (`:234`) in `ui/presenters/`.
6. `_on_ssl_errors`: Qt slot connected to `QWebSocket.sslErrors` (`websocket_transport.py:46`);
   `tests/test_websocket_tls_policy.py:703` calls it directly.

#### Existing Tests (files under `tests/` referencing the function or its owner)

1. `resolve` (via `LibraryVariableResolver` / `LibraryRuntimeResolver`, 9 files):
   `test_collection_namespace_resolution.py`, `test_mcp_persistence_diagnostics.py` (mocks it),
   `test_collection_scoped_variables_repro.py`,
   `test_collection_scoped_variables_integration.py`,
   `test_library_manifest_and_overlay_repro.py`, `test_library_manifest_observability.py`,
   `test_mcp_library_lifecycle.py`, `test_mcp_standalone_execution_repro.py`,
   `test_mcp_library_collection_pypost_1280_repro.py`.
2. `_monitor_loop` (via `McpProcessSupervisor`, 9 files): `test_mcp_process_autorestart_repro.py`,
   `test_mcp_ipc_heartbeat_watchdog_repro.py`, `test_mcp_process_resource_limits_repro.py`,
   `test_mcp_process_isolation_repro.py`, `test_mcp_process_tool_refresh_repro.py`,
   `test_mcp_process_proxy_repro.py`, `test_mcp_ipc_protocol_version_repro.py`,
   `test_pypost_1563_failing_repro.py`, `test_mcp_process_stress_10x.py`. No test drives the loop
   body directly; coverage is through spawned workers.
3. `worker_main` (2 files): `test_mcp_ipc_protocol_version_repro.py` (direct call with a mock
   connection and spawned process), `test_pypost_1563_failing_repro.py`.
4. `_McpServerEditor.__init__` (13 files), led by `test_mcp_servers_dialog.py`,
   `test_mcp_builtin_dialog.py`, `test_mcp_server_headers_table.py`,
   `test_mcp_servers_dialog_variable_wizard_repro.py`, `test_mcp_unique_port_validation.py`.
5. `reconcile_references` (7 files): `test_mcp_server_registry.py`,
   `test_mcp_library_lifecycle.py`, `test_mcp_proxy_server.py`,
   `test_mcp_standalone_execution_repro.py`, `test_mcp_builtin_lifecycle.py`,
   `test_mcp_controls_presenter.py`, `test_env_mcp_signals_decoupled.py`.
6. `_on_ssl_errors` (via `QtWebSocketTransport`, 4 files): `test_websocket_tls_policy.py`
   (direct slot call), `test_websocket_session_controller.py`,
   `test_websocket_session_engine_repro.py`, `test_websocket_outbound_metrics_repro.py`; only the
   first drives the slot.

Coverage depth per branch was not measured here (no raw tools); each child confirms it in its
own Step 1 via `make test-cov`.

### Applicable Gates

- **`FILE_CAPS`** (`scripts/audit_baseline_metrics.py`, 18 entries, checked by
  `make check-baseline-metrics`): none of the six host modules is capped today. PYPOST-1626
  plans to split the three hosts over 1,000 LOC (`mcp_server_registry.py`,
  `mcp_servers_dialog.py`, `mcp_process_supervisor.py`) and register caps for the results.
  Any cap present when a child starts must not be raised.
- **`make lint`:** `flake8 --jobs=1 pypost/` with `.flake8` `max-line-length = 100` and no
  `max-complexity` setting, plus test-lint baseline and user-doc checks.
- **`make typecheck`:** mypy baseline gate; totals must not increase.
- **`make test` / `make test-cov`:** behaviour preservation; no new failures.
- **Complexity (`CC` / `ND`):** **no make target measures it today.** `make lint` does not
  enable McCabe, and `check-baseline-metrics` checks module LOC only. Under the make-only rule
  (`AGENTS.md`) a child cannot run the audit's AST formulas directly, so the epic AC "measured
  with the formulas in `20-architecture.md`" is currently unverifiable by a make target. See
  FR-9 and candidate `DCF-7`.

### Duplicate and Ownership Check (read-only JQL, 2026-12-09)

Jira `text ~` matching is token-based, so names such as `worker_main` also match issues that
contain "worker" and "main"; each hit below was read to decide whether it owns the function.

1. `project = PYPOST AND parent = PYPOST-1648 ORDER BY key` → 1 issue: PYPOST-1672 itself
   (Story, In Progress, sprint 2133). No child issues exist yet. PYPOST-1672 must be excluded in
   the AC-6 queries.
2. `... statusCategory != Done AND text ~ "LibraryVariableResolver"` → PYPOST-1648 only.
3. `... text ~ "_monitor_loop"` → PYPOST-1648; PYPOST-1647 (`TD-2`, lock discipline: moves
   `terminate` / `join` / `kill` out of `_lock` inside `_monitor_loop`); PYPOST-1662, PYPOST-1685,
   PYPOST-1692 (token matches, they do not own the function).
4. `... text ~ "worker_main"` → PYPOST-1648 plus 16 token matches. Only PYPOST-1661 (forward
   worker metrics over IPC) and PYPOST-1660 (shared logging setup for the MCP worker) may edit
   `worker_main`; neither owns its decomposition.
5. `... text ~ "_McpServerEditor"` → PYPOST-1648; PYPOST-1569 (reuse
   `find_duplicate_port_conflict` in `_McpServerEditor._conflicting_server_for_port`, not
   `__init__`); PYPOST-1652 (`TD-7`, parameter objects for 4 constructors incl.
   `_McpServerEditor` 16 params; its description says it "overlaps TD-3 and PYPOST-1626").
6. `... text ~ "reconcile_references"` → PYPOST-1648 only.
7. `... text ~ "_on_ssl_errors"` → PYPOST-1648 only.
8. Supporting queries: file-name search (`variable_resolver`, `mcp_process_supervisor`,
   `mcp_worker_process`, `mcp_servers_dialog`, `mcp_server_registry`, `websocket_transport`)
   added PYPOST-1626 (split `> 1,000` LOC modules, add `FILE_CAPS`), PYPOST-1637 / PYPOST-1643
   (coverage on `McpProcessSupervisor` / WebSocket transport) and PYPOST-1309, PYPOST-1621 (file
   neighbours); `sprint = 2133` → PYPOST-1672 only. PYPOST-1647, PYPOST-1626, PYPOST-1652 are
   To Do and in no sprint.

**Result:** no open issue owns the decomposition of any of the six functions; no duplicate
child must be skipped. Ordering or overlap constraints apply to `_monitor_loop` (PYPOST-1647),
`_McpServerEditor.__init__` (PYPOST-1652, PYPOST-1569), and the three `> 1,000` LOC hosts
(PYPOST-1626).

### Scope (This Task)

- Analyse PYPOST-1648, its source audit (`ai-tasks/PYPOST-1616/`,
  `doc/dev/maintainability_audit.md`), and the six functions.
- Define the child issues: owner function(s), estimate, dependencies, acceptance criteria.
- Step 4 (orchestrator): create the children in Jira with parent `PYPOST-1648`, estimate, labels,
  priority; add them to sprint 2133; run the AC-6 JQL and record the result in the roadmap.

### Out of Scope (This Task)

- Any change under `pypost/` or `tests/`; refactoring and red tests belong to the children
  (Step 3 of this task is N/A, per precedent PYPOST-1408).
- Doing, re-scoping, or moving PYPOST-1647, PYPOST-1626, PYPOST-1652, PYPOST-1569 or other
  issues into sprint 2133; only overlaps are recorded.
- Other complexity hotspots of the audit (e.g. fold scanners `CC=27` / `CC=30`,
  `build_stream_entry` `CC=24`).
- Reducing constructor parameter counts (owned by PYPOST-1652).

### Functional Requirements

- **FR-1 Coverage:** the six functions are distributed over child issues so that each function
  has exactly one owning child. A child owns one function, or two only when they share tests and
  callers.
- **FR-2 Sizing:** each child is estimated on the Fibonacci scale; target `<= 5` SP, hard ceiling
  8 SP with the reason written in the child. Estimates follow the `jira-create-issue` skill.
- **FR-3 Independent testability:** each child is deliverable and verifiable on its own branch
  with its own full Top-Down run (Steps 1–8), apart from declared ordering dependencies.
- **FR-4 Parent link:** each child's parent field is `PYPOST-1648`.
- **FR-5 Sprint:** each child is added to the active sprint 2133 ("Decompose Complex
  Functions", board 34).
- **FR-6 Estimate field:** story points are set in `customfield_10016` at creation.
- **FR-7 Issue type, summary, labels:** issue type `Debt`; summary prefixed `[PYPOST-1648]` (as
  PYPOST-1409..1412 were prefixed `[PYPOST-1407]`); labels copied from the epic: `audit`,
  `code-quality`, `tech-debt`.
- **FR-8 Priority rule:** a child inherits the epic priority `High` (finding `F-P1-003` is P1).
  A child that only adds tooling and changes no product function may be `Medium`, with the
  reason recorded in Step 2.
- **FR-9 Complexity verification:** each child proves `CC < 15` and `ND <= 3` for the target
  function and every extracted helper through a make target. If no such target exists when the
  child closes, the child records the target as "unverifiable — no make target", lists the
  functions it changed, and links the follow-up that adds the target. Step 2 decides whether a
  dedicated child (`DCF-7`) adds the target first.
- **FR-10 Behaviour preservation:** each child adds characterization tests for the behaviours
  listed in PYPOST-1648 AC-2 for its function **before** the refactor (they pass on the
  unrefactored code) and they pass unchanged afterwards; existing covering tests pass unchanged.
- **FR-11 Gates:** each child keeps `make lint`, `make typecheck`, `make check-baseline-metrics`
  at exit 0, `make test` without new failures, mypy-baseline totals not increased, and no
  `FILE_CAPS` value raised.
- **FR-12 Ordering:** the `_monitor_loop` child declares PYPOST-1647 (`TD-2`) as a prerequisite
  (PYPOST-1648 AC-3). Children whose host module is in PYPOST-1626 state the agreed order with
  it. The `_McpServerEditor.__init__` child excludes the parameter-count reduction (PYPOST-1652)
  and keeps `_conflicting_server_for_port` untouched (PYPOST-1569).
- **FR-13 Traceability:** each child description names origin (`TD-3` / `F-P1-003` /
  PYPOST-1616), function, file:line, audit metrics with source, callers, covering tests, and
  overlaps from § Duplicate and Ownership Check.

### Child Acceptance Criteria Template

Every child issue carries these criteria, filled in for its function(s):

1. `<function>` and every helper extracted from it have `CC < 15` and `ND <= 3`, shown by
   `make <complexity-target>`, or recorded as "unverifiable — no make target" per FR-9.
2. Characterization tests for `<behaviours>` are added before the refactor, pass on the
   original code, and pass unchanged after it; `<covering test files>` pass unchanged.
3. Public signatures, signals, log event names, and IPC messages of `<owner class/module>` are
   unchanged (no behaviour change visible to callers).
4. `make lint`, `make typecheck`, and `make check-baseline-metrics` exit 0; `make test` has no
   new failures; mypy-baseline totals and `FILE_CAPS` values do not increase.
5. New or changed tests use `@pytest.mark.timeout` and bounded waits (`do-testing`).
6. Ordering constraints `<PYPOST-xxxx>` are met and recorded in the child's roadmap.

### Non-Functional Requirements

- **NFR-1 Safety:** behaviour-preserving refactors only; a child that finds a bug records it as
  a separate issue rather than fixing it silently.
- **NFR-2 Sizing discipline:** total child effort may exceed the epic's 13 SP (characterization
  tests and gate work are included); the difference is stated in Step 2.
- **NFR-3 Sprint runnability:** a child blocked by an issue outside sprint 2133 must say so in
  its description, so the sprint runner can skip or escalate it instead of stalling.
- **NFR-4 Make-only:** children verify through make targets only (`AGENTS.md`).

### Main Business Entities

| Entity | Description |
| ------ | ----------- |
| Parent epic | PYPOST-1648, `TD-3` from PYPOST-1616, the six-function decomposition |
| Child issue | Debt issue under PYPOST-1648, owns one target function (or one pair) |
| Target function | One of the six functions in § Evidence Inventory |
| Characterization test | Test pinning current behaviour, written before the refactor |
| Complexity target | `CC < 15`, `ND <= 3` per function and per extracted helper |
| Active sprint | Sprint 2133 "Decompose Complex Functions", board 34 |
| Neighbour debt | PYPOST-1647, PYPOST-1626, PYPOST-1652, PYPOST-1569 |

### Initial Candidate Decomposition (provisional, final shape decided in Step 2)

| ID | Owns (row in § Evidence Inventory) | SP | Depends on |
| -- | ----------------------------------- | -: | ---------- |
| `DCF-1` | 1 `LibraryVariableResolver.resolve` | 5 | — |
| `DCF-2` | 2 `McpProcessSupervisor._monitor_loop` | 5 | PYPOST-1647 (`TD-2`) |
| `DCF-3` | 3 `worker_main` | 3 | — |
| `DCF-4` | 4 `_McpServerEditor.__init__` | 3 | Order agreed with PYPOST-1626 |
| `DCF-5` | 5 `MCPServerRegistry.reconcile_references` | 3 | Order agreed with PYPOST-1626 |
| `DCF-6` | 6 `QtWebSocketTransport._on_ssl_errors` | 2 | — |
| `DCF-7` | Complexity make target (optional, tooling) | 2 | — |

Characterization focus per child (from PYPOST-1648 AC-2):

- `DCF-1`: resolution result per variable source layer and their precedence.
- `DCF-2`: monitor transitions — OOM kill, heartbeat timeout, restart scheduling, exit reaping.
- `DCF-3`: per-message IPC dispatch, start / stop / exit handshake.
- `DCF-4`: editor construction for each server mode (widgets, defaults, bindings).
- `DCF-5`: reference reconciliation outcomes (kept, disabled, rebound servers).
- `DCF-6`: SSL-error classification and the resulting transport decision.
- `DCF-7`: none (enables FR-9 for `DCF-1`..`DCF-6`).

Total: 21 SP for `DCF-1`..`DCF-6`, 23 SP with `DCF-7`, against the epic estimate of 13 SP.

Alternatives for Step 2:

- Pair by the epic's hint (resolver + SSL, supervisor + worker, dialog + registry) as 3 children
  of 5–8 SP. Rejected as default: the pairs share no callers or tests, so each pair would not be
  one independently testable unit and would exceed the 5 SP target.
- Merge `DCF-6` into `DCF-1` if a 2 SP child is judged too small to track.
- Drop `DCF-7` and accept "unverifiable — no make target" in every child (FR-9).
- For `DCF-2`, either keep it in sprint 2133 marked blocked by PYPOST-1647, or split off a
  characterization-only part that can run before PYPOST-1647 lands.

## Q&A

**Q: Why decompose per function rather than per subsystem?**
A: The six functions have disjoint callers and test suites (§ Callers, § Existing Tests). One
function per child keeps each review and rollback small and makes the CC/ND check unambiguous.

**Q: How is `CC < 15` / `ND <= 3` proved if no make target measures it?**
A: Open for Step 2. Either a tooling child (`DCF-7`) adds a make target that applies the
PYPOST-1616 formulas, or each child records "unverifiable — no make target" (FR-9). Running the
AST formulas by hand would break the make-only rule.

**Q: `_monitor_loop` must wait for PYPOST-1647, which is not in sprint 2133. Create it anyway?**
A: Yes — PYPOST-1672 requires all children in sprint 2133. Step 2 chooses between a blocked
child and a split with a characterization-only part (NFR-3).

**Q: Does `DCF-4` reduce `_McpServerEditor`'s 16 parameters?**
A: No. Parameter objects are owned by PYPOST-1652; `DCF-4` decomposes the constructor body only.

**Q: When are the Jira issues created?**
A: In Step 4, by the orchestrator, after Step 2 fixes the final list (precedent PYPOST-1408).
Step 3 is N/A because this task changes no behaviour.

## Sources

- Jira (read-only): PYPOST-1648, PYPOST-1647, PYPOST-1626, PYPOST-1652, PYPOST-1569.
- `ai-tasks/PYPOST-1616/30-audit-report.md` (`F-P1-003`, line 235),
  `ai-tasks/PYPOST-1616/60-tech-debt.md` (`TD-3`), `ai-tasks/PYPOST-1616/20-architecture.md`
  (CC / ND formulas), `doc/dev/maintainability_audit.md` § Complexity Hotspots.
- Precedent: commit `91a1c3db` (`ai-tasks/PYPOST-1408/`, `ai-tasks/PYPOST-1407/`).
- Gates: `Makefile`, `scripts/audit_baseline_metrics.py`, `.flake8`, `AGENTS.md`.
