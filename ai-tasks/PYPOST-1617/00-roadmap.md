# Roadmap: PYPOST-1617

## Task Metadata

- **Implementation language**: Python (audit and analysis; no production, test, script, or runtime code changes in scope)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [ai-tasks/PYPOST-1617/10-requirements.md](10-requirements.md) — business goals, audit scope, `FR-1`–`FR-10`, `AC-1`–`AC-10`, `PYPOST-688` delta baseline (`doc/dev/observability_audit.md`), explicit non-goals including the no-code-change criterion (`AC-10`), and a cross-audit boundary table that separates findings already ticketed by `PYPOST-1613`–`PYPOST-1616` (`PYPOST-1625`, `PYPOST-1626`, `PYPOST-1628`, `PYPOST-1630`, `PYPOST-1631`, `PYPOST-1632`, `PYPOST-1635`, `PYPOST-1645`, `PYPOST-1646`, `PYPOST-1647`, `PYPOST-1649`, `PYPOST-1654`, `PYPOST-1655`) from the policy items deferred to `PYPOST-1617` (`ERROR` vs `WARNING` severity, `DEBUG` logging policy, log-sink hygiene, cross-component event correlation, `MetricsRegistry` label hygiene, `/metrics` operational posture)
- [x] **STEP 2: High-Level Architecture Design**
  - [ai-tasks/PYPOST-1617/20-architecture.md](20-architecture.md) — 9-phase read-only observability and logging audit plan mapping `FR-1`–`FR-10` and `AC-1`–`AC-10`; verified inventory (`333` modules / `70,191` LOC, `179` logger modules, `1,382` AST logger calls, `5` process entry points with `4` `basicConfig` sites, `67` Prometheus + `67` OTel instruments with `61`-method protocol parity, OTel tracker with no production caller, `20` instruments missing from `doc/prometheus_monitoring.md`, allowlist `195` + `5` / `41` rules); deterministic measurements `M-1`–`M-12` including the `FR-8` cross-component correlation method (GUI, daemon, MCP worker, Git); `P0`–`P3` severity rubric; six-state `PYPOST-688` delta rubric for `R-P1-001`–`R-P3-004` (`PYPOST-741`–`752`); sibling boundaries (`PYPOST-1613`–`1616`) and deferred-item ledger; explicit `Step 3: N/A — no behavioral change (audit/analysis only)` rationale
- [x] **STEP 3: Failing Repro Test**
  - [x] N/A — no behavioral change (audit/analysis only); see [20-architecture.md](20-architecture.md) Step 3 decision (`AC-10` forbids edits to `tests/`)
- [x] **STEP 4: Development**
  - [x] Executed all 9 audit phases with `M-1`–`M-12` (9 read-only `python3 -I` AST scanners kept outside the repo, 2 of them added in fix round 1, sources in the report appendix); make targets via `td-log`: `lint` 0, `typecheck` 0, `check-baseline-metrics` 0, `verify-ai-tasks` 0, `test` 2 (14 pre-existing failures on an unmodified tree, listed for triage); 20 findings — 0 P0, 10 P1, 7 P2, 3 P3 (fix round 1: `F-P2-003` re-rated to `F-P1-009` by the path-only escalation rule; new `F-P1-010`, `F-P2-008`); `PYPOST-688` delta 5 Resolved / 6 Partially resolved / 1 Regressed; Step 2 inventory reproduced exactly, 5 corrections explained; all 7 deferred items resolved, 13 sibling keys deduplicated → [30-audit-report.md](30-audit-report.md); zero edits to `pypost/`, `tests/`, `scripts/`, build/CI
- [x] **STEP 5: Code Cleanup**
  - [ai-tasks/PYPOST-1617/40-code-cleanup.md](40-code-cleanup.md) — Markdown-only cleanup of the task artifacts per `lsr-markdown` (tables, list spacing, headings, fences, whitespace, `30` relative links, ID format all valid; one fix: backticked bare `AC-10` in the `STEP 3` sub-item; `30-audit-report.md` unchanged); `td-log`-wrapped `make lint` 0, `typecheck` 0, `verify-ai-tasks` 0; `make test` not re-run (Step 4 result on the same unmodified tree stands); empty diff across `pypost/`, `tests/`, `scripts/`, `doc/`, build, and CI
- [x] **STEP 6: Observability**
  - [ai-tasks/PYPOST-1617/50-observability.md](50-observability.md) — audit-only observability report (`N/A` production logs/metrics/alerting: `AC-10`, no production code change); verified positive controls from the accepted report (§ 10.1 plus §§ 4.5, 6.2, 7.2) with `file:line` (masked WebSocket URL `websocket_session.py:133` (§ 6.2), sink redaction helpers with a uniform `***` token, `0` f-string/`print()` with `.flake8` `T201`, `failed` instance gauge in both MCP modes (§ 7.2), Prometheus↔OTel name and label-key parity `67/67` plus protocol `61/61`, `142` loop sites classified with `108` Bounded, two bespoke limiters, metrics-server lifecycle, uvicorn alignment, traceback fidelity (§ 4.5)); `ERROR` allowlist gate explicitly not counted (CI-only, not exercised at runtime by this audit, `PYPOST-1635`); `R-P1-001` residuals mapped to `F-P2-001` and `PYPOST-1632`, `F-P1-001` scored New (WebSocket); index of all `20` findings (`0` P0 / `10` P1 / `7` P2 / `3` P3) with recommended future instrumentation; `PYPOST-688` delta 5 Resolved / 6 Partially resolved / 1 Regressed; `td-log`-wrapped `make lint` 0, `verify-ai-tasks` 0, `check-baseline-metrics` 0; scanner appendix § 11
- [x] **STEP 7: Technical Debt Analysis**
  - [ai-tasks/PYPOST-1617/60-tech-debt.md](60-tech-debt.md) — `0` debt introduced (empty diff across `pypost/`, `tests/`, `scripts/`, `doc/`, build, and CI); `0` BLOCKER; `12` new consolidated `Debt` items `TD-1`–`TD-12` (`9` High, `2` Medium, `1` Low; `TD-6` identifier propagation `F-P1-007` and `TD-12` failure-event context `F-P1-006`, sequenced after `TD-6`) with acceptance criteria, ticketed by the orchestrator as `PYPOST-1658`–`PYPOST-1669` (`TD-1`→`1658` … `TD-12`→`1669`; Jira story-point estimates total `81` SP, versus `65` SP indicative sizing in `60-tech-debt.md`); coverage matrix `20/20` findings, each owned once; `13` sibling keys cross-referenced (none fully covers a finding); `PYPOST-688` residuals mapped to `PYPOST-741`, `743`, `745`, `747`, `748`, `750`, `751` (all closed in Jira; residuals owned by TD items or `PYPOST-1631`); `14` pre-existing failing test files recorded `NON-BLOCKER — pre-existing` with node IDs from `make_test.log` (file-level form for the `-11`/`-7` crashes), linked to `PYPOST-1474`, `1567`, `1554`, `1636`, `1639`, `1553`, `1552`, `1566`
- [x] **STEP 8: Dev Docs**
  - [ai-tasks/PYPOST-1617/70-dev-docs.md](70-dev-docs.md) — Step 8 dev-docs summary, maintainer takeaways, docs reviewed with no change (owned by `TD-2`/`TD-3`/`TD-8`/`TD-9`/`TD-10`/`TD-11`), validation (`make lint`, `make verify-ai-tasks` exit `0`), and follow-up Jira links (`PYPOST-1658`–`PYPOST-1669`)
  - [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md) — added `PYPOST-1617` report/debt links, current executive summary and metrics, verified positive controls, 20-row finding → `TD-*` → Jira map, `TD-1`–`TD-12` debt table, `13` cross-referenced sibling keys, recommended § 4.7 guidance owned by `TD-*` items; corrected stale `PYPOST-688` facts (log level, instrument count, alert endpoint, `PYPOST-741`, MCP activity row); `PYPOST-688` figures relabelled as historical baseline with a 12-row scorecard (`5` / `6` / `1`, `R-P3-002` Regressed)
  - [doc/dev/README.md](../../doc/dev/README.md) — updated Audits index label to `(PYPOST-688 / PYPOST-1617)`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1617/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1617/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- `ai-tasks/PYPOST-1617/30-audit-report.md` (read-only audit report; zero edits to source, tests, scripts, or docs)

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1617/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1617/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1617/60-tech-debt.md`

### STEP 8: Dev Docs

- [70-dev-docs.md](70-dev-docs.md) (Step 8 dev-docs summary, maintainer takeaways, & Jira links)
- [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md) (`PYPOST-1617` re-audit summary + `PYPOST-688` historical baseline)
- [doc/dev/README.md](../../doc/dev/README.md) (Audits index entry)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
