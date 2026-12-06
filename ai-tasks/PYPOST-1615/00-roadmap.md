# Roadmap: PYPOST-1615

## Task Metadata

- **Implementation language**: Python (audit and analysis; no production or test code changes in scope)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [x] [ai-tasks/PYPOST-1615/10-requirements.md](10-requirements.md)
- [x] **STEP 2: High-Level Architecture Design**
  - [x] [ai-tasks/PYPOST-1615/20-architecture.md](20-architecture.md) — Test coverage & quality audit design (7-phase plan, critical-path map, `P0`–`P3` rubric, 6-state `PYPOST-686` delta methodology, Step 3 `N/A`)
- [x] **STEP 3: Failing Repro Test**
  - [x] N/A — no behavioral change (audit/analysis only)
- [x] **STEP 4: Development**
  - [x] Execute Phases 1–7 of `20-architecture.md` (read-only static AST/hygiene scans + Make-only targets via `td-log`: `lint`, `verify-ai-tasks`, `typecheck`, `check-baseline-metrics`, `check-mcp-fixtures`, `check-package-data`, `test`, `test-cov`, `test-slow`, `test-gui-batch`, `test-agent-e2e`, and isolated triage)
  - [x] Audit Report: [30-audit-report.md](30-audit-report.md) (`86%` coverage / `36,531` stmts across `333` modules, `0` at `0%`, `22` `<70%`; `514` test modules / `5,560` items; `make test` `493 passed / 13 failed / 7 skipped`; `make test-cov` `491 passed / 15 failed / 7 skipped`; `2 P0, 5 P1, 4 P2, 2 P3` findings; `PYPOST-686` & `PYPOST-716`–`727` reconciliation)
  - [x] Verify read-only integrity (`git diff --stat pypost/ tests/ scripts/ doc/ .github/` empty) and clean temporary `.coverage_parallel/`
- [x] **STEP 5: Code Cleanup**
  - [ai-tasks/PYPOST-1615/40-code-cleanup.md](40-code-cleanup.md) — audit artifact & markdown cleanup report; fixed unintended `+` bullet continuation in `20-architecture.md:313`, verified markdown/link hygiene across `ai-tasks/PYPOST-1615/*.md`, `make lint`, `make verify-ai-tasks`, and empty diff across `pypost/`, `tests/`, `scripts/`, `doc/`, `.github/`
- [x] **STEP 6: Observability**
  - [ai-tasks/PYPOST-1615/50-observability.md](50-observability.md) — audit-only observability report (`N/A` production logs/metrics/alerting; verified positive test observability controls: `expected_log_allowlist.yaml` + `verify_test_log_guardrails.py`, `tests/_pytest_plugins/` duration/failure-dump hooks, `run_parallel_tests.py` `JsonReporter` & structured lifecycle logs, `qt_root_audit_plugin.py`, `parse_timeout_audit.py`/`audit_test_durations.py`; indexed `F-P0-02`, `F-P1-02`, `F-P1-05`, `F-P2-04` with `PYPOST-1617` cross-references)
- [x] **STEP 7: Technical Debt Analysis**
  - [ai-tasks/PYPOST-1615/60-tech-debt.md](60-tech-debt.md) — audit technical debt analysis (`0` BLOCKER items; `13/13` findings classified `NON-BLOCKER` and accounted for with zero gaps/double-counting; deduplicated against existing open Jira keys `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567` and cross-referenced with `PYPOST-1617` & adjacent open Debt issues; consolidated into `11` unticketed follow-up Debt items `TD-1`–`TD-11` with verified repo symbols and Make-only Acceptance Criteria)
- [x] **STEP 8: Dev Docs**
  - [ai-tasks/PYPOST-1615/70-dev-docs.md](70-dev-docs.md) — Step 8 developer documentation summary, maintainer takeaways, and follow-up Jira links (`PYPOST-1635`–`PYPOST-1645`, reused open keys `PYPOST-1474`, `PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, cross-reference `PYPOST-1617`)
  - [doc/dev/test_audit.md](../../doc/dev/test_audit.md) — refreshed with verified `PYPOST-1615` findings, `PYPOST-686` (`PYPOST-716`–`727`) delta reconciliation, coverage breakdown (`15` genuine + `7` `QThread.run()` blind spots), local-vs-CI parity table, and Jira Debt links
  - [doc/dev/README.md](../../doc/dev/README.md) — updated Audits TOC entry to `(PYPOST-686 / PYPOST-1615)`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1615/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1615/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1615/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1615/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1615/60-tech-debt.md`

### STEP 8: Dev Docs

- [70-dev-docs.md](70-dev-docs.md) (Step 8 dev-docs summary, maintainer takeaways, & Jira links)
- [doc/dev/test_audit.md](../../doc/dev/test_audit.md) (refreshed `PYPOST-1615` test coverage & quality audit summary + `PYPOST-686` delta)
- [doc/dev/README.md](../../doc/dev/README.md) (updated Audits TOC label to `PYPOST-686 / PYPOST-1615`)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
