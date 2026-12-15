# Roadmap: PYPOST-1673

## Task Metadata

- **Implementation language**: Markdown (planning artifacts) + Jira process management for this
  task; the child issues created under `PYPOST-1663` are implemented in Python (`pypost/core/`,
  `pypost/core/qt/`, `pypost/ui/presenters/`, `doc/dev/logging.md`, and pytest suites under
  `tests/`).

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] Read parent epic `PYPOST-1663` (full Jira snapshot), source audit `PYPOST-1617`
    (`ai-tasks/PYPOST-1617/30-audit-report.md` `F-P1-007`, § 8.2, § 8.4, § 10.3;
    `ai-tasks/PYPOST-1617/60-tech-debt.md` `TD-6` and `TD-12` boundary), and precedent
    `ai-tasks/PYPOST-1672/`
  - [x] Inspect live affected modules at HEAD `31548c5f` (`mcp_worker_ipc.py`,
    `mcp_worker_process.py`, `mcp_process_supervisor.py`, `request_service.py`, `http_client.py`,
    `core/qt/worker.py`, `tabs_presenter.py`, `tabs_presenter_worker.py`, `git_service.py`,
    `library_manager_service.py`, `mcp_server_impl.py`, `doc/dev/logging.md`), covering test
    suites, and live gates (`FILE_CAPS`, `function-complexity-caps.toml`, `mypy-baseline.json`)
  - [x] Record live Jira ownership and duplicate check results (0 existing children other than
    `PYPOST-1673`; 11 related open Debt issues checked for boundaries and coordination)
  - [x] Write requirements artifact `ai-tasks/PYPOST-1673/10-requirements.md` with exact
    `PYPOST-1663` AC mapping, strict `TD-12` (`PYPOST-1669`) boundary, and provisional candidate
    decomposition `EID-1`..`EID-5` (final architecture decided in Step 2)
  - [x] Run `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: FAIL (2 fixable precision gaps: `mcp_process_supervisor.py` cap count `25` → `26`,
    explicit neighbour list + `PYPOST-1665` overlap) → fixed by fix subagent → PASS.
- [x] **STEP 2: High-Level Architecture Design**
  - [x] Inspected live modules (`mcp_worker_ipc.py`, `mcp_worker_process.py`,
    `mcp_process_supervisor.py`, `mcp_server_runner.py`, `mcp_server_registry.py`,
    `mcp_server_impl.py`, `mcp_activity_log.py`, `mcp_observability.py`, `request_service.py`,
    `http_client.py`, `core/qt/worker.py`, `execute_request_protocol.py`, `http_client_protocol.py`,
    `lifecycle.py`, `tabs_presenter.py`, `tabs_presenter_worker.py`, `library_manager_service.py`,
    `git_service.py`, `doc/dev/logging.md`), covering test contracts
    (`test_mcp_ipc_protocol_version_repro.py`, `test_mcp_worker_main_characterization.py`,
    `test_mcp_monitor_loop_characterization.py`, `test_mcp_process_isolation_repro.py`),
    `scripts/audit_baseline_metrics.py`, and `function-complexity-caps.toml`
  - [x] Authored `ai-tasks/PYPOST-1673/20-architecture.md` settling all 7 design questions:
    canonical `execution_id` (16-hex) + `pypost/core/execution_context.py` hybrid
    `contextvars`/explicit handoff contract; zero-raise `FILE_CAPS` (`worker.py` 180/180,
    `mcp_server_impl.py` 403/407) and `function-complexity-caps.toml` (17 + 26 capped functions)
    preservation strategies; backward-compatible `MSG_V = 1` optional `execution_id` IPC envelope;
    real `spawn` process-mode MCP correlation test independent of `PYPOST-1660`; final 5-child
    decomposition (`EID-1`..`EID-5`, 20 indicative SP, all `<= 5` SP, disjoint file ownership,
    exact `M-10` / `TD-12` event partition); and Step 4 Jira procedure +
    `ai-tasks/PYPOST-1663/decomposition-notes.md` plan
  - [x] Verified with `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: FAIL (5 fixable gaps) → fixed → re-review FAIL (2 fixable: `_uvicorn_args` 5/7-tuple
    helper, `execution_id_suffix` naming) → fixed → PASS.
- [x] **STEP 3: Failing Repro Test**
  - [x] `N/A — no behavioral change` (pure decomposition/planning task; no production code or test
    changes per `ai-tasks/PYPOST-1673/20-architecture.md` § Implementation Plan and precedent
    `ai-tasks/PYPOST-1672/00-roadmap.md` Step 3; red and characterization tests belong to child
    issues `EID-1`..`EID-5`)
  - [x] Documented rationale and planned per-child test ownership (`EID-1`..`EID-5`) in
    `ai-tasks/PYPOST-1673/25-failing-repro.md`
  - [x] Verified with `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: PASS (N/A exemption verified against `20-architecture.md` and `td-25-failing-repro`).
- [x] **STEP 4: Development**
  - [x] Parallel read-only draft estimations (`_shared/story-points.md`, working tree unchanged):
    `EID-1` 2 SP (`18,500` tokens → `185m` worklog on `PYPOST-1742`), `EID-2` 5 SP (`38,000`
    tokens → `380m` worklog on `PYPOST-1743`), `EID-3` 5 SP (`tokens_used: 0`, worklog skipped),
    `EID-5` 3 SP (`tokens_used: 0`, worklog skipped), `EID-4` 5 SP (`tokens_used: 0`, worklog
    skipped); total **20 SP** across 5 children (all `<= 5 SP`)
  - [x] Created 5 `Debt` children sequentially in DAG order (`jira_create_issue`), each verified
    immediately via `jira_get_issue` (type `Debt`, parent `PYPOST-1663`, priority `High`, labels
    `["audit", "observability", "tech-debt"]`, exact summary, `customfield_10016` set):
    - [x] `PYPOST-1742` (`EID-1`, 2 SP): `[PYPOST-1663] Add execution_id context helper and
      document propagation contract`
    - [x] `PYPOST-1743` (`EID-2`, 5 SP): `[PYPOST-1663] Propagate execution_id across GUI HTTP
      send chain (TabsPresenter to HTTPClient)`
    - [x] `PYPOST-1744` (`EID-3`, 5 SP): `[PYPOST-1663] Propagate execution_id and instance_id
      across MCP IPC envelope, supervisor, and worker`
    - [x] `PYPOST-1745` (`EID-5`, 3 SP): `[PYPOST-1663] Propagate execution_id across Git library
      operations and subprocess spawns`
    - [x] `PYPOST-1746` (`EID-4`, 5 SP): `[PYPOST-1663] Propagate execution_id across MCP tool
      calls and verify process-mode correlation`
  - [x] Sprint 2134 assignment: `jira_add_issues_to_sprint` for `PYPOST-1742`..`PYPOST-1746`
    (HTTP 204); `customfield_10020` verified containing Sprint 2134 (active, board 34) on all 5
    keys
  - [x] Cross-issue links (`jira_update_issue`, 1 link per call): **23 of 23** accepted (HTTP 204,
    0 rejected):
    - `Blocks` (9): `PYPOST-1743`, `PYPOST-1744`, `PYPOST-1745` is blocked by `PYPOST-1742`;
      `PYPOST-1746` is blocked by `PYPOST-1742`, `PYPOST-1743`, `PYPOST-1744`; `PYPOST-1742`,
      `PYPOST-1743`, `PYPOST-1745` blocks `PYPOST-1669` (`TD-12`)
    - `Relates` (14): `PYPOST-1743` → `PYPOST-1659`, `PYPOST-1665`, `PYPOST-1666`;
      `PYPOST-1744` → `PYPOST-1660`, `PYPOST-1661`, `PYPOST-1662`;
      `PYPOST-1745` → `PYPOST-1662`, `PYPOST-1666`, `PYPOST-1654`, `PYPOST-1628`;
      `PYPOST-1746` → `PYPOST-1659`, `PYPOST-1661`, `PYPOST-1664`, `PYPOST-1668`
  - [x] AC-6 JQL verification (first run, no index lag):
    - `project = PYPOST AND parent = PYPOST-1663 AND key != PYPOST-1673 AND sprint = 2134 ORDER BY
      key ASC` → **5** (`PYPOST-1742`..`PYPOST-1746`)
    - `project = PYPOST AND parent = PYPOST-1663 AND key != PYPOST-1673 AND (sprint != 2134 OR
      sprint is EMPTY OR cf[10016] is EMPTY)` → **0**
  - [x] Step 4 documentation written: `ai-tasks/PYPOST-1663/decomposition-notes.md` and
    `ai-tasks/PYPOST-1673/30-development.md` (zero edits to `pypost/`, `tests/`, or `doc/`)
  - [x] Verified with `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: PASS (all 5 children, 23/23 links, AC-6 JQL 5/0, and `TD-12` tables verified live).
- [x] **STEP 5: Code Cleanup**
  - [x] Working-tree scope verified at HEAD `31548c5f`: `git diff --stat` empty; `git status` shows
    only untracked `ai-tasks/PYPOST-1663/`, `ai-tasks/PYPOST-1673/`, and `ai-tasks/sprint-2134/`;
    zero edits to `pypost/`, `tests/`, `Makefile`, or `doc/`
  - [x] Markdown hygiene checked across `ai-tasks/PYPOST-1673/*.md` and
    `ai-tasks/PYPOST-1663/decomposition-notes.md` (UTF-8 character line lengths, balanced tagged
    fences, zero `file://` or broken relative links, ATX headers, key/count consistency); fixed 11
    non-table lines exceeding 100 chars (3 in `00-roadmap.md`, 8 in `20-architecture.md`)
  - [x] Write `ai-tasks/PYPOST-1673/40-code-cleanup.md`
  - [x] Run `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: PASS (Markdown hygiene, 0 lines > 100 chars, zero production/test edits verified).
- [x] **STEP 6: Observability**
  - [x] Verdict: Jira/planning-only decomposition task — zero runtime code changes, zero logs or
    metrics added by `PYPOST-1673` (`git diff --stat` empty at HEAD `31548c5f`)
  - [x] Re-verified live log sites across all 13 target modules and
    `tests/expected_log_allowlist.yaml` (`baseline_error_count: 255`, `error_margin: 5`;
    `scripts/verify_test_log_guardrails.py`) at HEAD `31548c5f`
  - [x] Documented process observability, canonical `execution_id` contract (`[0-9a-f]{16}`,
    `execution_id=%s`, no secrets/PII, 0 new metrics, 3 new child `DEBUG` events), strict `TD-12`
    (`PYPOST-1669`) HTTP/Git failure/timeout/cancel exclusions (20 HTTP + 13 Git sites), and
    per-child log-site / `tests/expected_log_allowlist.yaml` expectations for
    `PYPOST-1742`–`PYPOST-1746` in `ai-tasks/PYPOST-1673/50-observability.md`
  - [x] Run `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: PASS (verdict, downstream contract, `TD-12` exclusion counts, and allowlist baseline
    `255` verified).
- [x] **STEP 7: Technical Debt Analysis**
  - [x] Reviewed `ai-tasks/PYPOST-1673/00-roadmap.md`, `10-requirements.md`, `20-architecture.md`,
    `25-failing-repro.md`, `30-development.md`, `40-code-cleanup.md`, `50-observability.md`, and
    `ai-tasks/PYPOST-1663/decomposition-notes.md`
  - [x] Read-only live Jira and repository verification at HEAD `31548c5f`: AC-6 JQL re-confirmed
    (`5` / `0`), Sprint 2134 rank order matches DAG with zero external blockers, `PYPOST-1663` + 13
    neighbours (`PYPOST-1628`, `1645`, `1652`, `1654`, `1659`–`1662`, `1664`–`1666`, `1668`,
    `1669`) checked for ownership; `FILE_CAPS` (`worker.py` `180/180`, `mcp_server_impl.py`
    `403/407`), `function-complexity-caps.toml` (`17 + 26 = 43`), and
    `tests/expected_log_allowlist.yaml` (`255/260`) confirmed live
  - [x] Write `ai-tasks/PYPOST-1673/60-tech-debt.md`: TD-1..TD-11 documented (all `NON-BLOCKER`,
    mapped to existing Jira owners or accepted status, `0` new issues needed); `AC-1`..`AC-9`
    explicitly assessed (all met; `make check` at COMMIT) with verdict `0 BLOCKER` items
  - [x] Run `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: PASS (TD-1..TD-11 owners, AC-1..AC-9, live JQL `5` / `0` & `23/23` links verified).
- [x] **STEP 8: Dev Docs**
  - [x] Inspected `doc/dev/` (`doc/dev/observability_audit.md`, `doc/dev/logging.md`,
    `doc/dev/performance_audit.md`, `doc/dev/README.md`) for `PYPOST-1663`, `TD-6`, and `F-P1-007`
    references
  - [x] Updated `doc/dev/observability_audit.md` following the `PYPOST-1672` precedent:
    - Appended decomposition note to the `TD-6` (`PYPOST-1663`) Scope cell in `### Debt Items`
      (`:129`), recording decomposition by `PYPOST-1673` into `PYPOST-1742`–`PYPOST-1746` in
      Sprint 2134 with an in-page link to `#execution-identifier-decomposition-pypost-1663`
    - Added `### Execution Identifier Decomposition (PYPOST-1663)` (`:217`–`245`) with Sprint 2134
      summary (`5` open Debt children, `20` SP total), link to
      `../../ai-tasks/PYPOST-1663/decomposition-notes.md`, 3-phase planned execution order with
      browse links for `PYPOST-1742`–`PYPOST-1746`, and downstream `PYPOST-1669` (`TD-12`) note
    - Preserved all `PYPOST-1617` audit metrics and open-status text verbatim; left
      `doc/dev/logging.md` and `doc/dev/README.md` untouched (runtime `execution_id` docs belong
      to `PYPOST-1742`–`PYPOST-1746`)
  - [x] Verified Markdown hygiene (`0` new non-table lines `> 100` chars, `0` trailing whitespace,
    relative link target exists and is not git-ignored, anchor matches heading, zero edits to
    `pypost/` or `tests/`)
  - [x] Run `make lint` and `make verify-ai-tasks` (both exit 0)
  - Review: PASS (`doc/dev/observability_audit.md`, anchors/links, and `logging.md` preservation
    verified).
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1673/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1673/20-architecture.md`

### STEP 3: Failing Repro

- `ai-tasks/PYPOST-1673/25-failing-repro.md` (`N/A — no behavioral change`)

### STEP 4: Development

- `ai-tasks/PYPOST-1663/decomposition-notes.md`
- `ai-tasks/PYPOST-1673/30-development.md`
- Jira child issues `PYPOST-1742`–`PYPOST-1746` under `PYPOST-1663` in Sprint 2134 (zero changes
  under `pypost/`, `tests/`, or `doc/` per `AC-9`)

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1673/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1673/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1673/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/observability_audit.md` (`TD-6` row and
  `Execution Identifier Decomposition (PYPOST-1663)` subsection, linking to
  `ai-tasks/PYPOST-1663/decomposition-notes.md`)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
