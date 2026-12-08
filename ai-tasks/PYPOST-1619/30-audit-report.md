# PYPOST-1619: Documentation and ADR Alignment Audit Report

- **Task:** `PYPOST-1619`, Audit: documentation and ADR alignment (Epic `PYPOST-1612`)
- **Audit date:** 2026-12-08 (Step 4 run; Step 2 snapshot 2026-12-07)
- **Audit commit:** `4727e37c5eb0b52717dc48865b10682928cb2d39` (working tree unmodified except the
  untracked `ai-tasks/PYPOST-1619/` and `ai-tasks/sprint-2129/`)
- **Scope:** `204` tracked Markdown files (`doc/user/`, operator documents, `README.md`,
  `doc/dev/`, `doc/adr/`, `AGENTS.md`, other), the ADR index, `make verify-ai-tasks` and
  `1,315` tracked `ai-tasks/` folders, and the `PYPOST-690` delta.
- **Baseline:** [PYPOST-690/30-audit-report.md](../PYPOST-690/30-audit-report.md) (`2026-06-12`)
  and its `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-765`–`PYPOST-776`), plus `D-003`.
- **Plan followed:** [20-architecture.md](20-architecture.md), Phases 0–11, methods `M-1`–`M-25`,
  scanners `S-1`–`S-8` with self-checks `SC-1`–`SC-7`, the documentation `P0`–`P3` rubric with
  its three refinements, the four-state delta rubric, and the ADR-required and index-format
  rules. Deviations are listed in section 2.6.
- **Evidence companion:** [31-audit-evidence.md](31-audit-evidence.md) (`E-1`–`E-9`).
- **Revision:** rework after the Step 4 review (2026-12-08): full claim ledger with oracles,
  full reading of the priority set, `M-11` and `S-4` over all documents; first-round
  deviations D-2–D-4 withdrawn (section 2.6).
- **Non-intrusiveness (`AC-14`):** zero edits outside `ai-tasks/PYPOST-1619/`. Repository
  commands ran only as `td-log run test --task PYPOST-1619 -- make <allowlisted target>`.
  Scanners ran from the scratch directory with `python3 -I -B` under an audit hook that blocks
  writes outside the scratch `out/`, network, and non-read-only `git`. `git status --porcelain`
  was identical before and after every phase (section 3.4). No Jira calls were made in Steps
  4–6; the orchestrator ran the Appendix I ledger in Step 7, and its results replace the
  provisional labels.

---

## 1. Executive Summary

The User Guide is right on its primary paths, and the developer guides are wrong in predictable
places: wherever a subsystem changed after its guide was written. Every line of the `21` user and
operator documents was read and split into single claims (`M-5`, one claim per occurrence): of
`1,762` claims, `1,621` are Accurate, `110` Inaccurate (`6.2%`), and `31` Unverifiable. The
Inaccurate claims cluster in four pages: `websocket.md` (`35`), `doc/prometheus_monitoring.md`
(`32`: `31` are metric-catalog drift Covered by `PYPOST-1667`, `1` is the broken anchor
`F-P2-029`), `settings.md` (`18`), and the hotkey, interface, and probe lines of `hotkeys.md`,
`interface.md`, and `mcp-tools.md` (`16`). Install, run, test, and MCP agent setup instructions are
accurate. The metrics scrape path and port (`/metrics`, `9080`) are accurate, but the metric
catalog is not: the documented default host, the instrument counts, two label sets, and the
OpenTelemetry statement are wrong (section 5.2).

The developer side has three structural gaps:

- **The ADR index stopped at `2026-07-14`.** Ten ADR-required decisions have no row: the headless
  daemon, the agent UI sidecar and its attach IPC, Git collection libraries, the WebSocket
  subsystem, process-isolated MCP workers, standalone MCP execution, cancellation tokens and the
  zombie reaper, the OpenTelemetry backend, the `core/qt` layer, and environment encryption at
  rest (`F-P1-003`–`F-P1-012`). Six existing rows need an update: `ADR-002`, `004`, `005`, and
  `007` record decisions that have since changed, and `ADR-006` and `ADR-010` link drifted
  guides. Only one decision
  (process isolation) has its rationale written down with alternatives and consequences, so the
  index-only model fails the rationale check for `18` of `20` matrix entries: the format decision
  is **full ADR records** (section 9.4).
- **Contributor guides drifted from the code.** All `31` priority guides were read in full: `2`
  are Current, `8` show Minor drift, `19` are Drifted, and `2` are Misleading. `137` broken code
  references remain after confirmation, in `39` files. `websocket_architecture.md` describes a
  module layout that never existed, `architecture.md` still counts `141` modules (there are `333`)
  and calls the script runner a sandbox, `presenter_architecture.md` documents a
  `HistoryPresenter` that never existed, and `mcp_proxy.md` documents a forwarded call, a method,
  and configuration defaults that do not exist.
- **The task-workflow path leaves the repository.** `doc/dev/setup.md:372` links the workflow
  definition into git-ignored `.cursor/`; `13` more links in `5` guides point into `.cursor/` or
  `.claude/`; `td-log` and the Jira MCP prerequisite are documented nowhere (`F-P1-002`).

Major user-visible gap: the Library Manager (File menu, Libraries button, Git-backed collection
libraries) has no User Guide page (`F-P1-001`), and `doc/user/builtin-mcp.md` is missing from the
User Guide index.

Mechanics: the Markdown gates check `17` files for format and `19` for links, and all of those are
clean. The other `185` files are not gated: `153` files have at least one rule violation (`4,305`
long lines), `18` relative links and `6` anchors are broken, and `418` `file://` links in `20`
guides point at one developer's checkout. `make verify-ai-tasks` passes, but it does not recognize
`574` closed roadmaps, `159` of which would report missing artifacts. Four documents claim that CI
runs the artifact check or `make check`; CI runs neither.

### 1.1 Results at a glance

| Item | Result |
| --- | --- |
| Gates (`AC-12`) | `make test` exit `2` (`492` passed, `14` failed, `7` skipped of `513` files); all `9` other allowlisted targets exit `0` |
| Failing-test triage | `13` failing files mapped to open keys `PYPOST-1474`, `1567`, `1554`, `1636`, `1566`, `1553`, `1552`, and `1639` (all To Do, Step 7); `1` flaky file (`FT-1`) already ticketed by `PYPOST-1338` and `PYPOST-1318` (To Do), so no new failing-test issue |
| Self-checks | `SC-1`–`SC-7` all PASS |
| `FR-2` claims | `1,762` in `21` files: `1,621` Accurate, `110` Inaccurate, `31` Unverifiable (`U-EXT` `21`, `U-RUNTIME` `9`, `U-VAGUE` `1`); `538` candidates rejected; oracle lines verified: `1,557` PASS, `205` NA, `0` FAIL |
| `FR-3` narrative | `31` priority guides read in full (`12,525` lines): `2` Current, `8` Minor drift, `19` Drifted, `2` Misleading (lint and slug-only anchors not counted) |
| `FR-4` freshness | `283` `S-4` flags verified one by one; `M-11` dating for all `196` documents: `74` with a major subsystem change after their last update |
| Findings | `0` P0, `12` P1, `39` P2, `54` P3 (`105` total); `4` candidates Covered by existing keys (`PYPOST-1554`, `1667`, `1657`, `1668`; open, Step 7) |
| `PYPOST-690` delta | `3` Resolved, `7` Partially resolved, `2` Regressed, `0` Not addressed; `D-003` Partially resolved |
| ADR | `10` rows: `4` Current, `6` Needs update, `0` Superseded; `10` missing ADR-required rows; format decision: **full records** |
| Deferred items | `DI-1`–`DI-8` New findings; `DI-9`–`DI-12` Partly covered (code-only keys `PYPOST-1628`, `1629`, `1631`, To Do, Step 7) |
| Follow-up candidates | `11` (`TD-1`–`TD-11`); `TD-12` (`FT-1`) dropped in Step 7 as Covered by `PYPOST-1338` and `PYPOST-1318`; `F-P3-007` and `F-P3-034` owned by the Step 8 refresh |
| Jira query ledger | `83` rows (Appendix I), run by the orchestrator in Step 7 |

### 1.2 Top findings

| ID | Severity | Title |
| --- | --- | --- |
| `F-P1-001` | P1 | Library Manager and Git collection libraries have no User Guide page |
| `F-P1-002` | P1 | Task-workflow onboarding hop depends on git-ignored files and undocumented tools |
| `F-P1-003`–`F-P1-012` | P1 | Ten ADR-required decisions have no ADR row |
| `F-P2-003` | P2 | `websocket.md`: badge, filters, export, probe fields, and buffer settings do not match the UI |
| `F-P2-001` | P2 | `settings.md` WebSocket table names keys that do not exist and wrong defaults |
| `F-P2-014` | P2 | `websocket_architecture.md` describes modules, classes, and metrics that never existed |
| `F-P2-035` | P2 | `architecture.md` calls the post-request script runner a sandbox |
| `F-P2-032` | P2 | `make verify-ai-tasks` does not recognize `574` closed roadmaps (`159` hide missing files) |

### 1.3 Jira scope coverage map

| Jira scope item | Scope item | Requirement | Report section |
| --- | --- | --- | --- |
| Scope (1) | Inventory of the audited documents | `FR-1` | 4, `E-1` |
| Scope (1) | Accuracy of `doc/user/`, `doc/mcp_integration.md`, `doc/prometheus_monitoring.md`, `README.md` | `FR-2` | 5, `E-2` |
| Scope (1) | Accuracy of `doc/dev/` | `FR-3` | 6, `E-3`, `E-7` |
| Scope (1) | Freshness (stale references to removed or renamed code) | `FR-4` | 7, `E-3.2`, `E-8`, `E-9` |
| Scope (2) | ADR completeness and currency (Git libraries, standalone MCP, cancellation and zombie reaper, other major changes) | `FR-6` | 9 |
| Scope (3) | Markdown lint and relative link checks | `FR-7` | 10, `E-4`, `E-5` |
| Scope (3) | Onboarding gaps and feature completeness | `FR-5` | 8 |
| Scope (3) | `make verify-ai-tasks` artifact drift | `FR-8` | 11, `E-6` |
| Context | `PYPOST-690` baseline delta | `FR-9` | 12 |
| Context | Items deferred by sibling audits and dedupe | `FR-10` | 13 |
| Deliverable 1 | Findings in `ai-tasks/PYPOST-1619/` | `FR-11`, `FR-13` | 1–14, 16 |
| Deliverable 2 | Follow-up Jira issues for remediation | `FR-12` | 15 |

**Verdict:** user-facing documentation is fit for its primary paths, with a P2 accuracy backlog
in the settings and WebSocket pages (the metric-catalog drift is owned by `PYPOST-1667`). The
architecture record is not: the ADR index and the onboarding architecture guides describe the
system as of mid-2026. No finding blocks this audit, and every pre-existing test failure is
NON-BLOCKER.

---

## 2. Scope, Non-goals, Boundaries, Methodology

### 2.1 Scope and non-goals

In scope: the `204` files of the `S-1` inventory (`git ls-files '*.md'` minus task folders,
`ai-tasks/_audit/`, `ai-sprints/`, and sprint folders), the ADR index, the artifact verifier, its
baseline, and the task folders. Out of scope (from [10-requirements.md](10-requirements.md)):
editing any document or code, fetching external links, launching the GUI, daemon, MCP servers,
or agent sidecar, and re-auditing sibling topics (`PYPOST-1613`–`PYPOST-1618`) except where a
document claim depends on them.

### 2.2 Per-area check matrix (as executed)

| Area | Files | `FR-2` claims | `FR-3` mechanical | `FR-3` narrative | `FR-4` | `FR-5` | `FR-6` | `FR-7` | `FR-8` |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- | --- |
| `doc/user/` + `doc/README.md` | 17 | Full (every line read, `M-5` one claim per occurrence) | — | — | Yes | Feature coverage, onboarding | — | Yes | — |
| Operator (`doc/mcp_integration.md`, `doc/prometheus_monitoring.md`) | 2 | Full | — | — | Yes | Onboarding | — | Yes | — |
| `README.md`, `examples/README.md` | 2 | Full | — | — | Yes | Onboarding | — | Yes | — |
| `doc/dev/` non-tech-debt | 169 | — | Every file (`S-3`) | Priority set `31` (read in full) | Yes | Guide coverage, index | Linked guides | Yes | Convention docs |
| `doc/dev/tech-debt/` | 8 | — | Every file | — | Mechanical | Reachability | — | Yes | — |
| `doc/adr/README.md` | 1 | — | Yes | Full | Yes | Onboarding hop | Full | Yes | — |
| `AGENTS.md` | 1 | — | Yes | Full | Yes | Onboarding | — | Yes | Yes |
| Other (`config/test/README.md`, fixtures README, `tech-debt-diff.md`, consolidated ledger) | 4 | — | Yes | — | Mechanical | — | — | Yes | Ledger |

### 2.3 Methods and scanners

| Scanner | Methods | Output (scratch `out/`) | Result at `4727e37c` |
| --- | --- | --- | --- |
| `S-1` `s1_inventory.py` | `M-2`, `M-3` | `s1_inventory.jsonl` | `204` files |
| `S-2` v2 `s2v2_extract.py`, `s2v2_prom.py`, `s2v2_decisions.py`, `s2v2_resolve.py`, `oracle.py`, `oracle_repoint.py`, `oracle_tokens.py`, `verify_oracles.py` | `M-5`, `M-6` | `s2v2_final.jsonl`, `s2v2_rejected.jsonl`, `s2v2_summary.json`, `oracle_verify.jsonl` | `1,999` candidates, `538` rejected, `301` added, `1,762` final; every oracle line holds every key atom of the claim or its documented equivalent, short or common tokens only in a module bound to the section (`1,557` PASS, `205` NA, `0` FAIL) |
| `S-2` v1 `s2_s4_scan.py`, `s2_verify.py`, `s2_resolve.py` | first-round `M-5`, `M-6` (superseded by v2) | `s2_final.jsonl` | `709` final (not used for any number in this report) |
| `S-3` `s3_refs.py`, `s3_confirm.py` | `M-7`, `M-9` | `s3_refs.jsonl`, `s3_confirmed.jsonl` | `15,148` references in `175` files; `1,207` raw broken; `138` confirmed (`137` after the Step 7 correction, section 6.1) |
| `S-4` `s2_s4_scan.py` | `M-10`, `M-12` | `s4_flags.jsonl` | `135` gate, `28` as-of, `120` count flags |
| `S-5` `s5_lint.py` | `M-18` | `s5_records.jsonl`, `s5_summary.json` | `20` rule-area cells with violations in `153` files |
| `S-6` `s6_links.py` | `M-4`, `M-19` | `s6_strict.jsonl`, `s6_summary.json` | `4,140` links |
| `S-7` `s7_shapes.py` | `M-21` | `s7_shapes.jsonl`, `s7_summary.json` | `1,316` folders on disk, `1,315` tracked |
| `S-8` `s8_history.py` | `M-16` | `s8_history.json` | entry points, primitives, clusters |
| `S-4` verification `s4_gate.py`, `s4_verify.py` | `M-10`, `M-12` | `s4_gate_pass1.jsonl`, `s4_verify.jsonl` | `283` flags judged (`E-9`) |
| `m11.py` | `M-11` | `m11.jsonl` | `196` documents, `140` with code paths, `74` with a major change (`E-8`) |
| `tscan.py`, `rd.py`, `show.py` | `M-8` support | `testing_tscan.txt` | `testing.md`: `36` token misses, all inside `F-P2-015`/`F-P2-016` or placeholders |
| `p3_priority.py`, `gen_evidence.py` | `M-8` support, `E-1`–`E-9` | `p3_priority.json`, `p8_verdicts.jsonl`, `31-audit-evidence.md` | roll-up only |

Every scanner imports `guard.py` (audit hook) and `md.py` (fence, code-span, and slug helpers).
`s5_lint.py`, `s6_links.py`, and `s7_shapes.py` embed verbatim copies of
`scripts/lint_user_docs.py:24`–`72`, `scripts/check_user_docs_links.py:26`–`98`, and
`scripts/verify_ai_task_artifacts.py:21`–`69`; a byte diff confirmed each copy (`VERBATIM-OK`).
The scanners added in the rework are read-only too (`guard.git` allows only read-only git).
Sources are in Appendix G.

### 2.4 Self-checks (`SC-1`–`SC-7`), run before any number was used

| Check | Assertion | Result |
| --- | --- | --- |
| `SC-1` | Base rules (`L-1`–`L-5`) report `0` violations on the `17` format-gated files (gate is green) | PASS (`0`) |
| `SC-2` | Independent re-implementation equals the verbatim gate copy on all `204` files | PASS (`copy_mismatch=[]`) |
| `SC-3` | Parity link mode reports `0` errors on the `19` link-gated files | PASS (`0`) |
| `SC-4` | Parity link mode equals the verbatim gate copy on all `204` files | PASS (`57` = `57`) |
| `SC-5` | `18` lint fixtures each give exactly one record of their own rule; the clean fixture gives `0` | PASS (`18`/`18`) |
| `SC-6` | Link fixture: each class and cause appears once; the resolved link and anchor give `0` broken | PASS |
| `SC-7` | Roadmap replica completed count equals `make verify-ai-tasks` | PASS (`560` = `560`) |

### 2.5 Coverage honesty table

| Check | Checked mechanically | Checked by reading | Not checked |
| --- | --- | --- | --- |
| `FR-2` claims | `1,999` candidates in `21` files: backticked spans, emphasized UI text, fenced commands and config elements, table cells, and the `301` metric rows of `prometheus_monitoring.md` (`scan/s2v2_extract.py`, `s2v2_prom.py`) | Every line of the `21` files; a second full pass for descriptive prose (lists, counts, behaviours, absence claims) and a third, sentence by sentence, for `C-9` behaviour (`68` rows, per file in section 5); `301` claims added while reading; `538` candidates rejected with a reason (`295` same claim on the same line, normalised text); each Accurate or Inaccurate verdict carries an oracle (`path:line`, `git ls-files`, or a count or absence command) whose line was re-read by `scan/verify_oracles.py` for the claimed token or its documented equivalent; short or common tokens only in a bound module: `1,557` PASS, `205` NA, `0` FAIL | Behaviour that needs a running app or a third party (`31` Unverifiable, reasons in 5.2) |
| `FR-3` references | All `175` `doc/dev/`, root, and other files: `15,148` references | `1,207` raw broken narrowed to `138` by reason-coded confirmation and hand checks (`137` after the Step 7 correction, section 6.1) | Ambiguous (`283`) and External (`1,592`) tokens |
| `FR-3` narrative | `31`-file priority set (`12,525` lines): references, links, counts, as-of flags; every backticked path, test name, Make target, and `PYPOST_*` variable in `testing.md` (`scan/tscan.py`) | Every line of the `31` files; checked statements and oracles per document in `E-7` | The other `138` `doc/dev/` files are "mechanical only" (references, links, lint, `S-4` flags) |
| `FR-4` freshness | All `283` `S-4` flags (`120` count, `28` as-of, `135` gate) in `196` files; `M-11` dating for all `196` files (`scan/m11.py`) | Each flag judged with its context (`E-9`) | — |
| `FR-7` | All `204` files, all rules | Fixture review | External links (not fetched) |
| `FR-8` | All `1,316` folders | Convention documents and `AGENTS.md` | Indeterminate roadmaps (`166`) are listed, not judged |

### 2.6 Deviations from the design

| ID | Design item | What was done | Reason |
| --- | --- | --- | --- |
| D-1 | `M-7` reference kinds `R-1`–`R-9` | Added `R-10` (Qt `objectName` strings `pypost_*`: `170` resolved, `0` broken; `171` after the Step 7 correction of `websocket_stream_inspector.md:242`) and `R-1x` (git-ignored path) | `pypost_*` tokens are widget IDs, not metric names; without `R-10` they were false `R-8` breaks. Git-ignored targets need their own cause (`M-19`) |
| D-5 | Granularity "one finding per defect per document" for stale references | Mechanical stale references grouped by cause (one rename commit, one deletion set, one symbol class), every instance in `E-3.2`; narrative defects stay per document | Keeps `137` references reviewable as a handful of findings; each instance is still listed |
| D-6 | A finding card for every finding | P3 findings use one table row per finding that carries every card field | Readability; `54` P3 cards would add about `700` lines |
| D-7 | Phase 0 flake re-run for every failing node | `test_lockfile_verification.py` not re-run | The node calls `make check-lock-dev`, outside the allowlist |
| D-8 | Step 2 expectation "index format: likely hybrid" | Decision is **full records** | Evidence: check 1 fails for `18` of `20` matrix entries (rule order 1 wins) |
| D-9 | ADR granularity "one finding per existing row that needs an update" | `ADR-006` and `ADR-010` are Needs update only because their linked guides drifted; no separate ADR finding, the guide defects are graded once (`F-P2-037`, `F-P2-015`) | Avoids grading one defect twice (tie rule 1); the format decision already adds one guide-refresh item per Drifted guide |
| D-10 | Self-check results reported in section 10 and Appendix H (`20-architecture.md`, `SC-1`–`SC-7`) | All `SC-1`–`SC-7` results are reported once in § 2.4; Appendix H keeps the commands | One place for every pre-use check, read before any scanner number |

The first-round deviations D-2 (targeted reading of the priority set), D-3 (token-line claim
extraction), and D-4 (subsystem dating for `13` guides only) were withdrawn in this revision: the
work they shortened was redone in full (sections 5, 6.2, and 7).

---

## 3. Gate Results and Failing-Test Triage (`AC-12`, `AC-14`)

### 3.1 Preflight

| Item | Value |
| --- | --- |
| `git rev-parse HEAD` | `4727e37c5eb0b52717dc48865b10682928cb2d39` (equals the Step 2 snapshot) |
| Python | `3.13.5` (`.venv`) |
| Venv stamps | test and OTel `2026-12-04`, initialized `2026-10-10`; all newer than `pyproject.toml` (`2026-10-15`) |
| `git status --porcelain` before | `?? ai-tasks/PYPOST-1619/`, `?? ai-tasks/sprint-2129/` |
| `ai-tasks-artifacts-baseline.json` sha256 | `cc9dd57fd50425e785a9c2d4bd8f0f5f1b27f9351a4b77277cfa80f45f1e7281` (unchanged at the end) |

### 3.2 `make` runs

| Target | Exit | Key output |
| --- | ---: | --- |
| `test` | 2 | `513` files: `492` passed, `14` failed, `7` skipped; wall `341.22 s` (`td-log` `344 s`) |
| `help` | 0 | Target list (used for the onboarding trace) |
| `lint` | 0 | Test lint OK (`408` accepted legacy occurrences), flake8 clean, "Markdown lint OK (17 files checked)", "Relative link check OK (19 files checked)" |
| `lint-docs` | 0 | Same `17` and `19` files |
| `check-docs-links` | 0 | `19` files |
| `typecheck` | 0 | mypy baseline OK (`175` known errors) |
| `verify-ai-tasks` | 0 | `560` completed tasks; `2` grandfathered legacy gaps (`PYPOST-88`, `PYPOST-89`: `60-tech-debt.md`) |
| `check-baseline-metrics` | 0 | OK |
| `check-mcp-fixtures` | 0 | Fixtures up to date |
| `check-ci-duration-evidence` | 0 | OK |
| `test` re-runs (`13` files) | see 3.3 | One `make test PYTEST_ARGS="<node ids>"` per failing file |

### 3.3 Failing-test triage (`failing-tests-triage.md`)

Known open keys (To Do as of 2026-12-07, per the orchestrator): `PYPOST-1474`, `1567`, `1554`,
`1636`, `1566`, `1553`, `1552`. File-to-key mappings follow the sibling precedent (`PYPOST-1617`
and `PYPOST-1618` section 3). `PYPOST-1639` and `FT-1` depend on ledger rows `J-01`–`J-14`
(Appendix I). Step 7 results: all eight keys, `PYPOST-1639` included, are To Do and their
summaries match the failing areas (`J-01`–`J-13`, `J-27`); `FT-1` is already ticketed by
`PYPOST-1338` and `PYPOST-1318`, both To Do (`J-14`), so no failing-test issue is created.

| Failing file (node) | Failure | Re-run | Classification | Key | Verdict |
| --- | --- | --- | --- | --- | --- |
| `test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples` | package set lacks `ui.{models,views,workers}` | failed | Deterministic | `PYPOST-1474` | NON-BLOCKER — pre-existing |
| `test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory` | seed lacks `ui/*/__init__.py` | failed | Deterministic | `PYPOST-1474` | NON-BLOCKER — pre-existing |
| `test_lockfile_verification.py::test_repro_check_lock_dev_detects_no_drift` | `make check-lock-dev` exit `2` | not re-run (D-7) | Deterministic (sibling evidence) | `PYPOST-1567` | NON-BLOCKER — pre-existing |
| `test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics` | snapshot row `395` vs measured `399` | failed | Deterministic | `PYPOST-1554` | NON-BLOCKER — pre-existing |
| `test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates` | recorded LOC `1300` ≠ `822` | failed | Deterministic | `PYPOST-1554` | NON-BLOCKER — pre-existing |
| `test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery` | inventory LOC mismatch | failed | Deterministic | `PYPOST-1554` | NON-BLOCKER — pre-existing |
| `test_env_dialog.py` (file) | worker exit `-11` | `-11` again | Deterministic crash | `PYPOST-1636` | NON-BLOCKER — pre-existing |
| `test_tabs_presenter_response_display.py` (file) | worker exit `-7` | `-7` again | Deterministic crash | `PYPOST-1636` | NON-BLOCKER — pre-existing |
| `test_response_search_flow_integration.py` (`4` nodes) | `libshiboken` object already deleted | failed | Deterministic | `PYPOST-1636` | NON-BLOCKER — pre-existing |
| `test_hidden_fields_syntax_validation_repro.py` (`2` nodes) | `ToolTipRole` wording | failed | Deterministic | `PYPOST-1566` | NON-BLOCKER — pre-existing |
| `test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` | `Errno 98` address in use | failed | Deterministic | `PYPOST-1553` | NON-BLOCKER — pre-existing |
| `test_mcp_process_reconfigure_repro.py::test_process_reconfigure_rejects_candidate_and_restores_service[before-bind-same-endpoint]` | `assert False` at `:176` | passed | Flaky (1 of 2) | `PYPOST-1552` (file) | NON-BLOCKER — pre-existing |
| `test_mcp_process_resource_limits_repro.py::test_hard_memory_limit_escalates_and_terminates_runaway_worker` | timeout `> 30 s` at `:519` | passed | Flaky (1 of 2) | `PYPOST-1639` (To Do, `J-13`; `PYPOST-1615` TD-5 names the file) | NON-BLOCKER — pre-existing |
| `test_collection_import_profile.py::test_plan_collection_import_large_dataset_performance`, `::test_plan_collection_import_conflict_matrix_profile` | `222.38 ms` CPU > `100 ms`; `85.94 ms` > `50 ms` | passed | Flaky (1 of 2): timing budget under full-suite load | `PYPOST-1338` (`::test_plan_collection_import_large_dataset_performance`), `PYPOST-1318` (`::test_plan_collection_import_conflict_matrix_profile`); To Do, `J-14` | NON-BLOCKER — pre-existing; `FT-1` already ticketed (no new issue; candidate `TD-12` dropped in Step 7) |

### 3.4 Integrity checks (`AC-14`)

- `git status --porcelain` before Phase 0, after `make test`, after each re-run, after each
  phase, and at the end: always `?? ai-tasks/PYPOST-1619/` and `?? ai-tasks/sprint-2129/`.
- **Core file.** `/home/src/core`, a git-ignored core dump present before the audit
  (`120,696,832` bytes, 2026-12-07 13:20), was **overwritten** by test runs: `119,283,712` bytes
  at 08:18 during `make test`, then `119,328,768` bytes at 08:20 during the `test_env_dialog.py`
  re-run (worker crash `-11`, `PYPOST-1636`). It is git-ignored, so `git status` is unchanged.
  Nothing was deleted.
- The audit hook blocked every write outside the scratch `out/`; no network connection was made.

---

## 4. Documentation Inventory (`FR-1`, `AC-2`)

Full table: [`E-1`](31-audit-evidence.md#e-1-documentation-inventory-fr-1-ac-2).

| Area | Files | Format gate | Link gate | Main audience |
| --- | ---: | ---: | ---: | --- |
| `doc/dev/` (non-tech-debt) | 169 | 0 | 0 | contributor |
| `doc/user/` | 16 | 16 | 16 | user |
| `doc/dev/tech-debt/` | 8 | 0 | 0 | maintainer |
| Other (`ai-tasks/00-tech-debt-consolidated.md`, `config/test/README.md`, `examples/README.md`, `tech-debt-diff.md`, `tests/fixtures/legacy_collections/README.md`) | 5 | 0 | 1 | maintainer, user |
| Root (`README.md`, `AGENTS.md`, `doc/README.md`) | 3 | 1 | 2 | user, agent |
| Operator (`doc/mcp_integration.md`, `doc/prometheus_monitoring.md`) | 2 | 0 | 0 | operator |
| `doc/adr/` | 1 | 0 | 0 | contributor |
| **Total** | **204** | **17** | **19** | |

Audiences (`M-3`): contributor `160`, maintainer `22`, user `19`, operator `2`, agent `1`.
Subjects (`M-3`, `E-1`) were reviewed by hand: the keyword rule filed `README.md` and
`doc/README.md` under `workflow/audit`; they are `general` (product overview and hub), and
`config/test/README.md` is `testing`.

**Reachability (`M-4`)** from the five indexes (`README.md`, `doc/README.md`,
`doc/user/README.md`, `doc/dev/README.md`, `doc/adr/README.md`): `187` reachable (`177` linked
directly, `10` only through other documents), `17` orphans. Orphans: `config/test/README.md`,
`tests/fixtures/legacy_collections/README.md`, and `15` `doc/dev/` guides
(`display_role_ownership_verification`, `google_drive_collection_example`,
`main_window_alert_reload_crash_classification`, `mcp_client_collections`, `mcp_client_hotkeys`,
`mcp_result_view_code_folding`, `mcp_runtime_validation`, `predefined_collection_library`,
`response_view_code_folding`, `strict_rendering_performance`, `template_expression_parser`,
`ui_theme_tokens`, `variable_autocomplete`, `variable_autocomplete_performance`,
`websocket_stream_view_code_folding`). The indirect-only user guide is
`doc/user/builtin-mcp.md` (`F-P2-009`).

**Table of contents:** `21` of `168` `doc/dev/` guides (excluding `README.md`) are not linked
from `doc/dev/README.md` (`F-P2-010`): the `15` orphans above plus
`agent_e2e_failure_artifacts`, `examples_library_format`, `mcp`, `mcp_persistence_diagnostics`,
`mcp_port_validation`, and `qt_activation_helper`.

**`CLAUDE.md`:** absent, and no tracked file mentions it. `AGENTS.md` is the only agent-rule file.

---

## 5. User and Operator Accuracy (`FR-2`, `AC-3`)

Full ledger with the oracle of every verdict (`path:line`; `git ls-files` for path claims):
[`E-2`](31-audit-evidence.md#e-2-claim-ledger-user-and-operator-documents-fr-2-ac-3).
Claim types (`M-5`): `C-1` command, `make` target, CLI entry point or flag; `C-2` file or
directory path; `C-3` settings key, default, or allowed value; `C-4` metric name, label, or
metrics endpoint; `C-5` MCP transport, port, tool name, or agent configuration element; `C-6`
numeric limit or threshold; `C-7` menu path, dialog name, or hotkey; `C-8` count; `C-9` behavior.
Counting: one claim per occurrence, one `C-1` per fenced command, one claim per configuration
element, one `C-7` per menu path; the same claim on the same line counts once (`duplicate span`).
Every line of the `21` files was read three times. The second pass looked only for descriptive
prose (feature and field lists, counts, behaviours, absence claims). The third pass re-read each
sentence for `C-9` behaviour (what happens when the user acts, what is shown, preserved, masked
or blocked) and added `68` `C-9` rows: `README.md` 1, `doc/README.md` 0, `mcp_integration.md` 1,
`prometheus_monitoring.md` 2, user `README.md` 0, `builtin-mcp.md` 4, `collections.md` 10,
`environments.md` 6, `getting-started.md` 1, `history-and-curl.md` 6, `hotkeys.md` 2,
`interface.md` 0, `mcp-client.md` 7, `mcp-tools.md` 3, `requests.md` 5, `scripts.md` 1,
`settings.md` 3, `templating.md` 0, `websocket.md` 5, `workflows.md` 2, `examples/README.md` 9
(plus `2` `C-5` and `1` `C-7`). Scanner candidates were accepted, rejected with a reason, or
supplemented by claims found while reading (`301`). Duplicates are matched on type and
normalised text (backticks, trailing `...` and leading `../` removed); a menu-path row that
repeats a bold label on its line, and a reading row that overlaps an earlier one by at least
60% of its words, are rejected as `duplicate span`.

**Oracle verification (`scan/verify_oracles.py`, `E-2`).** Every oracle line was re-read and must
contain the claimed text, or a documented equivalent recorded with the row: the code token that
decides a prose claim, the request `name` that `normalize_mcp_tool_name` turns into a tool name
(`core/mcp_tool_contract.py:124`), or the Qt key name (`Return` for `Enter`). Every key atom of
a claim must match. A short or common token (four characters or fewer, or a word such as `name`,
`true` or `Save`) must match as a whole word, and only in a module bound to that document section
(`BIND` in `scan/oracle_tokens.py`). Result: `1,557` PASS, `205` NA (`31` Unverifiable, `10`
counts recomputed by command, `164` `git ls-files`, JSON, or absence-command oracles), `0` FAIL.
`36` oracles were re-pointed in this round; `420` rows record their documented equivalent.

### 5.1 Claims per document

| Document | Claims | Accurate | Inaccurate | Unverifiable | Inaccurate share |
| --- | ---: | ---: | ---: | ---: | ---: |
| `README.md` | 47 | 44 | 0 | 3 | 0.0% |
| `doc/README.md` | 6 | 6 | 0 | 0 | 0.0% |
| `doc/mcp_integration.md` | 78 | 76 | 1 | 1 | 1.3% |
| `doc/prometheus_monitoring.md` | 376 | 341 | 32 | 3 | 8.5% |
| `doc/user/README.md` | 31 | 31 | 0 | 0 | 0.0% |
| `doc/user/builtin-mcp.md` | 32 | 32 | 0 | 0 | 0.0% |
| `doc/user/collections.md` | 107 | 107 | 0 | 0 | 0.0% |
| `doc/user/environments.md` | 85 | 82 | 3 | 0 | 3.5% |
| `doc/user/getting-started.md` | 47 | 45 | 0 | 2 | 0.0% |
| `doc/user/history-and-curl.md` | 33 | 33 | 0 | 0 | 0.0% |
| `doc/user/hotkeys.md` | 66 | 49 | 5 | 12 | 7.6% |
| `doc/user/interface.md` | 74 | 69 | 5 | 0 | 6.8% |
| `doc/user/mcp-client.md` | 45 | 43 | 1 | 1 | 2.2% |
| `doc/user/mcp-tools.md` | 62 | 55 | 6 | 1 | 9.7% |
| `doc/user/requests.md` | 87 | 84 | 0 | 3 | 0.0% |
| `doc/user/scripts.md` | 37 | 37 | 0 | 0 | 0.0% |
| `doc/user/settings.md` | 69 | 50 | 18 | 1 | 26.1% |
| `doc/user/templating.md` | 18 | 17 | 1 | 0 | 5.6% |
| `doc/user/websocket.md` | 92 | 55 | 35 | 2 | 38.0% |
| `doc/user/workflows.md` | 32 | 32 | 0 | 0 | 0.0% |
| `examples/README.md` | 338 | 333 | 3 | 2 | 0.9% |
| **Total (`21` files)** | **1,762** | **1,621** | **110** | **31** | **6.2%** (`6.4%` of verifiable) |

Rejected candidates (`M-5`, `E-2.1`): `538` (`not a claim` `158`, `duplicate span` `295`,
`example placeholder` `53`, `external fact` `32`).

### 5.2 Claims per type

| Type | Claims | Accurate | Inaccurate | Unverifiable |
| --- | ---: | ---: | ---: | ---: |
| `C-1` command or target | 32 | 29 | 1 | 2 |
| `C-2` path | 171 | 168 | 1 | 2 |
| `C-3` settings key or value | 131 | 110 | 21 | 0 |
| `C-4` metric or endpoint | 327 | 303 | 23 | 1 |
| `C-5` MCP transport, port, tool | 257 | 253 | 1 | 3 |
| `C-6` limit or threshold | 26 | 15 | 11 | 0 |
| `C-7` menu, dialog, hotkey | 464 | 415 | 37 | 12 |
| `C-8` count | 15 | 7 | 8 | 0 |
| `C-9` behavior | 339 | 321 | 7 | 11 |
| **Total** | **1,762** | **1,621** | **110** | **31** |

**Unverifiable reasons (`31`):** `U-EXT` `21`: Qt and macOS platform bindings in
`hotkeys.md:79`–`97` (`12`), shell activation commands (`README.md:79`–`80`,
`getting-started.md:22`), the macOS data location (`getting-started.md:98`), the Prometheus
exposition header (`prometheus_monitoring.md:31`), WebSocket protocol behaviour of the transport
library (`websocket.md:127`, `:130`), and two third-party API limits (`examples/README.md:150`,
`:253`). `U-RUNTIME` `9`: three `0.0.0.0` bind statements that depend on the host network
(`doc/mcp_integration.md:153`, `mcp-tools.md:71`, `settings.md:54`), `CallToolResult` error
display (`prometheus_monitoring.md:115`, two claims), reveal and re-mask styling in
`requests.md:89`–`99` (three claims), and the failed-invoke session state in `mcp-client.md:53`.
`U-VAGUE` `1`: `README.md:27` ("operational events stay local"). None sits on a step that a
reader must execute.

**Primary paths verified Accurate:** `make install`, `make run`, `make test`, `make lint`,
`make clean`, `pip install -e ".[dev,otel]"`, Python `3.11+` (`pyproject.toml:11`),
`PYTHONPATH=. python pypost/main.py` (`pypost/main.py:201`), `pypost-daemon` and
`python -m pypost.daemon` (`pyproject.toml` `[project.scripts]`, `pypost/daemon.py:79`), the MCP
Streamable HTTP path `/mcp` (`core/mcp_transport_routes.py:8`), the legacy MCP port `1080`
(`models/settings.py:139`), and metrics `/metrics` plus the observability MCP on port `9080`
(`core/metrics_server.py:165`–`166`, `models/settings.py:152`).

**`doc/prometheus_monitoring.md` (`32` Inaccurate).** `31` claims are metric-catalog drift,
Covered by `PYPOST-1667` (`PYPOST-1617` TD-10, open): the default host `0.0.0.0`
(`:17`; the default is `127.0.0.1`, `models/settings.py:153`); the instrument counts `44`, `38`,
`3`, `3` and the `rg` command that is said to print them (`:35`–`:38`, `:43`; the registry has
`55` counters, `5` gauges, and `7` histograms, `core/metrics_registry.py:122`–`134`); the
`mcp_requests_received_total` method values `list_tools` and `call_tool` (`:91`; the label is
the upstream HTTP method, `core/mcp_server_impl.py:163`, `:168`); the OpenTelemetry statement
(`:126`; `create_otel_metrics_tracker` has no production caller, `core/metrics_otel.py:728`,
`main.py:84`); WebSocket label values that are never emitted (`:135`–`:140`, `:146`: only
`outbound` and the `WsMessageFormat` kinds are emitted, `ui/presenters/websocket_presenter.py:400`,
`:417`, `:458`; two tracked counters have no production caller, `core/metrics_registry.py:832`,
`:837`); the disconnect reason `error` (`:120`; `_release_session` is called only with `user`
and `teardown`, `ui/presenters/mcp_client_presenter.py:190`, `:199`); and the completeness
statement (`:197`; `20` instruments are missing from the inventory). The remaining claim is the
broken anchor `:182`, graded as `F-P2-029`. Because every
drift claim is owned by `PYPOST-1667`, no new finding is raised for them.

### 5.3 Findings

`F-P2-001` (`settings.md` WebSocket table), `F-P2-002` (`settings.md` encryption), `F-P2-003`
(`websocket.md`), `F-P2-004` (`mcp-tools.md`), `F-P2-005` (`interface.md`), `F-P2-006`
(`hotkeys.md`), `F-P2-007` (`templating.md`), `F-P2-038` (`examples/README.md` shortcut,
formerly `F-P3-003`), `F-P2-039` (`mcp-client.md` persistence), `F-P2-040` (`settings.md`
export), `F-P3-001` (`environments.md` label), `F-P3-002` (`doc/mcp_integration.md` label),
`F-P3-054` (`examples/README.md` Jira count), `F-P3-055` (`environments.md` import fields).
`prometheus_monitoring.md`: Covered by `PYPOST-1667` (above) and `F-P2-029`. Cards: section 14.

---

## 6. Developer Documents and Agent Rules (`FR-3`, `AC-4`)

### 6.1 Mechanical reference check (`M-7`)

Per-file table: [`E-3.1`](31-audit-evidence.md#e-31-references-checked-per-file); confirmed list:
[`E-3.2`](31-audit-evidence.md#e-32-confirmed-broken-references).

| Measure | Count |
| --- | ---: |
| Files checked | 175 |
| References found | 15,148 |
| Resolved | 12,066 |
| Raw broken | 1,207 |
| Ambiguous (several candidates) | 283 |
| External (imports, platform APIs) | 1,592 |
| Confirmed broken after `M-7` confirmation | **137** in **39** files (Step 7 correction below) |

Confirmed by kind: `R-1` path `56`, `R-3` class `27`, `R-9` test node `26`, `R-4` function `11`,
`R-8` metric `7`, `R-1x` git-ignored path `6`, `R-2` directory `3`, `R-5` make target `1`. The
`15` confirmed references in `ai-tasks/00-tech-debt-consolidated.md` are historical debt records
(tie rule 4) and are not graded, except its broken link (`F-P2-027`).

**Step 7 correction.** Step 4 confirmed `doc/dev/websocket_stream_inspector.md:242`
(`pypost_ws_stream_match_count`) as a missing `R-8` metric. It is the Qt `objectName`
`WS_STREAM_MATCH_COUNT` (`pypost/ui/widget_ids.py:86`, set at
`pypost/ui/widgets/websocket/stream_view.py:696`), an `R-10` token, so the row was a false
positive (flagged in [50-observability.md](50-observability.md)). It was removed from `E-3.2`
and `F-P2-017`; confirmed references are now `137` in `39` files. The `S-3` raw output and
the Appendix G sources are unchanged.

### 6.2 Narrative verdicts for the priority set (`M-8`, full reading)

Verdicts: **Current** (no confirmed discrepancy), **Minor drift** (only P3), **Drifted** (at least
one P2), **Misleading** (at least one P1 or P0). Each document was read in full; the column
"Checked" counts the statements compared with the code, and
[`E-7`](31-audit-evidence.md#e-7-narrative-verdicts-priority-set-fr-3-m-8) lists every statement
with its oracle and every discrepancy with its line. Sibling-covered discrepancies count toward
the verdict and are marked as covered in `E-7`.

**Hygiene rule.** Markdown lint (`L-*`, findings `F-P3-013`–`F-P3-030`) and anchors that fail only
the repository slugify (`F-P3-006`) are graded in section 10, not here: they never count toward a
narrative verdict, for every document alike. They still appear in the table and in `E-7`, marked
"hygiene". Under this rule `zombie_thread_registry.md` (`24` long lines) and `agent_lifecycle.md`
(one slug-only anchor) are Current.

| Document | Lines | Checked | Example statements checked (oracle) | Verdict | Findings |
| --- | ---: | ---: | --- | --- | --- |
| `doc/dev/README.md` | 233 | 5 | 194 TOC link targets resolve (S-6); TOC coverage vs 176 doc/dev files (S-1/M-14) | Drifted | `F-P2-010`, `F-P3-006` (hygiene) |
| `doc/dev/setup.md` | 442 | 11 | Python 3.11/3.13 matrix (.github/workflows/test.yml:101); 11 direct production deps match requirements.in | Misleading | `F-P1-002`, `F-P2-034`, `F-P3-011`, `F-P3-012`, `F-P3-017` (hygiene), `F-P3-046` |
| `doc/dev/architecture.md` | 210 | 14 | tree entries :13-92 (M-7 refs; 2 confirmed); module counts :9,:16,:67,:72 (git ls-files) | Drifted | `F-P2-011`, `F-P2-035`, `F-P2-028`, `F-P3-005` |
| `doc/dev/presenter_architecture.md` | 299 | 9 | presenter files :85-90 (5 of 6 exist; history_presenter.py does not); EnvPresenter docstring (env_presenter.py:49) | Drifted | `F-P2-012`, `F-P2-030` |
| `doc/dev/testability.md` | 497 | 16 | composition table :21-35 (main.py:85-135); MCP chain and registry readback (main.py:141; main_window.py:60) | Drifted | `F-P2-013` |
| `doc/dev/testing.md` | 2,673 | 12 | every backticked path, test name, make target and PYPOST_* variable mechanically (scan/tscan.py; 36 misses all inside F-P2-015/F-P2-016 or placeholders); CI matrix 3.11/3.13, QT offscreen (test.yml:101-103) | Drifted | `F-P2-015`, `F-P2-016`, `F-P2-026`, `F-P3-006` (hygiene), `F-P3-032`, `F-P3-052` |
| `doc/dev/user_guide.md` | 120 | 5 | layout table links resolve (6); fixed topic set :35-46 vs doc/user/README.md:24-37 (14 entries) | Drifted | `F-P2-026`, `F-P3-049` |
| `AGENTS.md` | 30 | 6 | 8 make targets exist (Makefile:52,56,59,164,212,240,245,248,251); check = lint test verify-ai-tasks (Makefile:251) | Misleading | `F-P1-002`, `F-P3-028` (hygiene) |
| `doc/dev/solid_audit.md` | 238 | 10 | Makefile targets baseline-metrics/check-baseline-metrics (Makefile:274,278); generator symbols FILE_CAPS/MAIN_WINDOW_CLASS_CAP/AUDIT_ERA_LOC/BASELINE_DATE/measure_all/format_markdown and --json/--markdown/--check (scripts/audit_baseline_metrics.py:12-232) | Minor drift | `F-P3-004`, `F-P3-008`, `F-P3-039` |
| `doc/dev/environment_storage_async.md` | 336 | 9 | worker signals (core/qt/environment_storage_worker.py:14-18); gateway signals, single-flight, _pending_load, deep copy, wait_idle 30000 and logs, _WORKER_FINISH_WAIT_MS=100, finish-wait warning (environment_storage_gateway.py:25-277) | Minor drift | `F-P3-040`, `F-P3-006` (hygiene), `F-P3-032` |
| `doc/dev/mcp_integration.md` | 1,218 | 14 | MCPServerManager signals, _wait_until_port_bindable 10.0s/50ms, mcp_port_still_busy (core/qt/mcp_server.py:260-278); transport route constants (mcp_transport_routes.py:8-10) | Drifted | `F-P2-015`, `F-P2-028`, `F-P3-016`, `F-P3-021` (hygiene), `F-P3-051` |
| `doc/dev/sensitive_data_masking_policy.md` | 129 | 13 | RequestFields frozen + aliases (request_fields.py:9-20); SensitiveDataMaskingPolicy ctor/build_history_safe_fields (sensitive_data_masking_policy.py:11-17) | Drifted | `F-P2-037`, `F-P3-035`, `F-P3-036`, `F-P3-032` |
| `doc/dev/mcp_trust_model.md` | 97 | 8 | defaults 127.0.0.1:1080 and 127.0.0.1:9080 (settings.py:139-140,152-153); UI tools absent from MCPServerImpl (no ui_* in mcp_server_impl.py) | Drifted | `F-P2-021` |
| `doc/dev/template_service.md` | 286 | 13 | related modules table :44-49; consumer matrix :59-65 (http_client.py:229; curl_generator; sensitive_data_masking_policy; mcp_secrets_policy parse; mixins.py:23-31) | Minor drift | `F-P3-041`, `F-P3-042` |
| `doc/dev/collection_tree_actions.md` | 285 | 8 | menu actions and order (collection_tree_actions.py:101-124); constructor callbacks :149-161 vs collection_tree_actions.py:40-52 | Minor drift | `F-P3-043` |
| `doc/dev/request_execution.md` | 217 | 13 | single URL render and path-segment rejection (http_client.py:49); SSE handling | Drifted | `F-P2-015`, `F-P3-037`, `F-P3-038` |
| `doc/dev/daemon.md` | 304 | 14 | make run/run-daemon/run-agent-ui-mcp/check-package-data (Makefile:155,158,161,175); [project.scripts] (pyproject.toml:48-50) | Minor drift | `F-P3-031` |
| `doc/dev/websocket_architecture.md` | 129 | 9 | module table :37-50 (24 confirmed refs, E-3.2); state machine names :58-74 vs SessionState (websocket_session_policy.py:15-25) | Drifted | `F-P2-014` |
| `doc/dev/git_library_service.md` | 437 | 12 | model enums and fields (models/git_library.py: GitAuthMode, GitAuthConfig, GitBranchInfo, GitRepoStatus, GitOperationType, GitDiagnosticErrorCode, GitOperationResult); env GIT_TERMINAL_PROMPT/GIT_FLUSH (git_auth.py:48-49) | Drifted | `F-P2-018`, `F-P3-045` |
| `doc/dev/library_manager_ui.md` | 423 | 10 | 10 module paths in the tree :55-71 tracked; status values and order (models/library_manager.py:25-31) | Minor drift | `F-P3-044` |
| `doc/dev/library_manifest_and_overlay.md` | 497 | 8 | model fields and defaults (models/library_manifest.py:22-161); module paths library_manifest/local_overlay_manager/variable_resolver tracked | Drifted | `F-P2-019` |
| `doc/dev/mcp_concurrent_multiserver.md` | 613 | 8 | registry fields _configurations/_managers/_statuses/_reconfiguration_lock RLock (mcp_server_registry.py:136-144); deep copies (:184,:197,:211) | Drifted | `F-P2-030`, `F-P3-048` |
| `doc/dev/mcp_process_isolation.md` | 1,079 | 12 | AppSettings.mcp_execution_mode default thread (models/settings.py:141); restart/resource/heartbeat policy defaults and bounds (settings.py:13-60) | Drifted | `F-P2-028`, `F-P3-032`, `F-P3-050`, `F-P2-034` |
| `doc/dev/zombie_thread_registry.md` | 73 | 10 | module path and singleton (zombie_thread_registry.py:330-338, atexit :322); adaptive_thread_join range #L253-L334 and track_on_timeout default/register (cancellation.py:253,260,330-333) | Current | — |
| `doc/dev/agent_lifecycle.md` | 286 | 11 | AgentAppSession ctor defaults offscreen=True, ready_timeout=30.0, seed_path (pypost/agent/lifecycle.py:71-84); app/window/metrics_port RuntimeError before start (:98-113) | Current | `F-P3-006` (hygiene) |
| `doc/dev/agent_ui_actions_mcp.md` | 513 | 9 | CLI flags and defaults (agent/ui_actions_mcp.py:469-519); SERVER_NAME pypost-agent-ui (:41) vs product pypost-server (mcp_server_impl.py:107) | Minor drift | `F-P3-047`, `F-P3-006` (hygiene) |
| `doc/dev/mcp_proxy.md` | 346 | 10 | forwarded operations (mcp_proxy_server_impl.py:391-435); header resolve/collect/sanitize functions and sensitive names (mcp_proxy_headers.py:17,277-282; sensitive_text_sanitizer.py:26-33) | Drifted | `F-P2-020`, `F-P2-036` |
| `doc/dev/ai_task_artifacts_verification.md` | 194 | 7 | functions is_roadmap_completed/required_files_for_task/missing_required_files/collect_violations/compare_violations (scripts/verify_ai_task_artifacts.py:52-136); STANDARD_FILES/AUDIT_FILES (:21,:30) | Drifted | `F-P2-034`, `F-P2-032`, `F-P2-033`, `F-P3-011`, `F-P3-012` |
| `doc/dev/tech_debt_inventory.md` | 85 | 8 | master file tracked (ai-tasks/00-tech-debt-consolidated.md); scan set 60-review/40-tech-debt/60-tech-debt (scripts/consolidate_tech_debt.py:14,100-101) | Drifted | `F-P2-026`, `F-P3-033`, `F-P3-032` |
| `doc/dev/tech_debt_jira_sync.md` | 106 | 5 | source-of-truth table paths (60-tech-debt.md, consolidated rollup, scripts/untracked_debt_tickets_created.json tracked); audit JSON entry fields key/file/line/parent/summary/story_points (scripts/untracked_debt_tickets_created.json) | Drifted | `F-P2-026`, `F-P3-032` |
| `doc/dev/documentation_audit.md` | 130 | 6 | hub table: 9 dev summaries and 9 full reports exist (ai-tasks/PYPOST-684..691, PYPOST-40); Related Audits footer links | Minor drift | `F-P3-007`, `F-P3-034` |

Totals: Current `2`, Minor drift `8`, Drifted `19`, Misleading `2`. `zombie_thread_registry.md`
covers `adaptive_thread_join` and the reaper (`:5`–`:17`), so `http_transport_abort.md` was not
added to the set.

### 6.3 Agent rules (`AGENTS.md`)

Every `make` target in `AGENTS.md:21`–`30` exists (`make help`; `Makefile:251`
`check: lint test verify-ai-tasks`). The file requires Jira MCP tools for issue tracking and
worklogging (`:11`–`:13`) and Make-only operations (`:15`–`:17`). No tracked document explains how
to configure the Jira MCP server for an agent, and `td-log`, which wraps every `make` run in the
workflow, is mentioned nowhere in the repository (`F-P1-002`). `doc/dev/setup.md:426` and
`ai_task_artifacts_verification.md:100`, `:170` tell readers to run
`python scripts/verify_ai_task_artifacts.py --update-baseline` directly, which contradicts the
Make-only rule (`F-P3-012`).

---

## 7. Freshness (`FR-4`, `AC-5`)

### 7.1 Stale content (summary)

| Cause (`M-9`) | Commit | Date | Instances | Finding |
| --- | --- | --- | ---: | --- |
| `pypost/core/{metrics,worker,state_manager,environment_storage_gateway}.py` moved to `pypost/core/qt/` | `34b60ecb` (`PYPOST-693`) | 2026-07-14 | 13 in 11 files | `F-P2-015` |
| `tests/test_makefile.py` deleted | `067e4207` | 2026-08-31 | 6 in 3 guides (plus 3 in the ledger) | `F-P2-016` |
| `tests/test_makefile_lifecycle.py` and `test_makefile_targets.py` split | `64a5ee8b` | 2026-10-06 | 6 in 3 guides | `F-P2-016` |
| `tests/test_websocket_*.py` and `tests/fixtures/websocket_server.py` never existed | written with `92b17a63` (`PYPOST-1138`) | 2026-08-23 | 11 in `testing.md` | `F-P2-016` |
| `websocket_architecture.md` module map, classes, and metrics never matched the code | `92b17a63`, unchanged since | 2026-08-23 | 24 | `F-P2-014` |
| Removed or renamed classes and private helpers (for example `RequestService._execute_mcp` removed by `6f0b83d3` on 2026-08-26; `VariableAware` removed by `c6fe19e3` on 2026-10-15) | various | — | 34 in 16 files | `F-P2-011`, `F-P2-012`, `F-P2-013`, `F-P2-017` |
| `architecture.md:9` "As of 2026-06-12 (141 Python modules)", `:16` core `68`, `:67` models `6`, `:72` ui `65` | — | — | now `333`, `158`, `12`, `154` | `F-P2-011` |
| Stale figures presented as current (`S-4`, `E-9`) | — | — | 4 lines | `F-P3-053` (`architecture_audit.md:85`; `mcp_client_draft_tab.md:842`; `websocket_draft_tab.md:349`) |
| Logger inventory `logging.md:65` (`~330` calls in `47` modules, now `1,383` in `175`) | — | 2026-07-14 | 1 | Covered by `PYPOST-1668` (open) |
| `static_type_checking.md:21`, `:25` "180 known errors", `:421` "180 known diagnostics" (baseline and `make typecheck` report `175`, `mypy-baseline.json` `error_count`) | `PYPOST-1255` ratchet, later fixes | — | 3 | Covered by `PYPOST-1657` (open) |

Clearly historical content was not graded: `template_service.md:6`, `:230`–`:231`, `:249` and
`architecture.md:156` (`TemplateEngine` described as removed), `setup.md:420` ("As of the
PYPOST-690 documentation audit"), `static_type_checking.md:363`–`:390` (labelled "the original
July 2026 snapshot"), and the debt ledger.

### 7.2 Subsystem-change dating (`M-11`)

`scan/m11.py` dated all `196` freshness documents (the inventory minus `doc/dev/tech-debt/`).
Subsystem paths are the top-5 code targets of each document's `R-1`/`R-2` references plus every
code target in its first section. A major change is a commit after the document's last-change
commit (`<last>..HEAD`, so commits on or before it are excluded) that touches those paths and
adds or deletes a module, changes at least `200` lines in them, or is a `feat`/`feature` commit
with a Jira key. Result: `140` documents have code paths, `56` have none (indexes, process and
user pages), and `74` have at least one major change. The full list with both dates and the paths
is [`E-8`](31-audit-evidence.md#e-8-subsystem-change-dating-all-196-freshness-documents-fr-4-m-11).
Priority-set guides with a major change:

| Guide | Last change | Major commits | First | Last |
| --- | --- | ---: | --- | --- |
| `websocket_architecture.md` | 2026-08-23 | 104 | `3af864f5` 2026-08-25 | `47c9f4ab` 2026-12-06 |
| `architecture.md` | 2026-08-23 | 77 | `3af864f5` 2026-08-25 | `d7f0f5c3` 2026-12-06 |
| `testability.md` | 2026-09-03 | 10 | `ea210d03` 2026-09-04 | `d7f0f5c3` 2026-12-06 |
| `setup.md` | 2026-11-09 | 6 | `cc61488e` 2026-11-09 | `d7f0f5c3` 2026-12-06 |
| `solid_audit.md` | 2026-10-13 | 4 | `ee4fb16d` 2026-10-16 | `fb659017` 2026-12-04 |
| `template_service.md` | 2026-10-07 | 3 | `7f6afd98` 2026-10-14 | `d7f0f5c3` 2026-12-06 |
| `agent_ui_actions_mcp.md` | 2026-09-03 | 2 | `7f6afd98` 2026-10-14 | `d7f0f5c3` 2026-12-06 |
| `collection_tree_actions.md` | 2026-08-29 | 1 | `6fcdf790` 2026-09-06 | `6fcdf790` 2026-09-06 |
| `daemon.md` | 2026-10-14 | 1 | `d7f0f5c3` 2026-12-06 | `d7f0f5c3` 2026-12-06 |
| `mcp_integration.md` | 2026-12-04 | 1 | `d7f0f5c3` 2026-12-06 | `d7f0f5c3` 2026-12-06 |
| `presenter_architecture.md` | 2026-11-05 | 1 | `2cbd82ed` 2026-11-05 | `2cbd82ed` 2026-11-05 |

The listing is not itself a finding. It shows where confirmed staleness concentrates:
`websocket_architecture.md` (`104` major commits) and `architecture.md` (`77`) carry the largest
confirmed drift (`F-P2-014`, `F-P2-011`); `testability.md` (`10`) carries `F-P2-013`. Outside the
priority set, the largest counts are `static_type_checking.md` (`51`), `copy_curl.md` (`40`),
`websocket_session_engine.md` (`38`), and `variable_validation.md` (`29`); in those files the
mechanical checks confirmed only the references and counts already graded (`F-P2-015`,
`F-P2-017`, `F-P2-030`, and the `PYPOST-1657` count).

### 7.3 Count, as-of, and gate claims (`M-10`, `M-12`)

All `283` `S-4` flags were judged one by one
([`E-9`](31-audit-evidence.md#e-9-count-as-of-and-gate-flags-fr-4-m-10-m-12)):

| Kind | Flags | Accurate | Inaccurate | Historical (label or ledger) | Not a current-state figure | Unverifiable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Count | 120 | 45 | 13 | 14 | 47 | 1 |
| As-of | 28 | 6 | 2 | 2 | 13 | 5 |
| Gate | 135 | 119 | 4 | 10 | 2 | 0 |
| **Total** | **283** | **170** | **19** | **26** | **62** | **6** |

"Not a current-state figure" covers figures that describe a change, an example, or a threshold
rather than the current size of something (for example "reduced from 412 to 175"). The `13`
Inaccurate counts are graded in `F-P2-011` (`architecture.md:9`), `F-P2-016` (`testing.md:1615`,
`:1616`), `F-P2-033` and `F-P3-011` (`ai_task_artifacts_verification.md:56`, `:57`), `F-P3-034`
(`documentation_audit.md`, `4` lines), and `F-P3-053` (`3` lines), or Covered by `PYPOST-1668`
(`logging.md:65`). The `2` Inaccurate as-of lines are `logging.md:65` (Covered) and
`websocket_draft_tab.md:349` (`F-P3-053`). Found by reading rather than flagged:
`static_type_checking.md:21` and `:25` ("180 known errors"; `mypy-baseline.json` `error_count`
and `make typecheck` report `175`), Covered by `PYPOST-1657`.

**Gate claims.** CI runs `flake8 --jobs=1 pypost/`, `scripts/lint_user_docs.py`, and
`scripts/check_user_docs_links.py` (`.github/workflows/test.yml:132`–`136`), raw pytest
(`:140`), `make test-gui-batch`, and two log audits. It does not run `make check`,
`make verify-ai-tasks`, `lint-tests`, or `typecheck`. Every named `make` target exists. The `4`
Inaccurate gate claims all say that CI runs a check it does not run (`F-P2-034`):

- `doc/dev/setup.md:424` ("**CI enforcement (PYPOST-816):** `make verify-ai-tasks` … scans
  completed task folders and fails");
- `ai_task_artifacts_verification.md:5` ("acts as an automated quality gate in the CI");
- `static_type_checking.md:416` and `mcp_process_isolation.md:952` ("CI runs `make check`"); `:416`
  is Covered by `PYPOST-1657` (`PYPOST-1616` TD-12), so `F-P2-034` only coordinates on it.

CI parity for `lint-tests` and `typecheck` is already owned by `PYPOST-1635` (`PYPOST-1616`); no
documentation claim that CI runs them was found.

---

## 8. Completeness and Onboarding (`FR-5`, `AC-6`)

### 8.1 Feature catalog and User Guide coverage (`M-13`)

| Feature (code evidence) | Major | User Guide coverage | Finding |
| --- | --- | --- | --- |
| HTTP request tab, Send, Actions (`ui/widgets/request_editor*`) | Yes (tab type) | Full (`requests.md`) | — |
| Collections tree, import and export | Yes | Full (`collections.md`) | — |
| Environments dialog (`ui/dialogs/env_dialog.py`) | Yes (dialog) | Full (`environments.md`) | `F-P3-001` |
| WebSocket tab (`ui/widgets/websocket/`) | Yes (tab type) | Full, partly inaccurate (`websocket.md`) | `F-P2-003` |
| MCP Client tab (`McpClientTab`) | Yes (tab type) | Full (`mcp-client.md`) | — |
| MCP Servers dialog, MCP Tools overview, activity (`ui/dialogs/mcp_servers_dialog.py`) | Yes (dialog) | Full (`mcp-tools.md`, `doc/mcp_integration.md`) | `F-P2-004` |
| Built-in MCP collections | Yes | Full (`builtin-mcp.md`), but not in the User Guide index | `F-P2-009` |
| History panel and cURL copy | Yes | Full (`history-and-curl.md`) | — |
| Post-request scripts | Yes | Full (`scripts.md`) | — |
| Templating and functions (`core/function_registry.py`) | Yes | Full, allow-list incomplete (`templating.md`) | `F-P2-007` |
| Settings dialog, `5` tabs (`ui/dialogs/settings_dialog.py:174`–`184`) | Yes (settings sections) | Full; WebSocket and encryption parts inaccurate (`settings.md`) | `F-P2-001`, `F-P2-002` |
| Help → Hotkeys, About (`ui/main_window.py`) | Yes (menu) | Full (`hotkeys.md`) | `F-P2-006` |
| **File → Library Manager..., Libraries button, Git-backed libraries** (`ui/main_window.py:226`–`227`, `ui/dialogs/library_dialogs.py`, `core/git_library_service.py`) | Yes (menu and dialog) | **None** (one mention at `builtin-mcp.md:61`–`62`; `examples/README.md:7` names a shortcut that does not exist) | `F-P1-001`, `F-P2-038` |
| Headless daemon `pypost-daemon` (`pypost/daemon.py`) | Yes (entry point) | Partial (`getting-started.md:56`–`57`, a pointer to `doc/dev/daemon.md`) | `F-P2-008` |
| Agent UI sidecar `pypost-agent-ui-mcp` | Developer tool (agent E2E) | Developer guide only (`agent_ui_actions_mcp.md`) | not graded (contributor audience) |
| MCP process execution mode (`mcp_execution_mode`, `models/settings.py:141`, no UI control) | No (settings file only) | Developer guides only | not graded |

### 8.2 Subsystem guide coverage (`M-14`)

Every subsystem in the `M-14` vocabulary has at least one `doc/dev/` guide: `mcp`, `git` and
`library` (`git_library_service.md`, `library_manifest_and_overlay.md`, `library_manager_ui.md`,
`examples_library_format.md`), `daemon` (`daemon.md`), `websocket` (`17` guides), `agent` (`14`),
`metrics` (`prometheus_monitoring.md`, `metric_rename_migration.md`), `template`, `collection`,
`environment`, `history` (`request_execution.md`), `cancellation` and `zombie`
(`zombie_thread_registry.md`), `encryption` (`environment_encryption_at_rest.md`,
`encryption_key_migration.md`), and `settings` (`settings_dialog.md`). The gaps are index gaps,
not missing guides: `21` guides are absent from the table of contents (`F-P2-010`). There is no
OpenTelemetry guide; the backend appears only in `architecture.md:53` and
`dependencies_audit.md` (part of `F-P1-010`).

### 8.3 Onboarding trace (`M-15`)

| Hop | Link chain | Commands and links | External dependencies | State | Finding |
| --- | --- | --- | --- | --- | --- |
| `O-1` install | `README.md` → Installation | `make install`, `pip install -e ".[dev,otel]"` exist | none | OK | — |
| `O-2` run GUI and daemon | `README.md`, `getting-started.md:50`–`57` | `make run`, `make run-daemon`, `pypost-daemon` exist | none | OK | `F-P2-008` (depth only) |
| `O-3` run tests | `README.md` → `make test` | exists (exit `2` from known failures, section 3.3) | none | OK | — |
| `O-4` quality gates | `README.md`, `AGENTS.md:21`–`30` | `make lint`, `make check` exist | none | OK | — |
| `O-5` developer hub | `README.md:52`, `:106` → `doc/dev/README.md` | resolves | none | OK | `F-P2-010` (TOC gap) |
| `O-6` architecture | `doc/dev/README.md` → `architecture.md`, `presenter_architecture.md`, `testability.md` | resolve; content drifted | none | OK (content Drifted) | `F-P2-011`–`F-P2-013` |
| `O-7` ADR index | `doc/dev/README.md:18` → `doc/adr/README.md` | resolves; not linked from `architecture.md` | none | OK | `F-P3-005` |
| `O-8` task workflow | `doc/dev/setup.md:370`–`427`, `AGENTS.md` | `setup.md:372` → `.cursor/templates/top-to-bottom/roadmap.md` is git-ignored (`.gitignore:48`) | `.cursor/`, `.claude/skills` (home directory), `td-log`, Jira MCP | **Broken** | `F-P1-002` |
| `O-9` testing rules | `doc/dev/testing.md:8` → `.cursor/lsr/do-testing.md` | git-ignored | `.cursor/` | External-dependent | `F-P2-026` |

---

## 9. ADR Coverage (`FR-6`, `AC-7`)

### 9.1 Existing rows (`M-17`)

| Row | Decision | Status | Links | Linked guide verdict | Later changes (`M-16`, after 2026-07-14) | `PYPOST-1613` conformance | Row state | Finding |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ADR-001` | Presenter-based UI decomposition | Accepted | resolve | `solid_audit.md` Minor drift | presenters added (`McpClientPresenter`, `WebSocketPresenter`, library presenter): extensions | — | Current | — |
| `ADR-002` | Composition root and DI in `main.py` | Accepted | resolve | `testability.md` Drifted | daemon composition root (`PYPOST-1046`); `MainWindow(mcp_registry=...)` (`PYPOST-1044`, `PYPOST-1085`) | — | Needs update | `F-P2-022` |
| `ADR-003` | Async encrypted environment storage | Accepted | resolve | `environment_storage_async.md` Minor drift | none found | — | Current | — |
| `ADR-004` | MCP server threading and lifecycle | Accepted | resolve | dev `mcp_integration.md` Drifted (full read) | multi-server registry (`PYPOST-1044`); process execution mode (`PYPOST-1438`, `1439`) | Drifted (`core/qt` leak, `PYPOST-1613` `F-P1-001`) | Needs update | `F-P2-023` |
| `ADR-005` | MetricsManager injection and Prometheus facade | Accepted | resolve | `testing.md` Drifted | OpenTelemetry tracker (`PYPOST-579`, `787`); `resolve_metrics()` | Mostly Conforming (regression, `PYPOST-1613` `F-P2-003`) | Needs update | `F-P1-010` (the missing backend record; the amendment is part of its remediation) |
| `ADR-006` | Sensitive data masking | Accepted | resolve | `sensitive_data_masking_policy.md` Drifted (full read) | None after the record. Pre-existing drift: `bda19ecc` (2026-06-11, `PYPOST-63`, before the ADR was written) already redacts transport-resolved values by value and skips the header heuristic when hidden keys exist (`core/sensitive_data_masking_policy.py:71`–`79`); the record does not mention it | Partly conforming: holds for history and logs; the secondary-path gap is `PYPOST-1614` `F-P1-005` (`PYPOST-1632`, code only) | Needs update (guide refresh only, D-9) | `F-P2-037`, `F-P3-035`, `F-P3-036` (guide) |
| `ADR-007` | MCP inbound trust model | Accepted | resolve | `mcp_trust_model.md` Drifted | upstream MCP proxy (`PYPOST-1092`); standalone execution (`PYPOST-1410`) | Conforming on `MCPServerImpl`; proxy gap (`PYPOST-1614` `F-P1-006`) | Needs update | `F-P2-025` |
| `ADR-008` | TemplateService central substitution | Accepted | resolve (no Jira link) | `template_service.md` Minor drift (full read) | catalog grew to `8` functions (`core/function_registry.py:57`–`66`); HTTP rendering moved to `HTTPClient._render_request_field` (`core/http_client.py:103`–`172`); WebSocket and MCP Client presenters call `render_string` (`ui/presenters/websocket_presenter.py:235`, `mcp_client_presenter.py:128`): extensions | Conforming: every substitution path uses `TemplateService` | Current | `F-P3-005` (metadata); guide `F-P3-041`, `F-P3-042` |
| `ADR-009` | Collection tree presenter and actions split | Accepted | resolve (no Jira link) | `collection_tree_actions.md` Minor drift (full read) | `01a84600` (2026-08-27, `PYPOST-1172`) added MCP Client rows and callbacks to `CollectionTreeActions` (`collection_tree_actions.py:52`–`56`, `:111`–`160`): extension | Conforming | Current | `F-P3-005` (metadata); guide `F-P3-043` |
| `ADR-010` | Request execution and HTTP client layering | Accepted | resolve (no Jira link) | `request_execution.md` Drifted (`:199` stale path) | none at decision level | — | Needs update (guide refresh only, D-9) | `F-P2-015` |

### 9.2 Major changes and the ADR-required rule (`M-16`)

| Change | Jira keys (first commit) | Criteria | Canonical guide | Row | Finding |
| --- | --- | --- | --- | --- | --- |
| Headless daemon and dual runtime distribution | `PYPOST-1046` (`80d5c04c`, 2026-08-21), `PYPOST-1269` (`7f6afd98`, 2026-10-14) | `A-1` | `daemon.md` | **missing** | `F-P1-003` (`DI-1`) |
| Agent UI sidecar, in-process lifecycle, attach IPC | `PYPOST-952` (`0b6a3cae`, 2026-08-01), `PYPOST-1206`, `1207` | `A-1`, `A-4` | `agent_ui_actions_mcp.md`, `agent_lifecycle.md` | **missing** | `F-P1-004` (`DI-2`) |
| Git collection libraries (`git` subprocess, manifest, local overlay secrets) | `PYPOST-1222` (`26202ebe`, 2026-08-28), `1223`, `1225`, `1278`–`1280`, `1409`, `1424` | `A-3`, `A-4` | `git_library_service.md`, `library_manifest_and_overlay.md`, `library_manager_ui.md` | **missing** | `F-P1-005` (`DI-3`) |
| WebSocket client, session engine, stream, MCP probe | `PYPOST-1127` (`6413a278`, 2026-08-22)–`1138` | `A-2`, `A-4` | `websocket_session_engine.md` (`websocket_architecture.md` is stale) | **missing** | `F-P1-006` (`DI-4`) |
| Process-isolated MCP workers and supervisor | `PYPOST-1438` (`88a12bae`, 2026-10-17), `1439` (`495b460b`, 2026-11-05), `1466`, `1468`, `1469` | `A-1`, `A-2`, `A-4` | `mcp_process_isolation.md`, `mcp_process_supervisor_evaluation.md` | **missing** | `F-P1-007` (`DI-5`) |
| Standalone MCP execution without a workspace environment | `PYPOST-1410` (`567f62a1`, 2026-10-15) | `A-1` (endpoint runtime mode), `A-4` (credential source) | `collection_scoped_variables.md` (standalone section) | **missing** | `F-P1-008` |
| Cancellation tokens, adaptive joins, zombie thread registry | `PYPOST-1437` (`90dbc9bc`, 2026-10-17), `PYPOST-1523` (`d7f0f5c3`, 2026-12-06) | `A-2`, `A-5` | `zombie_thread_registry.md` | **missing** | `F-P1-009` |
| OpenTelemetry metrics backend (optional extra) | `PYPOST-579` (`76ceaf7a`, 2026-06-12), `PYPOST-787` (`3bb6daad`, 2026-07-14) | `A-3` | none (only `architecture.md:53`) | **missing** | `F-P1-010` |
| `core/qt` Qt-integration layer and layer rules | `PYPOST-693` (`34b60ecb`, 2026-07-14) | `A-5` | `architecture.md:94`–`98`, `testability.md` (Qt integration layer) | **missing** | `F-P1-011` |
| Environment encryption at rest, key-source chain, envelope v2 | `PYPOST-447` (`7c314cc5`, 2026-05-14), `483`, `533`, `541`, `1019` | `A-3` (keyring), `A-4` (secret format) | `environment_encryption_at_rest.md`, `encryption_key_migration.md` | **missing** | `F-P1-012` |
| Multi-server MCP registry | `PYPOST-1044` (`31bff0ce`, 2026-08-03) | `A-5`, `A-6` | `mcp_server_registry.md`, `mcp_concurrent_multiserver.md` | extends `ADR-004` | `F-P2-023` |
| Upstream MCP proxy | `PYPOST-1092` (`d75b3d34`, 2026-08-19) | `A-4`, `A-6` | `mcp_proxy.md` | extends `ADR-007` (served on the same inbound endpoint) | `F-P2-025` |
| Outbound MCP client (MCP-as-HTTP, MCP Client tab) | — | none: request execution through the existing `RequestService` layering (`ADR-010`) | `mcp_client_draft_tab.md` | — | — |
| Built-in collections and examples library | `PYPOST-1356` | none: content inside the library decision | `predefined_collection_library.md` | — | — |

### 9.3 Index-format checks

| Check | Definition | Result |
| --- | --- | --- |
| 1 Rationale | A current guide states context, alternatives, and consequences | Passes for `1` of `20` entries (process isolation: `mcp_process_supervisor_evaluation.md` §2 comparison and §3 trade-off matrix). Partial for `ADR-008` (`template_service.md:123`, "Why no DI container"). Fails for `18` (`90%`) |
| 2 Lifecycle | The index records status changes, dates, and supersession | Fails: the columns are `ID`, `Decision`, `Status`, `Primary references` only (`doc/adr/README.md:10`) |
| 3 Currency | No linked guide is Drifted or Misleading | Fails for `6` of `10` linked guides (`testability`, dev `mcp_integration`, `testing`, `sensitive_data_masking_policy`, `mcp_trust_model`, `request_execution`; all read in full) |

### 9.4 Decision

Rule order 1 applies because check 1 fails for more than half of the rows and changes: **full ADR
records for every row**. Each decision gets one Markdown record under `doc/adr/` with context,
alternatives, decision, consequences, status, date, and supersession, and the index becomes a
table of those records with lifecycle columns. Each Drifted linked guide also gets a refresh item
(owned by `TD-8`, `TD-9`, and `TD-10`). The process-isolation evaluation can be converted almost
as is. Remediation: `TD-1`, `TD-2`.

---

## 10. Markdown Lint, Links, and Gates (`FR-7`, `AC-8`)

### 10.1 Rule set

Base rules, as implemented in `scripts/lint_user_docs.py` (verbatim copy in `s5_lint.py`): `L-1`
line longer than `100` characters outside gate fences (table rows are not exempt), `L-2` trailing
whitespace, `L-3` no space after ATX `#`, `L-4` Setext heading, `L-5` bullet other than `-`. Extra
rules (Step 2): `X-1` heading level skip, `X-2` not exactly one first-line `h1`, `X-3` no blank
line around a heading, `X-4` no blank line around a fence (`X-4/list` = the subtotal inside list
items), `X-5` no blank line around a table, `X-6` fence without a language, `X-7` not UTF-8,
`X-8` not LF, `X-9` empty link text, `X-10` empty image alt text, `X-11` tab character, `X-12`
unclosed fence.

### 10.2 Totals per rule and area

Per-file table: [`E-4`](31-audit-evidence.md#e-4-markdown-lint-per-file-and-rule-fr-7-ac-8).
`153` of `204` files have at least one violation; `51` have none. Rules `L-3`, `L-4`, `X-2`, and
`X-7`–`X-12` have `0` hits everywhere.

| Area | `L-1` | `L-2` | `L-5` | `X-1` | `X-3` | `X-4` (list) | `X-5` | `X-6` | Finding IDs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `doc/user/` + `doc/README.md` (gated) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | — |
| `doc/dev/` | 3,266 (131 files) | 61 (13) | 89 (3) | 1 (1) | 175 (20) | 28 (11) + 137 (21) | 3 (3) | 28 (20) | `F-P3-014`–`F-P3-021` |
| `doc/dev/tech-debt/` | 12 (4) | 0 | 0 | 0 | 10 (3) | 0 | 0 | 0 | `F-P3-022`, `F-P3-023` |
| `doc/adr/` | 10 (1) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `F-P3-013` |
| Operator | 43 (2) | 1 (1) | 0 | 0 | 0 | 0 | 0 | 2 (1) | `F-P3-024`–`F-P3-026` |
| Other | 970 (3) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | `F-P3-027` |
| Root (`AGENTS.md`, `README.md`) | 4 (1) | 0 | 21 (1) | 0 | 0 | 1 (1) + 4 (1) | 0 | 0 | `F-P3-028`–`F-P3-030` |
| **Total** | **4,305** | **62** | **110** | **1** | **185** | **29 + 141** | **3** | **30** | |

Of the `4,305` long lines, `125` are table rows and `16` are lines holding only a link.

### 10.3 Links and anchors

Lists: [`E-5`](31-audit-evidence.md#e-5-links-and-anchors-fr-7-ac-8).

| Class | Count | Broken | Notes |
| --- | ---: | ---: | --- |
| External (`http`, `https`, `mailto`) | 1,869 | not fetched | — |
| Relative file links | 1,765 | 18 in 9 files | `14` git-ignored targets (`13` in `F-P2-026`, `setup.md:372` in `F-P1-002`), `3` wrong relative depth (`F-P2-027`), `1` missing file (`testing.md:2673`, `F-P2-015`) |
| Absolute `file://` links | 418 in 20 files (366 lines) | `414` targets tracked, `2` untracked (`presenter_architecture.md:88`, `websocket_mcp_probe_tool.md:563`) | `F-P2-030` |
| Root-absolute (`/path`) | 0 | — | — |
| Same-file anchors | 88 | 0 broken; 6 slug disagreements | — |
| Anchors in relative links | 117 | 6 broken (`F-P2-028`, `F-P2-029`); 21 slug disagreements | `F-P3-006` covers all `27` slug disagreements |
| Line anchors (`#L10`) | 5 | not checked | `zombie_thread_registry.md` |

**Why `18`, not the `21` of the first round.** The first-round link count included three links
in `tech-debt-diff.md` (`:25`, `:35`, `:56`) that sit inside code spans; `M-4` excludes code
spans, so they are not links (the `.claude/` path at `tech-debt-diff.md:13` is counted as a
code-span reference in `F-P2-026`). Of the `18`, only one is outside `doc/`:
`ai-tasks/00-tech-debt-consolidated.md:1573` (`F-P2-027`, wrong depth).

Broken anchors: `architecture.md:125` → `architecture_audit.md#executive-summary`;
`jira_mcp_path_freshness.md:102`, `:104`; `doc/dev/mcp_integration.md:853` →
`request_execution.md#history-recording-by-entry-point`; `mcp_process_isolation.md:1079` →
`mcp_concurrent_multiserver.md#cancellation`; `doc/prometheus_monitoring.md:182` →
`mcp_integration.md#connect-agent` (operator area).

`file://` links per file: `collection_scoped_variables` `113`,
`websocket_environments_templating_and_masking` `48`, `websocket_message_stream` `46`,
`websocket_mcp_probe_tool` `39`, `background_folding_scanner` `24`,
`folding_stress_and_edge_cases` `22`, `response_mask_worker` `17`, `websocket_test_harness` `16`,
`collection_integration_harness` `14`, `presenter_architecture` `11`,
`mcp_concurrent_multiserver` `10`, `websocket_session_engine` `10`, `environment_mcp_signals` `8`,
`mcp_standalone_wire_ipc_stress` `7`, `websocket_settings_session_ceiling_and_metrics` `7`,
`websocket_tls_security` `7`, `collection_variable_guidance` `6`,
`workspace_environment_variable_import` `5`, `parallel_test_runner` `4`,
`static_type_checking` `4`. All point at `file:///home/src/...`.

### 10.4 Gate coverage matrix (`M-20`)

| Area | `make lint` format | `make lint` links | `make lint-docs` | `make check-docs-links` | CI format / links |
| --- | --- | --- | --- | --- | --- |
| `doc/user/` | Yes | Yes | Yes | Yes | Yes / Yes |
| `doc/README.md` | Yes | Yes | Yes | Yes | Yes / Yes |
| `README.md` | No | Yes | links only | Yes | No / Yes |
| `examples/README.md` | No | Yes | links only | Yes | No / Yes |
| `doc/dev/` (169) | No | No | No | No | No / No |
| `doc/dev/tech-debt/` (8) | No | No | No | No | No / No |
| `doc/adr/` (1) | No | No | No | No | No / No |
| Operator documents (2) | No | No | No | No | No / No |
| `AGENTS.md` | No | No | No | No | No / No |
| Other (4) | No | No | No | No | No / No |

Sources: `Makefile:227`–`232`, `:242`–`243`; `scripts/lint_user_docs.py:19`–`21`;
`scripts/check_user_docs_links.py:17`–`22`; `.github/workflows/test.yml:132`–`136`. Every broken
link and anchor in 10.3 sits in an ungated file (`F-P2-031`). The help text of
`check_user_docs_links.py:107` omits `examples/README.md`, which the default list includes (a
script detail, not graded).

---

## 11. AI Task Artifact Drift (`FR-8`, `AC-9`)

### 11.1 Verifier result

`make verify-ai-tasks` exit `0`: `560` completed tasks; grandfathered gaps `PYPOST-88` and
`PYPOST-89` (`60-tech-debt.md`), equal to `ai-tasks-artifacts-baseline.json`. `SC-7` confirms the
scanner replica reaches the same `560`.

### 11.2 Roadmap shapes (`M-21`)

Table and folder lists: [`E-6`](31-audit-evidence.md#e-6-ai-task-roadmap-shapes-fr-8-ac-9).

| Shape (first match) | Folders | Open | Closed-unrecognized | Indeterminate |
| --- | ---: | ---: | ---: | ---: |
| 1 No roadmap | 10 | — | — | 10 |
| 2 Complete (verifier) | 560 | — | — | — |
| 3 Collapsed open | 0 | — | — | — |
| 4 No step lines | 60 | — | — | 60 |
| 5 Nonstandard syntax | 76 | 6 | 4 | 66 |
| 6 Seven-step | 566 | — | 566 | — |
| 7 Partial | 13 | 10 | 3 | — |
| 8 Missing step line(s) / Other | 31 | — | 1 | 30 |
| **Total** | **1,316** (`1,315` tracked; `PYPOST-1619` untracked) | **16** | **574** | **166** |

**Hidden violations:** if the verifier recognized the `574` Closed-unrecognized folders, `159`
would report missing artifacts: `149` lack `20-architecture.md`, `40-code-cleanup.md`, and
`50-observability.md`; `5` lack `60-tech-debt.md`; `2` lack `40` and `50`; `2` lack `10`, `20`,
`40`, and `50`; `1` lacks `40`, `50`, and `60` (`F-P2-032`). Most are seven-step-era folders
written before the six-file rule; the verifier neither checks them nor grandfathers them
explicitly.

**Audit-file rule:** `CODE_AUDIT_TASKS` is `PYPOST-684`–`689` only
(`scripts/verify_ai_task_artifacts.py:40`). Those six are seven-step folders, so the rule never
fires. The audits `PYPOST-690`, `691` (seven-step) and `PYPOST-1613`–`1618` (complete, each with a
`30-audit-report.md`) are not covered (`F-P2-033`).

### 11.3 Documented versus real conventions (`M-22`)

| Document claim | Real behavior | Finding |
| --- | --- | --- |
| `ai_task_artifacts_verification.md:5`, `setup.md:424`: the verifier is enforced in CI | CI does not run it (`.github/workflows/test.yml:132`–`136`); only `make check` (`Makefile:251`) | `F-P2-034` |
| `ai_task_artifacts_verification.md:8`–`9`, `:46`–`47`: completion = steps 1–8 `[x]` or collapsed `STEP 1–8` | Matches the code (`verify_ai_task_artifacts.py:42`–`69`) | — |
| `ai_task_artifacts_verification.md:56`–`57`: six standard files; audit tasks `684`–`689` add `30-audit-report.md` | Matches the code; the rule does not reach later audits | `F-P2-033` |
| `ai_task_artifacts_verification.md:61`, `setup.md:387`–`389`: `70-dev-docs.md` is retired | `PYPOST-1613`–`PYPOST-1618` all carry a `70-dev-docs.md` | `F-P3-011` |
| `setup.md:426`, `ai_task_artifacts_verification.md:100`, `:170`: refresh the baseline with `python scripts/...` | `AGENTS.md:15`–`17` requires Make-only operations; no Make target wraps `--update-baseline` | `F-P3-012` |
| `setup.md:420`: "As of the PYPOST-690 documentation audit (2026-06-12): 590 of 595 folders" | Historical statement; now `1,305` of `1,315` tracked folders have a roadmap | not graded |

---

## 12. `PYPOST-690` Delta (`FR-9`, `AC-10`)

### 12.1 Growth table

| Growth row | `PYPOST-690` baseline | Step 2 value | Step 4 value |
| --- | --- | --- | --- |
| `FR-1` area `doc/user/` | not measured as an area | `16` | `16` |
| `FR-1` area operator documents | not measured as an area | `2` | `2` |
| `FR-1` area root | not measured | `3` | `3` |
| `FR-1` area `doc/dev/` (excluding `tech-debt/`) | `60` Markdown files excluding `README.md` (the `55` files at `8cb04bd1` plus `tech-debt` summaries listed separately) | `169` (`168` excluding `README.md`) | `169` (`168`) |
| `FR-1` area `doc/dev/tech-debt/` | `8` | `8` | `8` |
| `FR-1` area `doc/adr/` | `0` | `1` | `1` |
| `FR-1` area other | not measured | `5` | `5` |
| Total inventory | not measured | `204` | `204` |
| User documentation files | `3` | `19` | `19` (`16` + `doc/README.md` + `2` operator) |
| `doc/dev/` guides missing from the TOC | `30` of `60` | `21` of `176` (Step 2 count) | `21` of `168` |
| Python modules in `pypost/` | `141` | `333` | `333` |
| `ai-tasks/` folders | `595` | `1,316` on disk | `1,315` tracked |
| Folders with `00-roadmap.md` | `590` | — | `1,305` |
| Folders with `60-tech-debt.md` | `519` | — | `1,221` |
| Folders with ≤ `2` Markdown files | `95` | — | `114` |
| Guides added since `2026-07-14` | — | — | `113` (`S-8`) |
| Modules added since `2026-07-14` | — | — | `185` (`S-8`) |

### 12.2 Scorecard

Jira status was recorded in Step 7 (ledger rows `J-15`–`J-26`: all twelve keys Done) and never
decides the state.

| Follow-up | Jira | Finding | `PYPOST-690` level | Jira status | Landed fix | Delta state | Current evidence | Residual finding |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `R-P1-001` TOC | `PYPOST-765` | `D-001` | P1 | Done | `8cb04bd1` 2026-07-14 (`doc/dev/README.md` +68) | Partially resolved | At `8cb04bd1` all `55` guides were listed; none of them is unlisted or deleted now. `21` of `168` current guides are missing, all added later | `F-P2-010` |
| `R-P1-002` ADR index | `PYPOST-766` | `D-006` | P1 | Done | `be1c1e9c` 2026-07-14 | Partially resolved | Index exists, linked from `doc/dev/README.md:18`; not linked from `architecture.md`; `10` ADR-required rows missing | `F-P1-003`–`F-P1-012`, `F-P3-005` |
| `R-P2-001` Code Audit hub | `PYPOST-767` | `D-007` | P2 | Done | `6c8094c7` 2026-07-14 | Partially resolved | Hub `documentation_audit.md:35`–`47` lists all `9` `*_audit.md`; `8` carry "Related Audits". Hub links only first-round reports (not `PYPOST-1613`–`1618`); `solid_audit.md` has no footer | `F-P3-007`, `F-P3-008` |
| `R-P2-002` `solid_audit` narrative | `PYPOST-768` | `D-002` | P2 | Done | `95143f7f` 2026-07-14 | Partially resolved | Resolved markers at `solid_audit.md:13`–`14`, `:30`; caps cited (`:62`–`63`); "Baseline" column `445`/`398` contradicts `:115` (`462`/`414`) | `F-P3-004` |
| `R-P2-003` follow-up table pattern | `PYPOST-769` | `D-007` | P2 | Done | `51910393` 2026-07-14 | **Regressed** | Jira browse URLs: at `51910393` `security_audit.md` had `0` and `architecture_audit.md` `5`; now `62` (on `52` lines) and `36` (on `30` lines), plus `66`–`88` lines in the second-round summaries. The `5` at `51910393` are status links in the findings tables ("**Remediated** ([PYPOST-696](…))", `architecture_audit.md:65`–`77` at that commit), which `PYPOST-769` kept on purpose; the follow-up tables it replaced with a `60-tech-debt.md` link have returned as inline Jira URL lists, which is the pattern the fix removed, so the state is Regressed, not Partially resolved | `F-P3-010` |
| `R-P2-004` root README link | `PYPOST-770` | `D-008` | P2 | Done | `16a4cdb8` 2026-07-14 | Resolved | `README.md:52`, `:106` | — |
| `R-P2-005` tech debt in TOC | `PYPOST-771` | `D-009` | P2 | Done | `c879904b` 2026-07-14 | Resolved | `doc/dev/README.md:209`–`218`: inventory, Jira sync, all `8` `tech-debt/` pages | — |
| `R-P2-006` artifact expectations | `PYPOST-772` | `D-009b` | P2 | Done | `0efeeb81`, `d78cd8da` 2026-07-14 | Partially resolved | `setup.md:370`–`427` documents the files; CI claim false; `70-dev-docs` convention drifted; links into `.cursor/` | `F-P2-034`, `F-P3-011`, `F-P1-002` |
| `R-P3-001` Prometheus in TOC | `PYPOST-773` | `D-010` | P3 | Done | `a8cda53e` 2026-07-14 | Resolved | `doc/dev/README.md:54` | — |
| `R-P3-002` MCP guide cross-links | `PYPOST-774` | `D-005` | P3 | Done | `19c54b22` 2026-07-14 | Partially resolved | `doc/mcp_integration.md:3` ↔ `doc/dev/mcp_integration.md:3`; the later user page `builtin-mcp.md` has no developer link (`mcp-tools.md` and `mcp-client.md` do) | `F-P3-009` |
| `R-P3-003` `test_audit` sibling links | `PYPOST-775` | `D-011` | P3 | Done | `6b8e3878` touched only `ai-tasks/`; the footer landed with `6c8094c7` (`PYPOST-767`) | Partially resolved | `test_audit.md` "Related Audits" present; current scope `*_audit.md`: `solid_audit.md` lacks it | `F-P3-008` |
| `R-P3-004` baseline snapshot | `PYPOST-776` | `D-004` | P3 | Done | `63ebf8d7` 2026-07-14 (refreshed again `f417ae39`, `PYPOST-1492`) | **Regressed** | At `63ebf8d7` the regenerated snapshot matched the code (for example the `http_client.py` row `332`, file `332` lines at that commit) and `tests/test_solid_audit_baseline.py` existed. `f417ae39` (2026-11-09, `PYPOST-1492`) refreshed it again (`395`, matching); `c4c5d180` (2026-11-09, `PYPOST-1534`) then grew the file to `399` with no refresh, so the snapshot no longer matches and the test fails | Covered by `PYPOST-1554` (To Do, `J-04`) |
| `D-003` composition table | — | `D-003` | — | — | `d6f2f2ba` (`PYPOST-694`), `c38ab84d` (`PYPOST-1071`) | Partially resolved | Managers now in `testability.md:29`–`33`; the `MainWindow` parameter table `:342`–`351` omits `mcp_registry` (`ui/main_window.py:60`) | `F-P2-013` |

Tally: `3` Resolved, `7` Partially resolved, `2` Regressed, `0` Not addressed.

### 12.3 New surfaces `PYPOST-690` did not cover

The User Guide (`doc/user/`, `16` files since `PYPOST-1020`), `examples/README.md`, `AGENTS.md`,
the two Markdown gates, `make verify-ai-tasks` and its baseline, the ADR index itself, `113` new
`doc/dev/` guides (agent E2E, WebSocket, Git libraries, MCP process isolation, MCP proxy, daemon),
and `418` `file://` links (none existed in the `PYPOST-690` inventory).

---

## 13. Deferred Items and Dedupe (`FR-10`, `AC-13`)

### 13.1 Deferred-item ledger

`PYPOST-1614/60-tech-debt.md:86`, `:87`, `:89` (`TD-2` = `PYPOST-1628`, `TD-3` = `PYPOST-1629`,
`TD-5` = `PYPOST-1631`) were re-read: none names a document, so each key owns only the code change
and none can make a documentation finding Covered.

| ID | Source | Sub-item | Phase | Candidate owner | Resolution |
| --- | --- | --- | --- | --- | --- |
| `DI-1` | `PYPOST-1613` `F-P2-006` | No ADR row: headless daemon | 6 | — | New → `F-P1-003` (`TD-1`) |
| `DI-2` | `PYPOST-1613` `F-P2-006` | No ADR row: agent lifecycle and UI attach IPC | 6 | — | New → `F-P1-004` (`TD-1`) |
| `DI-3` | `PYPOST-1613` `F-P2-006` | No ADR row: library manager and Git library service | 6 | — | New → `F-P1-005` (`TD-2`) |
| `DI-4` | `PYPOST-1613` `F-P2-006` | No ADR row: WebSocket client, stream, MCP probe | 6 | — | New → `F-P1-006` (`TD-2`) |
| `DI-5` | `PYPOST-1613` `F-P2-006` | No ADR row: process-isolated MCP workers | 6 | — | New → `F-P1-007` (`TD-1`) |
| `DI-6` | `PYPOST-1613` `F-P2-006` | `architecture.md:9` `141` modules vs `333` | 3, 4 | — | Confirmed → `F-P2-011` (`TD-8`) |
| `DI-7` | `PYPOST-1613` `F-P2-006` | `HistoryPresenter` in `presenter_architecture.md:25`, `:88` | 3, 4 | — | Confirmed (no `class HistoryPresenter` in history) → `F-P2-012` (`TD-8`) |
| `DI-8` | `PYPOST-1613` `F-P2-006` | `testability.md` omits `MainWindow(mcp_registry=...)` | 3 | — | Confirmed (`testability.md:342`–`351` vs `ui/main_window.py:60`) → `F-P2-013` (`TD-8`) |
| `DI-9` | `PYPOST-1614` `F-P3-001` | `git_library_service.md:202` documents `-F /dev/null` | 3 | `PYPOST-1628` (code only) | Partly covered (`PYPOST-1628` To Do, `J-36`) → `F-P2-018` (`TD-10`) |
| `DI-10` | `PYPOST-1614` `F-P3-001` | `library_manifest_and_overlay.md:278`–`282` at-rest overlay encryption vs `secrets_codec=None` callers | 3 | `PYPOST-1629` (code only) | Partly covered (`PYPOST-1629` To Do, `J-37`) → `F-P2-019` (`TD-10`); not P0: the document does not instruct readers to store secrets |
| `DI-11` | `PYPOST-1614` `F-P3-001` | `mcp_proxy.md` omits the proxy sanitization gap | 3 | `PYPOST-1631` (code only) | Partly covered (`PYPOST-1631` To Do, `J-38`) → `F-P2-020` (`TD-10`) |
| `DI-12` | `PYPOST-1614` `F-P3-001` | `mcp_trust_model.md` omits the proxy and WebSocket gaps | 3 | `PYPOST-1631` (code only) | Partly covered (`PYPOST-1631` To Do, `J-38`) → `F-P2-021` (`TD-10`) |

### 13.2 Dedupe table (coordination keys)

| Key | Owner task | What it owns | Overlap with this audit | State |
| --- | --- | --- | --- | --- |
| `PYPOST-1554` | failing-test key | SOLID and dialog audit snapshots | `R-P3-004` residual (snapshot drift) | Covered (To Do, `J-27`) |
| `PYPOST-1667` | `PYPOST-1617` TD-10 | `doc/prometheus_monitoring.md` metric drift and drift check | `31` Inaccurate `FR-2` claims in `prometheus_monitoring.md` (default host, instrument counts, label values, disconnect reason `error`, OpenTelemetry statement, completeness; section 5.2); the broken anchor `:182` is a different defect (`F-P2-029`) | Covered (To Do, `J-28`) for the `31` claims; coordination for `F-P2-029` |
| `PYPOST-1657` | `PYPOST-1616` TD-12 | mypy baseline and `static_type_checking.md` | `static_type_checking.md:21`, `:25` "180 known errors" and `:421` "180 known diagnostics" vs `175` (`mypy-baseline.json` `error_count`); `:416` "CI runs `make check`" (`PYPOST-1616/30-audit-report.md:560` lists `:416`, `:421`) | Covered (To Do, `J-28`); `:416` coordination with `F-P2-034` |
| `PYPOST-1668` | `PYPOST-1617` TD-11 | developer event catalog (`logging.md`) | `logging.md:65` (`~330` calls in `47` modules; now `1,383` in `175`) | Covered (To Do, `J-28`) |
| `PYPOST-1627` | `PYPOST-1614` TD-1 (`F-P0-001`) | template sandbox and `post_script` gating (code) | `architecture.md:23`, `:154` call the runner a sandbox (`F-P2-035`) | Partly covered (code only) |
| `PYPOST-1632` | `PYPOST-1614` TD-6 (`F-P1-005`) | history masking secondary path (code) | `sensitive_data_masking_policy.md:46`–`47` (`F-P2-037`) | Partly covered (code only) |
| `PYPOST-1679`, `PYPOST-1687`, `PYPOST-1689` | `PYPOST-1618` TD-2, TD-10, TD-12 | fold-scan, response-view, and tree-refresh performance docs | no finding in those documents | Coordination only |
| `PYPOST-1628`, `PYPOST-1629`, `PYPOST-1631` | `PYPOST-1614` TD-2, TD-3, TD-5 | code hardening | `DI-9`–`DI-12` | Partly covered |
| `PYPOST-1635` | `PYPOST-1616` | CI parity for `lint-tests` and `typecheck` | CI does not run `verify-ai-tasks` either (`F-P2-034`): different gate | Coordination only |
| `PYPOST-1639` | `PYPOST-1615` TD-5 | `test_mcp_process_resource_limits_repro.py` | failing-test triage | Mapped (To Do, `J-13`) |
| `PYPOST-1338`, `PYPOST-1318` | `PYPOST-1298`, `PYPOST-1263` follow-ups | `test_collection_import_profile.py` budget flakes | `FT-1` (section 3.3) | Covered (To Do, `J-14`); candidate `TD-12` dropped |
| `PYPOST-1098`, `1307`, `1308`, `1309`, `1488`, `1341`, `1344`, `1670`, `1633`, `1622`, `1665`, `1692` | various | doc-adjacent open issues returned by the Step 7 dedupe searches | no finding owned or partly owned | Coordination only or unrelated ([60-tech-debt.md](60-tech-debt.md)) |
| `PYPOST-765`–`PYPOST-776` | `PYPOST-690` | the follow-ups in 12.2 | residuals are new findings | Scored in 12.2 |

**Covered by list (confirmed open in Step 7):** `R-P3-004` residual → `PYPOST-1554`; the `31`
`prometheus_monitoring.md` drift claims → `PYPOST-1667`; `static_type_checking.md:21`, `:25`,
`:416`, `:421` →
`PYPOST-1657`; `logging.md:65` → `PYPOST-1668`; failing test `FT-1` → `PYPOST-1338`,
`PYPOST-1318`. No new finding or follow-up is raised for them.

**Jira query ledger state:** `83` rows written (Appendix I) and run by the orchestrator in Step 7
(2026-12-08); the Appendix I "Result" column records each outcome and replaces every provisional
label.

---

## 14. Prioritized Findings (`FR-11`)

### 14.1 Summary

| ID | Severity | Category | Title | Coverage | Owner |
| --- | --- | --- | --- | --- | --- |
| `F-P1-001` | P1 | Completeness | Library Manager and Git collection libraries have no User Guide page | New | `TD-3` |
| `F-P1-002` | P1 | Onboarding | Task-workflow hop depends on git-ignored files and undocumented tools | New (`R-P2-006` residual) | `TD-5` |
| `F-P1-003` | P1 | ADR | No ADR row: headless daemon and dual runtime distribution | New (`DI-1`) | `TD-1` |
| `F-P1-004` | P1 | ADR | No ADR row: agent UI sidecar lifecycle and attach IPC | New (`DI-2`) | `TD-1` |
| `F-P1-005` | P1 | ADR | No ADR row: Git collection libraries | New (`DI-3`) | `TD-2` |
| `F-P1-006` | P1 | ADR | No ADR row: WebSocket subsystem and MCP probe | New (`DI-4`) | `TD-2` |
| `F-P1-007` | P1 | ADR | No ADR row: process-isolated MCP workers and supervisor | New (`DI-5`) | `TD-1` |
| `F-P1-008` | P1 | ADR | No ADR row: standalone MCP execution | New | `TD-1` |
| `F-P1-009` | P1 | ADR | No ADR row: cancellation tokens, adaptive joins, zombie reaper | New | `TD-1` |
| `F-P1-010` | P1 | ADR | No ADR row: OpenTelemetry metrics backend | New | `TD-2` |
| `F-P1-011` | P1 | ADR | No ADR row: `core/qt` integration layer | New | `TD-1` |
| `F-P1-012` | P1 | ADR | No ADR row: environment encryption at rest and key sources | New | `TD-2` |
| `F-P2-001` | P2 | Accuracy | `settings.md` WebSocket table: non-existent keys, wrong defaults | New | `TD-4` |
| `F-P2-002` | P2 | Accuracy | `settings.md` encryption: wrong environment variable and labels | New | `TD-4` |
| `F-P2-003` | P2 | Accuracy | `websocket.md`: badge, filters, export, probe fields, and buffer settings | New | `TD-4` |
| `F-P2-004` | P2 | Accuracy | `mcp-tools.md`: WebSocket probe fields and defaults | New | `TD-4` |
| `F-P2-005` | P2 | Accuracy | `interface.md`: WebSocket badge, composer, and export formats | New | `TD-4` |
| `F-P2-006` | P2 | Accuracy | `hotkeys.md`: `Tab`/`Shift+Tab`, `F3`, `Shift+F3`, `Esc` are not handled as documented | New | `TD-4` |
| `F-P2-007` | P2 | Accuracy | `templating.md`: function allow-list omits five functions | New | `TD-4` |
| `F-P2-008` | P2 | Completeness | Headless daemon has only a pointer in the User Guide | New | `TD-3` |
| `F-P2-009` | P2 | Completeness | `builtin-mcp.md` missing from the User Guide index | New | `TD-3` |
| `F-P2-010` | P2 | Completeness | `21` `doc/dev/` guides missing from the TOC; `17` orphans | New (`R-P1-001` residual) | `TD-8` |
| `F-P2-011` | P2 | Freshness | `architecture.md`: module counts, tree, and removed symbols | New (`DI-6`) | `TD-8` |
| `F-P2-012` | P2 | Accuracy | `presenter_architecture.md`: `HistoryPresenter` never existed | New (`DI-7`) | `TD-8` |
| `F-P2-013` | P2 | Freshness | `testability.md`: `mcp_registry` missing, deleted mixins cited | New (`DI-8`, `D-003` residual) | `TD-8` |
| `F-P2-014` | P2 | Accuracy | `websocket_architecture.md`: modules, classes, and metrics never existed | New | `TD-8` |
| `F-P2-015` | P2 | Freshness | `13` references to modules moved into `core/qt/` | New | `TD-9` |
| `F-P2-016` | P2 | Freshness | References to deleted or never-added test modules | New | `TD-9` |
| `F-P2-017` | P2 | Freshness | References to removed or renamed classes and helpers | New | `TD-9` |
| `F-P2-018` | P2 | Accuracy | `git_library_service.md:202` claims `-F /dev/null` SSH isolation | Partly covered (`PYPOST-1628`, code only) | `TD-10` |
| `F-P2-019` | P2 | Accuracy | `library_manifest_and_overlay.md` implies encrypted overlay secrets | Partly covered (`PYPOST-1629`, code only) | `TD-10` |
| `F-P2-020` | P2 | Accuracy | `mcp_proxy.md:25` claims end-to-end secret sanitization | Partly covered (`PYPOST-1631`, code only) | `TD-10` |
| `F-P2-021` | P2 | Accuracy | `mcp_trust_model.md:77` claims sanitized responses for all MCP surfaces | Partly covered (`PYPOST-1631`, code only) | `TD-10` |
| `F-P2-022` | P2 | ADR | `ADR-002` does not record the daemon root or `mcp_registry` injection | New | `TD-1` |
| `F-P2-023` | P2 | ADR | `ADR-004` does not record the multi-server registry | New (coordination with `PYPOST-1613` `F-P1-001`) | `TD-1` |
| `F-P2-024` | — | — | Withdrawn: folded into `F-P1-010` | — | — |
| `F-P2-025` | P2 | ADR | `ADR-007` does not record the upstream MCP proxy surface | New (coordination with `PYPOST-1631`) | `TD-2` |
| `F-P2-026` | P2 | Link | `13` links in `5` guides and `4` code-span references into git-ignored `.cursor/` and `.claude/` | New | `TD-5` |
| `F-P2-027` | P2 | Link | `3` relative links with the wrong depth | New | `TD-6` |
| `F-P2-028` | P2 | Link | `5` broken anchors in `doc/dev/` | New | `TD-6` |
| `F-P2-029` | P2 | Link | Broken anchor in `doc/prometheus_monitoring.md:182` | Coordination only (`PYPOST-1667`) | `TD-6` |
| `F-P2-030` | P2 | Link | `418` absolute `file://` links in `20` guides | New | `TD-6` |
| `F-P2-031` | P2 | Lint | Markdown gates exclude `185` files | New | `TD-6` |
| `F-P2-032` | P2 | Artifact drift | Verifier does not recognize `574` closed roadmaps | New | `TD-11` |
| `F-P2-033` | P2 | Artifact drift | Audit-file rule limited to `PYPOST-684`–`689` | New | `TD-11` |
| `F-P2-034` | P2 | Artifact drift | `4` documents claim CI runs `verify-ai-tasks` or `make check` | New (`R-P2-006` residual) | `TD-11` |
| `F-P2-035` | P2 | Accuracy | `architecture.md` calls the script runner a sandbox | Partly covered (`PYPOST-1627`, code only) | `TD-10` |
| `F-P2-036` | P2 | Accuracy | `mcp_proxy.md` reference sections do not match the code | New | `TD-10` |
| `F-P2-037` | P2 | Accuracy | `sensitive_data_masking_policy.md`: header heuristic not always applied | Partly covered (`PYPOST-1632`, code only) | `TD-10` |
| `F-P2-038` | P2 | Accuracy | `examples/README.md`: `Ctrl+Shift+L` shortcut does not exist (formerly `F-P3-003`) | New | `TD-3` |
| `F-P2-039` | P2 | Accuracy | `mcp-client.md`: saved profiles described as not yet available | New | `TD-4` |
| `F-P2-040` | P2 | Accuracy | `settings.md`: export described as containing decrypted secrets | New | `TD-4` |
| `F-P3-001`–`F-P3-055` | P3 | various | `54` findings, see 14.4 (`F-P3-003` raised to `F-P2-038`) | | |

### 14.2 P1 findings

#### F-P1-001 — Library Manager and Git collection libraries have no User Guide page

| Field | Content |
| --- | --- |
| ID | F-P1-001 |
| Title | Library Manager and Git collection libraries have no User Guide page |
| Severity | P1 (rubric row "a major user-visible feature with no User Guide") |
| Category | Completeness |
| Location | `doc/user/README.md` (index), `doc/user/*.md` (no page); `doc/user/builtin-mcp.md:61`–`62` (only mention) |
| Claim | The User Guide index lists getting started, requests, collections, environments, templating, scripts, history, MCP, settings, hotkeys, workflows; no libraries topic |
| Evidence | Top-level menu action `File → Library Manager...` (`pypost/ui/main_window.py:226`–`227`) and a `Libraries` button (`:203`) open `pypost/ui/dialogs/library_dialogs.py`; Git clone, pull, and auth in `pypost/core/git_library_service.py`, `git_auth.py`; manifest and overlay in `library_manifest.py`, `local_overlay_manager.py`. `grep -i librar doc/user/*.md` finds only `builtin-mcp.md:59`–`65` and an unrelated `collections.md:148` |
| Audience and impact | Users cannot learn how to connect a Git library, choose an auth mode, store library secrets, or update a library without reading `doc/dev/` guides |
| Remediation direction | Add a `doc/user/libraries.md` task guide (connect, auth modes, overlay variables and secrets, update, copy) and index it; link it from `builtin-mcp.md` and `examples/README.md` |
| Cross-reference | `F-P2-038` (non-existent shortcut in `examples/README.md`, formerly `F-P3-003`); `PYPOST-1614` `F-P1-007` (overlay encryption not wired) affects what the page may promise |
| Owner | `TD-3` |

#### F-P1-002 — Task-workflow hop depends on git-ignored files and undocumented tools

| Field | Content |
| --- | --- |
| ID | F-P1-002 |
| Title | Task-workflow onboarding hop depends on git-ignored files and undocumented tools |
| Severity | P1 (rubric row "wrong primary-path instruction: task workflow"; tie rule 2: the broken link is the step's only pointer to the workflow, so the step fails) |
| Category | Onboarding |
| Location | `doc/dev/setup.md:372`; `AGENTS.md:7`–`13`, `:15`–`17` |
| Claim | "When you close a Jira task via the [top-down workflow](../../.cursor/templates/top-to-bottom/roadmap.md), create `ai-tasks/<JIRA-ID>/` …"; `AGENTS.md` makes Jira MCP tools mandatory |
| Evidence | `.cursor` is git-ignored (`.gitignore:48`), so the target does not exist on a clean clone; `.claude/` is git-ignored too (`.gitignore:52`) and holds the workflow skills linked from `tech_debt_jira_sync.md:44`, `:88`, `:103`, `:104`. `git grep td-log` and a search for Jira MCP setup in tracked documents find nothing |
| Audience and impact | A new contributor or agent cannot read the workflow definition, the step rules, or how to configure Jira MCP and `td-log`; they must obtain private files out of band |
| Remediation direction | Commit a workflow overview (steps, artifacts, roadmap legend) under `doc/dev/` or state the external prerequisites explicitly with setup steps for Jira MCP and `td-log`; replace links into `.cursor/` with in-repo targets |
| Cross-reference | `R-P2-006` (`PYPOST-772`) Partially resolved; `F-P2-026` holds the other git-ignored links |
| Owner | `TD-5` |

#### F-P1-003 — No ADR row: headless daemon and dual runtime distribution

| Field | Content |
| --- | --- |
| ID | F-P1-003 |
| Title | No ADR row for the headless daemon and dual runtime distribution |
| Severity | P1 (rubric row "missing ADR-required row"; criterion `A-1`) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21` |
| Claim | The index lists `ADR-001`–`ADR-010` as the major architectural choices |
| Evidence | `pypost-daemon = "pypost.daemon:main"` added by `80d5c04c` (2026-08-21, `PYPOST-1046`); distribution split by `7f6afd98` (2026-10-14, `PYPOST-1269`); `pypost/daemon.py` builds a `QCoreApplication` runtime; guide `doc/dev/daemon.md` |
| Audience and impact | Contributors cannot see why a second runtime exists, what it may import, or what it must not start |
| Remediation direction | Full ADR record (context, alternatives, decision, consequences) linked to `daemon.md` and `ai-tasks/PYPOST-1046/20-architecture.md` |
| Cross-reference | `DI-1` (`PYPOST-1613` `F-P2-006`); `R-P1-002` residual |
| Owner | `TD-1` |

#### F-P1-004 — No ADR row: agent UI sidecar lifecycle and attach IPC

| Field | Content |
| --- | --- |
| ID | F-P1-004 |
| Title | No ADR row for the agent UI sidecar, its in-process lifecycle, and the attach IPC |
| Severity | P1 (missing ADR-required row; `A-1`, `A-4`) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21` |
| Claim | As `F-P1-003` |
| Evidence | `pypost-agent-ui-mcp = "pypost.agent.ui_actions_mcp:main"` added by `0b6a3cae` (2026-08-01, `PYPOST-952`); attach path and trust documented by `e8b75553` (`PYPOST-1206`); IPC host `AgentUiAttachHost` (`doc/dev/daemon.md:39`); guides `agent_ui_actions_mcp.md`, `agent_lifecycle.md` |
| Audience and impact | A new entry point and a local IPC channel that drives the GUI have no recorded trust decision |
| Remediation direction | Full ADR record covering the sidecar, attach IPC, and its trust boundary |
| Cross-reference | `DI-2` |
| Owner | `TD-1` |

#### F-P1-005 — No ADR row: Git collection libraries

| Field | Content |
| --- | --- |
| ID | F-P1-005 |
| Title | No ADR row for Git collection libraries (`git` subprocess, manifest, local overlay secrets) |
| Severity | P1 (missing ADR-required row; `A-3` external binary, `A-4` storage and secret format) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21` |
| Claim | As `F-P1-003` |
| Evidence | `26202ebe` (2026-08-28, `PYPOST-1222`) adds `git` clone, pull, and hybrid auth; overlay `~/.pypost/libraries_data/<id>/overlay.json` (`library_manifest_and_overlay.md:13`–`14`); `PYPOST-1223`, `1225`, `1278`–`1280`, `1409`, `1424` |
| Audience and impact | The decision to shell out to `git`, the auth modes, and the overlay secret store are undocumented as decisions; `PYPOST-1614` found two security gaps in exactly these areas |
| Remediation direction | Full ADR record for Git libraries with the security consequences and the overlay encryption state |
| Cross-reference | `DI-3`; `PYPOST-1628`, `PYPOST-1629` (code) |
| Owner | `TD-2` |

#### F-P1-006 — No ADR row: WebSocket subsystem and MCP probe

| Field | Content |
| --- | --- |
| ID | F-P1-006 |
| Title | No ADR row for the WebSocket client, session engine, stream buffer, and MCP probe |
| Severity | P1 (missing ADR-required row; `A-2`, `A-4`) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21` |
| Claim | As `F-P1-003` |
| Evidence | `6413a278` (2026-08-22, `PYPOST-1127`) adds the transport seam and Qt-native session engine; `PYPOST-1128`–`1138` complete the subsystem (`S-8` cluster `core:websocket`, `11` modules); the architecture guide is itself wrong (`F-P2-014`) |
| Audience and impact | Session lifecycle, concurrency ceilings, and the probe tool's bounded execution have no recorded decision |
| Remediation direction | Full ADR record; the canonical guide should be `websocket_session_engine.md` until `websocket_architecture.md` is rewritten |
| Cross-reference | `DI-4`; `F-P2-014` |
| Owner | `TD-2` |

#### F-P1-007 — No ADR row: process-isolated MCP workers and supervisor

| Field | Content |
| --- | --- |
| ID | F-P1-007 |
| Title | No ADR row for process-isolated MCP workers and the supervisor |
| Severity | P1 (missing ADR-required row; `A-1`, `A-2`, `A-4`) |
| Category | ADR |
| Location | `doc/adr/README.md:15` (`ADR-004` covers threads only) |
| Claim | `ADR-004` "MCP server threading and lifecycle model" |
| Evidence | `88a12bae` (2026-10-17, `PYPOST-1438`) evaluates the supervisor; `495b460b` (2026-11-05, `PYPOST-1439`) introduces `multiprocessing` workers; `mcp_execution_mode: Literal["thread", "process"]` (`pypost/models/settings.py:141`); rationale exists in `mcp_process_supervisor_evaluation.md` §2–§3 |
| Audience and impact | A second execution model with IPC and a watchdog is invisible from the decision index |
| Remediation direction | Full ADR record converted from the evaluation document; mark `ADR-004` as amended |
| Cross-reference | `DI-5`; `F-P2-023` |
| Owner | `TD-1` |

#### F-P1-008 — No ADR row: standalone MCP execution

| Field | Content |
| --- | --- |
| ID | F-P1-008 |
| Title | No ADR row for standalone MCP server execution without a workspace environment |
| Severity | P1 (missing ADR-required row). Reasoning (`A-1`): standalone execution is a second runtime mode for an existing endpoint type, a server that runs without a workspace environment; it changes where variables and secrets come from (`A-4`), and no existing row records it (`ADR-007` covers inbound trust in `MCPServerImpl`, not the variable source) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21` |
| Claim | As `F-P1-003` |
| Evidence | `567f62a1` (2026-10-15, `PYPOST-1410`) "standalone MCP server execution without workspace environment"; guide section `collection_scoped_variables.md#standalone-mcp-server-configuration-and-execution-pypost-1410` (linked at `doc/dev/README.md:136`) |
| Audience and impact | Where an endpoint takes its variables and secrets from is a trust decision; the Jira scope names this change explicitly |
| Remediation direction | Full ADR record linked to `ADR-007` |
| Cross-reference | `F-P2-025` |
| Owner | `TD-1` |

#### F-P1-009 — No ADR row: cancellation tokens, adaptive joins, zombie reaper

| Field | Content |
| --- | --- |
| ID | F-P1-009 |
| Title | No ADR row for cancellation tokens, adaptive thread joins, and the zombie thread registry |
| Severity | P1 (missing ADR-required row; `A-2` cross-component lifecycle model, `A-5` pattern other modules must follow) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21` |
| Claim | As `F-P1-003` |
| Evidence | `90dbc9bc` (2026-10-17, `PYPOST-1437`) replaces fixed join timeouts with adaptive backoff and cancellation tokens (`pypost/core/cancellation.py`); `d7f0f5c3` (2026-12-06, `PYPOST-1523`) adds the registry and reaper; callers in dialogs, presenters, and the MCP server (`zombie_thread_registry.md:13`–`17`) |
| Audience and impact | New threaded code must follow the token and `track_on_timeout` contract, but nothing records it as a rule |
| Remediation direction | Full ADR record; link `zombie_thread_registry.md` |
| Cross-reference | `PYPOST-1616` `F-P1-004` (code side) |
| Owner | `TD-1` |

#### F-P1-010 — No ADR row: OpenTelemetry metrics backend

| Field | Content |
| --- | --- |
| ID | F-P1-010 |
| Title | No ADR row for the optional OpenTelemetry metrics backend |
| Severity | P1 (missing ADR-required row; `A-3` optional backend) |
| Category | ADR |
| Location | `doc/adr/README.md:16` (`ADR-005` names the Prometheus facade only) |
| Claim | `ADR-005` "MetricsManager injection and Prometheus facade" |
| Evidence | `76ceaf7a` (2026-06-12, `PYPOST-579`) adds the OpenTelemetry tracker; `3bb6daad` (2026-07-14, `PYPOST-787`) moves it to the optional `otel` extra; `OtelMetricsTracker` in `pypost/core/metrics_otel.py`, `create_otel_metrics_tracker` with no production caller (`core/metrics_otel.py:728`, `main.py:84`); `resolve_metrics()` normalization (`PYPOST-1613` `F-P2-003`); no guide (only `architecture.md:53`) |
| Audience and impact | Operators and contributors cannot tell whether the backend is supported, wired, or experimental |
| Remediation direction | Full ADR record that states the backend's status (`PYPOST-1667` decides wire or retire); amend `ADR-005` to name the tracker protocol and `resolve_metrics()` and to link the new record |
| Cross-reference | `PYPOST-1667` (`PYPOST-1617` TD-10); absorbs the former `F-P2-024` (`ADR-005` amendment), which graded the same missing decision a second time; coordination with `PYPOST-1613` `F-P2-003` |
| Owner | `TD-2` |

#### F-P1-011 — No ADR row: `core/qt` integration layer

| Field | Content |
| --- | --- |
| ID | F-P1-011 |
| Title | No ADR row for the `core/qt` Qt-integration layer and its layer rules |
| Severity | P1 (missing ADR-required row; `A-5`) |
| Category | ADR |
| Location | `doc/adr/README.md:10`–`21`; rule stated only in `architecture.md:94`–`98` |
| Claim | "`core/` → `models/` (Qt-free); `core/qt/` → PySide6 integration glue" (`architecture.md:94`–`95`) |
| Evidence | `34b60ecb` (2026-07-14, `PYPOST-693`) moved Qt modules into `pypost/core/qt/`; `PYPOST-1613` `F-P1-001` found new Qt dependencies back in non-`qt` `core/` |
| Audience and impact | The layer rule every core module must follow has no decision record, which is how the leak reappeared |
| Remediation direction | Full ADR record with the rule and its enforcement |
| Cross-reference | `PYPOST-1613` `F-P1-001` (code) |
| Owner | `TD-1` |

#### F-P1-012 — No ADR row: environment encryption at rest and key sources

| Field | Content |
| --- | --- |
| ID | F-P1-012 |
| Title | No ADR row for environment encryption at rest, the key-source chain, and the envelope format |
| Severity | P1 (missing ADR-required row; `A-3` keyring, `A-4` secret format). Reasoning: `ADR-003` uses "encrypted" only as a property of the storage it makes asynchronous; it records neither the key-source chain, nor the envelope format, nor rotation, which were separate decisions taken later (`PYPOST-447`, `483`, `533`, `541`), so the row cannot stand in for them |
| Category | ADR |
| Location | `doc/adr/README.md:14` (`ADR-003` covers async storage only) |
| Claim | `ADR-003` "Async encrypted environment storage" |
| Evidence | `7c314cc5` (2026-05-14, `PYPOST-447`) encrypted-at-rest values; `6015f6cf` (`PYPOST-483`) key provider chain and rotation; `4cd784a2`, `2e907c16` (`PYPOST-533`, `541`) envelope v2; `3ebb6c10` (2026-08-28, `PYPOST-1019`) v2 upgrade UI; guides `environment_encryption_at_rest.md`, `encryption_key_migration.md` |
| Audience and impact | The persisted secret format and key resolution order are security decisions without a record |
| Remediation direction | Full ADR record; reference it from `ADR-003` |
| Cross-reference | `F-P2-002` (user page names the wrong key variable) |
| Owner | `TD-2` |

### 14.3 P2 findings

No P2 finding sits on a primary-path step in a way that makes the step fail (tie rule 2), so
none is escalated.

#### F-P2-001 — `settings.md` WebSocket table: non-existent keys, wrong defaults

| Field | Content |
| --- | --- |
| ID | F-P2-001 |
| Title | `settings.md` WebSocket table names keys that do not exist and gives wrong defaults |
| Severity | P2 (secondary-path staleness) |
| Category | Accuracy |
| Location | `doc/user/settings.md:32`–`40` |
| Claim | Keys `ws_max_stream_buffer_bytes`, `ws_heartbeat_interval_sec`, `ws_heartbeat_timeout_sec`, `ws_reconnect_max_attempts`, `ws_reconnect_backoff_base_sec`, `ws_reconnect_backoff_max_sec`, `ws_mcp_probe_max_duration_sec`; defaults `10` sessions, `10485760` bytes, `60.0` s backoff cap, `30.0` s probe, `100` messages |
| Evidence | `pypost/models/settings.py:164`–`172`: `ws_max_stream_entries=5_000`, `ws_session_memory_budget_bytes=67_108_864`, nested `ws_default_heartbeat` and `ws_default_reconnect`, `ws_mcp_probe_max_messages=10`, `ws_mcp_probe_max_duration_ms=10_000`, `ws_max_concurrent_sessions=8`; `pypost/models/websocket.py:20`–`31`: `interval_seconds=30`, `timeout_seconds=10`, `max_attempts=5`, `initial_delay_seconds=1.0`, `max_delay_seconds=30.0`. `12` Inaccurate claims in `E-2` |
| Audience and impact | Users editing `settings.json` use keys the model ignores; users reasoning about limits get wrong numbers (for example `100` probe messages instead of `10`) |
| Remediation direction | Regenerate the table from `AppSettings` and the policy models, with the Settings dialog labels from `ui/widgets/settings/websocket_section.py` |
| Cross-reference | — |
| Owner | `TD-4` |

#### F-P2-002 — `settings.md` encryption: wrong environment variable and labels

| Field | Content |
| --- | --- |
| ID | F-P2-002 |
| Title | `settings.md` encryption section names the wrong key variable and wrong UI labels |
| Severity | P2 (secondary path; following it leaves encryption without its key, which fails rather than weakening a control) |
| Category | Accuracy |
| Location | `doc/user/settings.md:69`, `:72`, `:74`, `:75`, `:81` |
| Claim | Key source "`Environment Variable` (`PYPOST_ENCRYPTION_KEY`)"; "`Secret Store File` (explicit key file path)"; button "Verify Key"; label "Encryption Mode" |
| Evidence | Variable `PYPOST_ENV_ENCRYPTION_KEY` (`pypost/core/key_sources/env.py:26`; label at `ui/widgets/settings/encryption_config_section.py:72`); secret store is a spec file named by `PYPOST_ENV_ENCRYPTION_SECRETS_FILE` (`:80`); button "Verify encryption" (`encryption_migration_section.py:72`); "Upgrade encrypted values to v2" (`:85`) is not documented; there is no Key Identifier (KID) setting: `kid` exists only inside the encrypted envelope (no field at `ui/widgets/settings/encryption_config_section.py:114`–`120`; envelope field `core/environment_secrets_codec.py:31`); form label "Environment encryption at rest:" (`encryption_config_section.py:115`). `5` Inaccurate claims in `E-2` |
| Audience and impact | A user who exports `PYPOST_ENCRYPTION_KEY` gets no key from the environment source |
| Remediation direction | Correct the variable, labels, and add the v2 upgrade operation |
| Cross-reference | `F-P1-012` |
| Owner | `TD-4` |

#### F-P2-003 — `websocket.md`: badge, filters, export, probe fields, and buffer settings

| Field | Content |
| --- | --- |
| ID | F-P2-003 |
| Title | `websocket.md` documents state labels, stream filters and controls, export formats, probe fields, and settings that do not match the UI or the models |
| Severity | P2 (secondary path) |
| Category | Accuracy |
| Location | `doc/user/websocket.md:27`–`28`, `:40`, `:45`, `:54`, `:63`–`64`, `:74`–`75`, `:80`–`84`, `:91`–`94`, `:100`–`103`, `:120`–`122` |
| Claim | Export "in one of three structured formats": JSON, NDJSON, CSV; ring buffer "configured by `ws_max_stream_buffer_bytes` (default: 10 MB)"; probe `max_duration_sec` (default `30s`), `max_messages` (default `100`) |
| Evidence | Export menu offers "Export as JSON Transcript..." and "Export as Plain Text Transcript..." only (`ui/widgets/websocket/stream_view.py:955`–`956`); retention is `ws_max_stream_entries` and `ws_session_memory_budget_bytes` (`models/settings.py:164`–`165`); profile fields `mcp_probe_max_messages`, `mcp_probe_max_duration_ms` (`models/websocket.py:74`–`75`) with defaults `10` and `10,000 ms` (`models/settings.py:170`–`171`); badge labels are Idle, Connecting..., Open, Closing..., Reconnecting, Failed, Closed (`ui/widgets/websocket/state_badge.py:32`); the kind filter is All, Messages, Lifecycle plus a Heartbeats checkbox (`stream_view.py:668`); direction labels "Inbound (<-)", "Outbound (->)" (`:662`–`663`) and outbound glyph `->` (`:251`); buttons "Set as variable..." (`:405`), Pause/Resume instead of Follow Tail (`:678`), "Export" (`:690`); composer formats Hex and Base64, no Binary (`composer.py:101`); sequence steps hold no stop conditions (`models/websocket.py:41`, `:48`); `stop_when` is a substring match (`core/websocket_probe.py:95`). `35` Inaccurate claims in `E-2` |
| Audience and impact | Users look for NDJSON or CSV export and for a duration field in seconds; agents get a smaller probe window than documented |
| Remediation direction | Align the page with the export menu, the retention settings, and the probe fields |
| Cross-reference | `F-P2-004`, `F-P2-005` (same facts on other pages) |
| Owner | `TD-4` |

#### F-P2-004 — `mcp-tools.md`: WebSocket probe fields and defaults

| Field | Content |
| --- | --- |
| ID | F-P2-004 |
| Title | `mcp-tools.md` documents WebSocket probe fields and defaults that do not exist |
| Severity | P2 (secondary path: probe configuration, not agent connection) |
| Category | Accuracy |
| Location | `doc/user/mcp-tools.md:107`–`113` |
| Claim | "`max_duration_sec`: Maximum seconds … (default: 30s)"; "`max_messages` … (default: 100)" |
| Evidence | As `F-P2-003`: `models/websocket.py:74`–`75`, `models/settings.py:170`–`171`; the tool clamps to `max_duration_ms` (`core/websocket_mcp_tools.py:237`); `stop_when` is a substring match, not a regex (`core/websocket_probe.py:95`); the probe sends one initial preset payload, not sequences (`core/websocket_mcp_tools.py:207`). `6` Inaccurate claims in `E-2` |
| Audience and impact | Users configuring a probe tool expect a `30 s` / `100`-frame window and get `10 s` / `10` frames |
| Remediation direction | Correct field names and defaults; link `websocket.md` instead of repeating the facts |
| Cross-reference | `F-P2-003` |
| Owner | `TD-4` |

#### F-P2-005 — `interface.md`: WebSocket badge, composer, and export formats

| Field | Content |
| --- | --- |
| ID | F-P2-005 |
| Title | `interface.md` lists WebSocket state labels, composer formats, and export formats that do not exist |
| Severity | P2 (secondary path) |
| Category | Accuracy |
| Location | `doc/user/interface.md:78`, `:83`, `:84` |
| Claim | Stream Inspector "export (JSON, NDJSON, CSV)" |
| Evidence | Export: `ui/widgets/websocket/stream_view.py:955`–`956` (JSON and plain-text transcripts only); badge labels Idle, Connecting..., Open, ... (`state_badge.py:32`), not DISCONNECTED, CONNECTING, CONNECTED; composer formats Text, JSON, Hex, Base64 (`composer.py:98`), not Binary. `5` Inaccurate claims in `E-2` |
| Audience and impact | As `F-P2-003` |
| Remediation direction | Correct the list |
| Cross-reference | `F-P2-003` |
| Owner | `TD-4` |

#### F-P2-006 — `hotkeys.md`: editor and response-search keys that are not bound

| Field | Content |
| --- | --- |
| ID | F-P2-006 |
| Title | `hotkeys.md` documents `Tab`/`Shift+Tab` block indent and `F3`, `Shift+F3`, `Esc` for response search; none is handled |
| Severity | P2 (secondary path) |
| Category | Accuracy |
| Location | `doc/user/hotkeys.md:80`, `:86`–`87` |
| Claim | "`Tab` / `Shift+Tab` — Indent / unindent selected lines"; "`F3` / `Shift+F3` — Jump to next / previous match"; "`Esc` — Close response search bar and clear highlight" |
| Evidence | Response search: `ui/widgets/response_view.py:86`–`95` (`returnPressed` → next, Previous and Next buttons) and `:116`; there is no `F3` or `Shift+F3` binding in `pypost/ui`. `Key_Escape` is handled in three places, none of them the response search: `ui/widgets/code_editor.py:163` (editor completer), `variable_autocomplete_line_edit.py:237` (autocomplete popup), and `mcp_server_headers_table.py:303` (header editor). The editor has no `Tab` block-indent or `Key_Backtab` handler (`code_editor.py:247`), so `Tab` inserts a tab character. `5` Inaccurate claims in `E-2` |
| Audience and impact | Keyboard users press keys that do nothing |
| Remediation direction | Document Enter and the buttons, or implement the keys (a code change outside this audit) |
| Cross-reference | — |
| Owner | `TD-4` |

#### F-P2-007 — `templating.md`: function allow-list omits five functions

| Field | Content |
| --- | --- |
| ID | F-P2-007 |
| Title | `templating.md` says only `urlencode`, `md5`, `base64` are permitted; the catalog has eight functions |
| Severity | P2 (secondary path) |
| Category | Accuracy |
| Location | `doc/user/templating.md:22`–`29` |
| Claim | "Only these names are permitted" followed by three functions |
| Evidence | `_DEFAULT_CATALOG` in `pypost/core/function_registry.py:57`–`66` also has `to_int`, `env`, `to_adf`, `to_json_string`, `to_json`; `environments.md:148`, `:152` already documents `env(...)` |
| Audience and impact | Users believe `env()` and the JSON helpers are rejected; the two user pages contradict each other |
| Remediation direction | List the full catalog with the strict-function note (`to_int`) |
| Cross-reference | — |
| Owner | `TD-4` |

#### F-P2-008 — Headless daemon has only a pointer in the User Guide

| Field | Content |
| --- | --- |
| ID | F-P2-008 |
| Title | The headless daemon (`pypost-daemon`) has only a two-line pointer in the User Guide |
| Severity | P2 (partial coverage; the run command itself is accurate, so `O-2` does not fail) |
| Category | Completeness |
| Location | `doc/user/getting-started.md:55`–`57` |
| Claim | "see [Headless Daemon Mode](../dev/daemon.md) or launch `pypost-daemon` / `python -m pypost.daemon`" |
| Evidence | Entry point `pypost-daemon` (`pyproject.toml` `[project.scripts]`); operational detail (configuration paths, signals, what it starts) exists only in the contributor guide `doc/dev/daemon.md:111`–`200` |
| Audience and impact | Operators who run PyPost headless must read a developer guide to learn which settings and snapshot the daemon uses |
| Remediation direction | Add a user or operator page for daemon operation and index it |
| Cross-reference | `F-P1-003` |
| Owner | `TD-3` |

#### F-P2-009 — `builtin-mcp.md` missing from the User Guide index

| Field | Content |
| --- | --- |
| ID | F-P2-009 |
| Title | `doc/user/builtin-mcp.md` is not listed in the User Guide index |
| Severity | P2 (a guide missing from its index) |
| Category | Completeness |
| Location | `doc/user/README.md` |
| Claim | The index lists the User Guide pages |
| Evidence | `S-6` reachability: indirect only, through `mcp-client.md:69` and `mcp-tools.md:54`; `grep builtin doc/user/README.md doc/README.md` is empty |
| Audience and impact | Users browsing the index do not find the shipped MCP collections |
| Remediation direction | Add the page to the index |
| Cross-reference | — |
| Owner | `TD-3` |

#### F-P2-010 — `21` `doc/dev/` guides missing from the TOC; `17` orphans

| Field | Content |
| --- | --- |
| ID | F-P2-010 |
| Title | `21` of `168` developer guides are missing from `doc/dev/README.md`; `17` files have no inbound link |
| Severity | P2 (a guide missing from its index) |
| Category | Completeness |
| Location | `doc/dev/README.md`; orphan and missing lists in section 4 |
| Claim | `doc/dev/README.md` is the developer documentation hub |
| Evidence | `S-6` `toc_missing` (`21`), `orphans` (`17`); at `8cb04bd1` (`PYPOST-765`) all `55` guides were listed and none has been dropped since, so all `21` were added later |
| Audience and impact | Contributors miss guides such as `mcp.md`, `predefined_collection_library.md`, `variable_autocomplete.md` |
| Remediation direction | Add the guides to the TOC and add a TOC completeness check (part of the gate extension in `TD-6`) |
| Cross-reference | `R-P1-001` (`PYPOST-765`) Partially resolved |
| Owner | `TD-8` |

#### F-P2-011 — `architecture.md`: module counts, tree, and removed symbols

| Field | Content |
| --- | --- |
| ID | F-P2-011 |
| Title | `architecture.md` describes a `141`-module tree with modules and symbols that no longer exist |
| Severity | P2 (secondary-path staleness; architecture reading is onboarding, but no instruction fails) |
| Category | Freshness |
| Location | `doc/dev/architecture.md:9`, `:16`, `:40`–`47`, `:67`, `:72`, `:173`, `:179`, `:196` |
| Claim | "As of 2026-06-12 (141 Python modules)", core `68`, models `6`, ui `65` modules; `core/websocket_client.py`, `websocket_session.py`, `websocket_codecs.py`, `websocket_export.py` ("JSON, NDJSON, CSV"), `websocket_session_slots.py`, `websocket_templating.py`, `websocket_tls.py`, `mcp_websocket_probe.py`; `RequestService._execute_mcp()`; `VariableAware` widgets |
| Evidence | `git ls-files 'pypost/*.py'`: `333` modules (`core` `158`, `models` `12`, `ui` `154` files, `142` `.py`); none of the eight WebSocket core paths exists (the subsystem lives under `core/qt/websocket_session.py` and `ui/widgets/websocket/`); `_execute_mcp` removed by `6f0b83d3` (2026-08-26); `VariableAware` removed by `c6fe19e3` (2026-10-15). The tree also lists `daemon.py` (`PYPOST-1046`), so the "as of" date is not the tree's real date; `:179` names frame codecs "Text, JSON, Binary", the formats are text, json, hex, base64 (`models/websocket.py:13`–`17`) |
| Audience and impact | New contributors build a wrong mental model of the package layout |
| Remediation direction | Regenerate the tree from `git ls-files` or drop exact counts; fix the component list |
| Cross-reference | `DI-6` (`PYPOST-1613` `F-P2-006`); broken anchor `:125` in `F-P2-028` |
| Owner | `TD-8` |

#### F-P2-012 — `presenter_architecture.md`: `HistoryPresenter` never existed

| Field | Content |
| --- | --- |
| ID | F-P2-012 |
| Title | `presenter_architecture.md` documents a `HistoryPresenter` and its module, which never existed |
| Severity | P2 (secondary path) |
| Category | Accuracy |
| Location | `doc/dev/presenter_architecture.md:25`, `:88`, `:173`, `:231`, `:252` |
| Claim | Class diagram `+HistoryPresenter history_panel`; table row `HistoryPresenter` at `pypost/ui/presenters/history_presenter.py` |
| Evidence | No `class HistoryPresenter` in `pypost/` at any commit (`git log -S 'class HistoryPresenter' -- pypost` is empty); the history panel is `ui/widgets/history_panel.py`; snippets also name a signal `request_variable_set_requested` (it is `variable_set_requested`, `ui/main_window_signals.py:59`) and wrong return types (`current_hidden_keys` returns a set, `ui/presenters/env_presenter.py:159`; `widgets` returns a tuple, `mcp_controls_presenter.py:119`) |
| Audience and impact | Contributors look for a presenter that does not exist |
| Remediation direction | Replace with the real history wiring; regenerate the presenter table from `ui/presenters/` |
| Cross-reference | `DI-7`; also `architecture_audit.md:164`, `:233` (`F-P2-017`) |
| Owner | `TD-8` |

#### F-P2-013 — `testability.md`: `mcp_registry` missing, deleted mixins cited

| Field | Content |
| --- | --- |
| ID | F-P2-013 |
| Title | `testability.md` omits `MainWindow(mcp_registry=...)` from the injectable table and cites deleted modules |
| Severity | P2 (secondary path) |
| Category | Freshness |
| Location | `doc/dev/testability.md:342`–`351`, `:136`, `:138`, `:262`, `:281`, `:296`, `:383` |
| Claim | "Injectable dependencies (today)" lists `metrics` … `mcp_manager`; `pypost/core/qt/metrics_tracking_mixin.py`, `metrics_websocket_mixin.py`; class `TestRequestServiceMCP` |
| Evidence | `pypost/ui/main_window.py:60` `mcp_registry: MCPServerRegistry \| None = None` (added by `31bff0ce`, `PYPOST-1044`); the composition prose at `:37`–`39` mentions it but the table does not; the two mixin files and the test class do not exist; `RequestService` has no `mcp_client` parameter (`core/request_service.py:55`–`61`; removed with `_execute_mcp` in `6f0b83d3`); `TestRequestServiceMCP` and `test_startup_refreshes_tree_from_request_manager` were deleted (`8b5956b3`) |
| Audience and impact | Test authors miss the registry seam and look for missing files |
| Remediation direction | Add the parameter row; correct the module and test references |
| Cross-reference | `DI-8`; `D-003` Partially resolved |
| Owner | `TD-8` |

#### F-P2-014 — `websocket_architecture.md`: modules, classes, and metrics never existed

| Field | Content |
| --- | --- |
| ID | F-P2-014 |
| Title | `websocket_architecture.md` describes a module map, classes, and metric names that never existed |
| Severity | P2 (secondary path; contributor guide) |
| Category | Accuracy |
| Location | `doc/dev/websocket_architecture.md:37`–`50`, `:58`–`74`, `:83`, `:86`, `:93`, `:103`, `:112`–`122` |
| Claim | Modules `core/websocket_client.py` … `ui/widgets/websocket_composer.py`; classes `WebSocketProfile`, `WebSocketTransportProtocol`, `WebSocketSession`, `WebSocketStreamBuffer`; metrics `pypost_websocket_*` |
| Evidence | `24` confirmed references (`E-3.2`). Real layout: `pypost/core/qt/websocket_session.py` (`WebSocketSessionController`), `pypost/ui/widgets/websocket/{websocket_tab,stream_view,composer}.py`. The state names (`:58`–`74`) differ from `SessionState` (`core/websocket_session_policy.py:15`–`25`); the buffer setting and default (`:83`) are `ws_session_memory_budget_bytes` `67,108,864` (`models/settings.py:165`); the concurrency default (`:93`) is `8` (`:172`); the probe timeout (`:103`) is `mcp_probe_max_duration_ms` (`models/websocket.py:75`); the real metric names are `websocket_sessions_opened_total` and peers (`core/metrics_registry.py`; names Accurate in `prometheus_monitoring.md`). The guide was added by `92b17a63` (2026-08-23) and never changed |
| Audience and impact | Contributors cannot use the guide to find any WebSocket code; operators copying metric names get nothing |
| Remediation direction | Rewrite from the code or retire in favour of `websocket_session_engine.md` and the other `16` WebSocket guides |
| Cross-reference | `F-P1-006` |
| Owner | `TD-8` |

#### F-P2-015 — `13` references to modules moved into `core/qt/`

| Field | Content |
| --- | --- |
| ID | F-P2-015 |
| Title | Thirteen references to `pypost/core/{metrics,worker,state_manager,environment_storage_gateway}.py`, moved to `core/qt/` |
| Severity | P2 (secondary-path staleness) |
| Category | Freshness |
| Location | `collection_item_delete.md:40`, `collection_item_rename.md:40`, `environment_encryption_at_rest.md:65`, `:66`, `doc/dev/mcp_integration.md:216`, `method_body_autoswitch.md:27`, `request_actions.md:35`, `response_search.md:22`, `template_expression_functions.md:145`, `variable_validation.md:233`, `testing.md:2673` (a link), `state_manager.md:86`, `request_execution.md:199` |
| Claim | The modules live under `pypost/core/` |
| Evidence | Renamed by `34b60ecb` (2026-07-14, `PYPOST-693`) to `pypost/core/qt/metrics.py`, `worker.py`, `state_manager.py`, `environment_storage_gateway.py` (`E-3.2`) |
| Audience and impact | Readers follow paths that do not exist; `testing.md:2673` is a broken link |
| Remediation direction | Replace the paths (mechanical) |
| Cross-reference | `ADR-010` row state (guide refresh, D-9) |
| Owner | `TD-9` |

#### F-P2-016 — References to deleted or never-added test modules

| Field | Content |
| --- | --- |
| ID | F-P2-016 |
| Title | Guides cite test modules that were deleted, split, or never added |
| Severity | P2 (secondary path) |
| Category | Freshness |
| Location | `testing.md:100`, `:1614`–`1616`, `:2605`, `:2639`–`2652`; `parallel_test_runner.md:374`–`375`; `test_audit.md:111`, `:255`, `:273`; `collection_import.md:2200`–`2201` |
| Claim | `tests/test_makefile.py`, `tests/test_makefile_lifecycle.py`, `tests/test_makefile_targets.py`, `tests/test_websocket_{stream,codecs,export,session_slots,templating,client,session,composer,stream_view,tab}.py`, `tests/fixtures/websocket_server.py` |
| Evidence | `067e4207` (2026-08-31) deleted `test_makefile.py`; `64a5ee8b` (2026-10-06) split the lifecycle and targets modules (now `test_makefile_target_filtering.py` and peers); the WebSocket test names never existed (`E-3.2`) |
| Audience and impact | Contributors cannot run or extend the tests the guide names |
| Remediation direction | Point to the current test modules |
| Cross-reference | — |
| Owner | `TD-9` |

#### F-P2-017 — References to removed or renamed classes and helpers

| Field | Content |
| --- | --- |
| ID | F-P2-017 |
| Title | Guides cite classes, helpers, and modules that were removed or renamed |
| Severity | P2 (secondary path) |
| Category | Freshness |
| Location | `mcp.md:45`; `security_audit.md:61`, `:101`; `environment_mcp_signals.md:68`; `predefined_collection_library.md:102`, `:115`, `:372`, `:747`; `websocket_environments_templating_and_masking.md:77`, `:83`, `:241`; `mcp_process_supervisor_evaluation.md:144`; `maintainability_audit.md:300`; `hidden_response_fields.md:363`, `:727`; `json_selector_engine.md:12`, `:77`, `:213`; `template_expression_functions.md:426`, `:696`–`702`; `agent_dialog_settle.md:428`; `collection_import.md:1460`; `websocket_mcp_probe_tool.md:563`; `architecture_audit.md:164`, `:204`, `:207`, `:210`, `:233` |
| Claim | `pypost/core/mcp_server_manager.py`, `GitService`, `WebSocketSecurityPolicy`, `MainWindowSignals`, `pypost.bundled_examples`, `McpServersDialog._populate_table`, `SensitiveTextSanitizer`, `MetricsOTel`, `ProcessWorkerEntrypoint`, `RequestService._execute_mcp`, `ResponseTab`, `TemplateService._VALIDATION_MESSAGES` and `5` private render helpers, `_modal_diag`, `_wait_import`, `pypost/core/testing/scripted_websocket_server.py`, `HistoryPresenter`, `style_manager.py`, `request_sync.py`, `pypost/utils/` |
| Evidence | None resolves in the audit-commit index (`E-3.2`); dated renames where found: `style_manager.py` (`4775dbc8`), `request_sync.py` (`41bfd587`); real names include `OtelMetricsTracker` and `ConnectionSecurityPolicy`. Step 7 removed `websocket_stream_inspector.md:242`: `pypost_ws_stream_match_count` is the widget ID `WS_STREAM_MATCH_COUNT` (`pypost/ui/widget_ids.py:86`), an `R-10` token, not a metric |
| Audience and impact | Readers search for symbols that do not exist |
| Remediation direction | Replace or remove each reference |
| Cross-reference | `PYPOST-1613` audited `architecture_audit.md` content; this finding covers only its stale references |
| Owner | `TD-9` |

#### F-P2-018 — `git_library_service.md:202` claims `-F /dev/null` SSH isolation

| Field | Content |
| --- | --- |
| ID | F-P2-018 |
| Title | `git_library_service.md` claims an isolated `GIT_SSH_COMMAND` with `-F /dev/null` that the code does not set |
| Severity | P2 (refinement 1: false assurance about a security control in a contributor guide not on a primary path) |
| Category | Accuracy |
| Location | `doc/dev/git_library_service.md:201`–`202` |
| Claim | "Constructs an isolated `GIT_SSH_COMMAND`: `ssh -i <key_path> -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -F /dev/null`" |
| Evidence | `pypost/core/git_auth.py:96`–`104`, `:136`: options are `-i`, `IdentitiesOnly=yes`, and `StrictHostKeyChecking=accept-new` or `=no`; no `-F /dev/null`; the `=no` branch is undocumented |
| Audience and impact | Reviewers assume user SSH config is ignored and host checking is never disabled |
| Remediation direction | Make the guide match the code, then re-check after `PYPOST-1628` lands |
| Cross-reference | `DI-9`; Partly covered by `PYPOST-1628` (`PYPOST-1614` TD-2, code only; To Do, `J-36`) |
| Owner | `TD-10` |

#### F-P2-019 — `library_manifest_and_overlay.md` implies encrypted overlay secrets

| Field | Content |
| --- | --- |
| ID | F-P2-019 |
| Title | `library_manifest_and_overlay.md` presents the overlay as secure secret storage with at-rest encryption that production never enables |
| Severity | P2 (refinement 1; contributor guide; not P0 because the guide does not instruct readers to store secrets) |
| Category | Accuracy |
| Location | `doc/dev/library_manifest_and_overlay.md:14`, `:278`–`282` |
| Claim | "Secure local storage for sensitive secrets"; "When configured, sensitive fields in `overlay.secrets` are saved as standard encrypted envelopes" |
| Evidence | Production callers construct `LocalOverlayManager()` without a codec (`pypost/core/library_manager_service.py:50`, `pypost/ui/presenters/library_presenter.py:221`), so secrets are plaintext JSON with `0o600` permissions |
| Audience and impact | Reviewers and the future User Guide page (`F-P1-001`) may promise encryption that does not happen |
| Remediation direction | State the current plaintext behavior; re-check after `PYPOST-1629` lands |
| Cross-reference | `DI-10`; Partly covered by `PYPOST-1629` (code only; To Do, `J-37`) |
| Owner | `TD-10` |

#### F-P2-020 — `mcp_proxy.md:25` claims end-to-end secret sanitization

| Field | Content |
| --- | --- |
| ID | F-P2-020 |
| Title | `mcp_proxy.md` claims end-to-end secret sanitization that the proxy does not apply to responses or activity headers |
| Severity | P2 (refinement 1; not linked from any primary-path document) |
| Category | Accuracy |
| Location | `doc/dev/mcp_proxy.md:25` |
| Claim | "End-to-End Secret Sanitization: … redacted in logs, telemetry, and activity views" |
| Evidence | `PYPOST-1614` `F-P1-006`: `call_tool`, `get_prompt`, `read_resource` return upstream payloads verbatim (`pypost/core/mcp_proxy_server_impl.py:399`–`440`); `_record_proxy_activity` calls `sanitize_proxy_headers` without `extra_secrets` (`:311`) |
| Audience and impact | Reviewers assume proxy responses are redacted |
| Remediation direction | Document the gap until `PYPOST-1631` lands, then re-check |
| Cross-reference | `DI-11`; Partly covered by `PYPOST-1631` (code only; To Do, `J-38`) |
| Owner | `TD-10` |

#### F-P2-021 — `mcp_trust_model.md:77` claims sanitized responses for all MCP surfaces

| Field | Content |
| --- | --- |
| ID | F-P2-021 |
| Title | `mcp_trust_model.md` promises sanitized upstream responses and omits the proxy and WebSocket probe surfaces |
| Severity | P2 (refinement 1; the trust model is not linked from the User Guide or operator MCP page) |
| Category | Accuracy |
| Location | `doc/dev/mcp_trust_model.md:70`–`80` |
| Claim | "Receive **sanitized** upstream response bodies and script logs (PYPOST-703)" |
| Evidence | True for `MCPServerImpl`; not for the proxy (`F-P2-020`) or the WebSocket MCP tools (`PYPOST-1614` `F-P2-006`); the guide does not mention either surface (`grep -i 'proxy\|websocket'` only finds the reverse-proxy advice at `:67`, `:87`) |
| Audience and impact | Readers of the trust model under-estimate what a remote MCP client can receive |
| Remediation direction | Add the proxy and WebSocket surfaces with their current sanitization state |
| Cross-reference | `DI-12`; Partly covered by `PYPOST-1631`; `F-P2-025` |
| Owner | `TD-10` |

#### F-P2-022 — `ADR-002` does not record the daemon root or `mcp_registry` injection

| Field | Content |
| --- | --- |
| ID | F-P2-022 |
| Title | `ADR-002` still describes a single `main.py` composition root |
| Severity | P2 (an ADR row that no longer matches; `A-6` extension, not a replacement) |
| Category | ADR |
| Location | `doc/adr/README.md:13` |
| Claim | "Composition root and dependency injection in `main.py`" |
| Evidence | Second composition root `pypost/daemon.py` (`architecture.md:127`–`131`); `MainWindow(mcp_registry=...)` (`ui/main_window.py:60`); linked guide `testability.md` Drifted (`F-P2-013`) |
| Audience and impact | The decision record omits half of the current composition |
| Remediation direction | Update the record when converting to full records |
| Cross-reference | `F-P1-003` |
| Owner | `TD-1` |

#### F-P2-023 — `ADR-004` does not record the multi-server registry

| Field | Content |
| --- | --- |
| ID | F-P2-023 |
| Title | `ADR-004` describes one threaded MCP server; the code runs a registry of servers |
| Severity | P2 (`A-6` amendment). Only the registry is graded here: process mode is the missing row `F-P1-007`, and the `core/qt` layering is `PYPOST-1613` `F-P1-001` (code) |
| Category | ADR |
| Location | `doc/adr/README.md:15` |
| Claim | "MCP server threading and lifecycle model" |
| Evidence | `MCPServerRegistry` (`31bff0ce`, `PYPOST-1044`; `core/mcp_server_registry.py`); the index row still names a single server lifecycle |
| Audience and impact | Contributors read an outdated lifecycle model |
| Remediation direction | Amend the record with the registry and link `mcp_server_registry.md`; the process-mode record comes from `F-P1-007` |
| Cross-reference | Coordination only with `PYPOST-1613` `F-P1-001` (code layering) |
| Owner | `TD-1` |

#### F-P2-024 — withdrawn (folded into `F-P1-010`)

| Field | Content |
| --- | --- |
| ID | F-P2-024 |
| State | Withdrawn in the rework. The missing OpenTelemetry decision is graded once, as the missing row `F-P1-010`; the `ADR-005` amendment is part of that finding's remediation (tie rule 1: one defect, one grade). The ID is not reused |

#### F-P2-025 — `ADR-007` does not record the upstream MCP proxy surface

| Field | Content |
| --- | --- |
| ID | F-P2-025 |
| Title | `ADR-007` covers `MCPServerImpl` only; the upstream proxy added an inbound surface it does not record |
| Severity | P2 (`A-6` amendment). Only the proxy surface is graded here: standalone execution is the missing row `F-P1-008`, and the guide's sanitization claim is `F-P2-021` |
| Category | ADR |
| Location | `doc/adr/README.md:18` |
| Claim | "MCP inbound trust model" linked to `mcp_trust_model.md` |
| Evidence | `d75b3d34` (`PYPOST-1092`) serves the upstream proxy on the inbound MCP endpoint (`core/mcp_proxy_server_impl.py`); the index row links only `mcp_trust_model.md` |
| Audience and impact | The recorded trust decision understates what an MCP client can reach |
| Remediation direction | Amend the record with the proxy surface and its current sanitization state |
| Cross-reference | Coordination only with `PYPOST-1631` |
| Owner | `TD-2` |

#### F-P2-026 — Links and references into git-ignored `.cursor/` and `.claude/`

| Field | Content |
| --- | --- |
| ID | F-P2-026 |
| Title | `13` links (plus `4` code-span references) in `doc/dev/` point into git-ignored `.cursor/` and `.claude/` |
| Severity | P2 (broken link; the one on the task-workflow step, `setup.md:372`, is graded in `F-P1-002`) |
| Category | Link |
| Location | Links: `testing.md:8`, `:133`, `:1207`, `:2669`; `gui_testing.md:354`, `:509`; `user_guide.md:56`; `tech_debt_inventory.md:83`; `tech_debt_jira_sync.md:11`, `:44`, `:88`, `:103`, `:104`. Code spans: `testing.md:2515`, `:2658`; `user_guide.md:56`; `tech-debt-diff.md:13` |
| Claim | Testing, Markdown, and tech-debt rules live at `.cursor/lsr/*.md` and `.claude/skills/*/SKILL.md` |
| Evidence | `.gitignore:48` (`.cursor`), `:52` (`.claude/`); targets absent from the tree (`E-5.1`) |
| Audience and impact | Readers of the testing and debt guides cannot reach the rules they are told to follow (`O-9` External-dependent) |
| Remediation direction | Commit the referenced rules as `doc/dev/` pages or describe them inline and mark the external source |
| Cross-reference | `F-P1-002` |
| Owner | `TD-5` |

#### F-P2-027 — `3` relative links with the wrong depth

| Field | Content |
| --- | --- |
| ID | F-P2-027 |
| Title | Three relative links resolve one directory too shallow |
| Severity | P2 (broken link) |
| Category | Link |
| Location | `doc/dev/licensing.md:5` (`../LICENSE`); `doc/dev/tech-debt/PYPOST-40.md:13` (`../../ai-tasks/PYPOST-167/70-dev-docs.md`); `ai-tasks/00-tech-debt-consolidated.md:1573` (`doc/dev/README.md`) |
| Claim | The targets resolve |
| Evidence | The files exist at `LICENSE`, `ai-tasks/PYPOST-167/70-dev-docs.md`, and `doc/dev/README.md`, one level up from where the links resolve |
| Audience and impact | Dead links in the licensing guide and the debt ledger |
| Remediation direction | Fix the depth; the gate extension (`F-P2-031`) prevents recurrence |
| Cross-reference | — |
| Owner | `TD-6` |

#### F-P2-028 — `5` broken anchors in `doc/dev/`

| Field | Content |
| --- | --- |
| ID | F-P2-028 |
| Title | Five cross-document anchors in `doc/dev/` point at headings that do not exist |
| Severity | P2 (broken anchor) |
| Category | Link |
| Location | `architecture.md:125`; `jira_mcp_path_freshness.md:102`, `:104`; `doc/dev/mcp_integration.md:853`; `mcp_process_isolation.md:1079` |
| Claim | Anchors `#executive-summary`, `#history-recording-by-entry-point`, `#cancellation`, and two in `jira_mcp_path_freshness.md` |
| Evidence | Neither the GitHub slug nor the repository slugify matches a heading in the target (`E-5.2`) |
| Audience and impact | Links land at the top of the target instead of the section |
| Remediation direction | Point at existing headings |
| Cross-reference | — |
| Owner | `TD-6` |

#### F-P2-029 — Broken anchor in `doc/prometheus_monitoring.md:182`

| Field | Content |
| --- | --- |
| ID | F-P2-029 |
| Title | The operator metrics guide links to a missing `#connect-agent` anchor |
| Severity | P2 (broken anchor; a "see also" link, so the scraping steps do not fail) |
| Category | Link |
| Location | `doc/prometheus_monitoring.md:182` |
| Claim | `mcp_integration.md#connect-agent` |
| Evidence | `doc/mcp_integration.md` has "3. **Connect Agent**" as a list item, not a heading |
| Audience and impact | Operators land at the top of the MCP page |
| Remediation direction | Link an existing heading |
| Cross-reference | Coordination only with `PYPOST-1667` (metric drift in the same document) |
| Owner | `TD-6` |

#### F-P2-030 — `418` absolute `file://` links in `20` guides

| Field | Content |
| --- | --- |
| ID | F-P2-030 |
| Title | `418` links in `20` developer guides use `file:///home/src/...` |
| Severity | P2 (refinement 2: one aggregated finding) |
| Category | Link |
| Location | `20` files listed in section 10.3 and `E-5.3` (`366` lines) |
| Claim | Links to source files |
| Evidence | `414` targets are tracked, so the links work only in one checkout at `/home/src`; `2` targets are untracked (`presenter_architecture.md:88`, `websocket_mcp_probe_tool.md:563`) |
| Audience and impact | The links are dead on GitHub and in any other clone |
| Remediation direction | Convert to repository-relative links; add a gate rule that rejects `file://` |
| Cross-reference | — |
| Owner | `TD-6` |

#### F-P2-031 — Markdown gates exclude `185` files

| Field | Content |
| --- | --- |
| ID | F-P2-031 |
| Title | The format and link gates cover `17` and `19` files; `doc/dev/`, `doc/adr/`, operator documents, and `AGENTS.md` are not checked |
| Severity | P2 (gate coverage gap; one combined finding because one change closes both classes) |
| Category | Lint |
| Location | `scripts/lint_user_docs.py:19`–`21`; `scripts/check_user_docs_links.py:17`–`22`; `Makefile:227`–`232`, `:242`–`243`; `.github/workflows/test.yml:132`–`136` |
| Claim | `make lint` "Check production/tests and documentation" (`Makefile:240`) |
| Evidence | Gate coverage matrix (10.4); every broken link, anchor, and lint violation in this report sits in an ungated file |
| Audience and impact | Breakage in `185` files is invisible to CI |
| Remediation direction | Extend both scripts to all inventory areas with a committed baseline for legacy lint, then shrink it |
| Cross-reference | `PYPOST-1635` (CI parity for other targets) |
| Owner | `TD-6` |

#### F-P2-032 — Verifier does not recognize `574` closed roadmaps

| Field | Content |
| --- | --- |
| ID | F-P2-032 |
| Title | `make verify-ai-tasks` treats `574` closed roadmaps as incomplete, hiding `159` folders with missing artifacts |
| Severity | P2 (verifier gap; refinement 3 for unrecognized shapes) |
| Category | Artifact drift |
| Location | `scripts/verify_ai_task_artifacts.py:42`–`69`; `doc/dev/ai_task_artifacts_verification.md:8`, `:46`–`47` |
| Claim | The verifier "enforces that completed task folders … contain all mandatory workflow artifacts" (`ai_task_artifacts_verification.md:5`) |
| Evidence | Shapes (11.2): `566` seven-step, `4` nonstandard, `3` partial, `1` other are closed but unrecognized; `159` would report missing files (`E-6.2`) |
| Audience and impact | Maintainers believe all closed folders are complete |
| Remediation direction | Recognize the legacy shapes and grandfather their gaps explicitly in the baseline, or document the exclusion |
| Cross-reference | — |
| Owner | `TD-11` |

#### F-P2-033 — Audit-file rule limited to `PYPOST-684`–`689`

| Field | Content |
| --- | --- |
| ID | F-P2-033 |
| Title | The `30-audit-report.md` requirement is hard-coded to six audit tasks that the verifier never sees as complete |
| Severity | P2 (verifier gap) |
| Category | Artifact drift |
| Location | `scripts/verify_ai_task_artifacts.py:40`; `doc/dev/ai_task_artifacts_verification.md:57` |
| Claim | "Code Audit Task `PYPOST-684` .. `PYPOST-689`: standard files + `30-audit-report.md`" |
| Evidence | `684`–`689` are seven-step (rule never fires); `PYPOST-690`, `691`, `1613`–`1619` are audits outside the rule (`E-6.3`) |
| Audience and impact | A future audit could close without its report |
| Remediation direction | Derive audit tasks from a marker (label or roadmap metadata) |
| Cross-reference | — |
| Owner | `TD-11` |

#### F-P2-034 — Documents claim CI runs `verify-ai-tasks` or `make check`

| Field | Content |
| --- | --- |
| ID | F-P2-034 |
| Title | Four documents say CI runs the artifact check or `make check`; CI runs neither |
| Severity | P2 (gate claim false; secondary to the workflow itself) |
| Category | Artifact drift |
| Location | `doc/dev/setup.md:424`; `doc/dev/ai_task_artifacts_verification.md:5`; `doc/dev/static_type_checking.md:416` (Covered by `PYPOST-1657`); `doc/dev/mcp_process_isolation.md:952` |
| Claim | "**CI enforcement (PYPOST-816):** `make verify-ai-tasks` … fails when required files are missing"; "an automated quality gate in the CI"; "CI runs `make check`" (two documents) |
| Evidence | `.github/workflows/test.yml` steps (`:132`–`136` lint, `:140` raw pytest, GUI batch, log audits) never call `verify-ai-tasks` or `make check`; only `make check` runs the artifact check (`Makefile:251`). All `4` are the Inaccurate gate flags in `E-9`. `static_type_checking.md:416` is also listed by `PYPOST-1616` TD-12 (`PYPOST-1616/30-audit-report.md:560`, with `:421`) and is Covered by `PYPOST-1657` (open, Step 7): this item fixes the other three documents and coordinates on `:416` |
| Audience and impact | Contributors rely on CI to catch missing artifacts |
| Remediation direction | Add the target to CI or correct the three uncovered documents; leave `static_type_checking.md` to `PYPOST-1657` |
| Cross-reference | `R-P2-006` (`PYPOST-772`) residual; coordination with `PYPOST-1635` |
| Owner | `TD-11` |

#### F-P2-035 — `architecture.md` calls the post-request script runner a sandbox

| Field | Content |
| --- | --- |
| ID | F-P2-035 |
| Title | `architecture.md` describes `ScriptExecutor` as a sandbox; scripts run with full Python builtins |
| Severity | P2 (security-assurance statement false on a secondary path; not P1 because no step tells a reader to run untrusted scripts) |
| Category | Accuracy |
| Location | `doc/dev/architecture.md:23`, `:154` |
| Claim | "Post-request Python script sandbox"; "Runs user-defined Python scripts in a sandboxed environment" |
| Evidence | `core/script_executor.py:85`, `:92`: `exec(script, {}, local_scope)`; an empty globals dict gets the full `__builtins__`, so scripts can import modules and touch the file system |
| Audience and impact | Contributors and reviewers judge imported collections as safe to run |
| Remediation direction | State the current trust model (in-process, full builtins) until the code changes |
| Cross-reference | Partly covered (code only) by `PYPOST-1627` (`PYPOST-1614` TD-1, `F-P0-001`) |
| Owner | `TD-10` |

#### F-P2-036 — `mcp_proxy.md` reference sections do not match the proxy code

| Field | Content |
| --- | --- |
| ID | F-P2-036 |
| Title | `mcp_proxy.md` documents a forwarded call, a method, configuration defaults, and log events that do not exist |
| Severity | P2 (contributor reference wrong on several points; the proxy is a secondary path) |
| Category | Accuracy |
| Location | `doc/dev/mcp_proxy.md:19`, `:106`, `:113`, `:210`–`221`, `:320`–`324` |
| Claim | `list_resource_templates` is forwarded; `update_proxy_environment(env_vars, hidden_keys)`; configuration table defaults; error-map log events |
| Evidence | No `list_resource_templates` handler (`core/mcp_proxy_server_impl.py:391`–`435`); the registry calls `runner.update_variables` (`core/mcp_server_registry.py:973`); `id` is required, `name` defaults to `None`, `port` has no default and `ge=1024`, `enabled` defaults to `False` (`models/settings.py:73`–`88`; changed by `f4e53847`, 2026-11-07), and the `library_*` fields are missing; the `mcp_proxy_upstream_*` events and client messages do not exist (`mcp_proxy_server_impl.py:245`, `:251`, `:277`) |
| Audience and impact | Contributors extending the proxy follow a wrong API and wrong defaults |
| Remediation direction | Regenerate the reference sections from the code |
| Cross-reference | `F-P2-020` (same guide, sanitization claim) |
| Owner | `TD-10` |

#### F-P2-037 — `sensitive_data_masking_policy.md`: header heuristic is not always applied

| Field | Content |
| --- | --- |
| ID | F-P2-037 |
| Title | The masking guide says every header gets the name heuristic; the code skips it when hidden keys exist |
| Severity | P2 (security-assurance statement false on a secondary path) |
| Category | Accuracy |
| Location | `doc/dev/sensitive_data_masking_policy.md:46`–`47` |
| Claim | "After rendering, URL/body text and all headers are sanitized: Sensitive header names … → `***`" |
| Evidence | `build_history_safe_fields` calls `sanitize_headers` only when `hidden_keys` is empty (`core/sensitive_data_masking_policy.py:71`–`79`) |
| Audience and impact | Contributors assume an `Authorization` header is always masked in history |
| Remediation direction | Describe the current branch; re-check after `PYPOST-1632` lands |
| Cross-reference | Partly covered (code only) by `PYPOST-1632` (`PYPOST-1614` TD-6, `F-P1-005`); `ADR-006` row (9.1) |
| Owner | `TD-10` |

#### F-P2-038 — `examples/README.md` gives a Library Manager shortcut that does not exist

| Field | Content |
| --- | --- |
| ID | F-P2-038 (formerly `F-P3-003`) |
| Title | `examples/README.md` tells readers to press `Ctrl+Shift+L` for the Library Manager; there is no such binding |
| Severity | P2 (raised from P3 in the rework: the line is the first instruction of the examples entry document, and the shortcut does nothing) |
| Category | Accuracy |
| Location | `examples/README.md:7` |
| Claim | "Library Manager (`Ctrl+Shift+L` or **File → Library Manager...**)" |
| Evidence | The action has no `setShortcut` (`ui/main_window.py:225`–`226`); no binding in the hotkey setup (`main_window.py:229`–`348`); `git log -S 'Ctrl+Shift+L' -- pypost` is empty |
| Audience and impact | New users try the shortcut first and conclude the feature is missing |
| Remediation direction | Remove the shortcut or add the binding (a code change outside this audit) |
| Cross-reference | `F-P1-001` (no Library Manager page) |
| Owner | `TD-3` |

#### F-P2-039 — `mcp-client.md` says saved profiles are not yet persisted

| Field | Content |
| --- | --- |
| ID | F-P2-039 |
| Title | `mcp-client.md` tells readers MCP Client profiles cannot be saved yet; saving shipped |
| Severity | P2 (secondary path; the reader skips a working feature) |
| Category | Accuracy |
| Location | `doc/user/mcp-client.md:25`–`27` |
| Claim | "Saved MCP Client profiles in Collections (when available) … Until collection persistence ships, use a blank MCP Client tab" |
| Evidence | Save and open shipped in `01a84600` (2026-08-27, `PYPOST-1172`): `ui/mcp_client_save_orchestrator.py:154`; collection rows and callbacks in `ui/presenters/collection_tree_actions.py:52`–`56` |
| Audience and impact | Users re-create MCP Client tabs by hand |
| Remediation direction | Document saving and reopening MCP Client profiles |
| Cross-reference | `F-P3-043` (developer guide omits the same rows) |
| Owner | `TD-4` |

#### F-P2-040 — `settings.md` says exports contain decrypted secrets

| Field | Content |
| --- | --- |
| ID | F-P2-040 |
| Title | `settings.md` says environment export files contain decrypted secret values; with encryption on they contain envelopes |
| Severity | P2 (security-relevant statement wrong; the export itself is a secondary path) |
| Category | Accuracy |
| Location | `doc/user/settings.md:88` |
| Claim | "export files contain decrypted secret values" |
| Evidence | Export serializes the stored records (`core/environment_export.py:96`): plaintext when encryption is off, encrypted envelopes when it is on; `environments.md:92`–`96`, the page it links to, states this correctly |
| Audience and impact | Users over- or under-protect exported files |
| Remediation direction | Align the warning with `environments.md` |
| Cross-reference | `F-P2-002` (same section) |
| Owner | `TD-4` |

### 14.4 P3 findings (one row per finding, D-6)

Lint findings (`F-P3-013`–`F-P3-030`) share one claim, impact, and remediation: the files break
the repository Markdown rules (`lsr-markdown`, `scripts/lint_user_docs.py`) that only the User
Guide enforces; readability and diff noise suffer; fix when the area is added to the gate
(`F-P2-031`), with a baseline first. Per-file counts are in `E-4`.

| ID | Title | Severity reason | Category | Location | Claim | Evidence | Impact | Remediation | Cross-reference | Owner |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `F-P3-001` | `environments.md` names the MCP checkbox "Enable MCP Server" | hygiene: label recognizable | Accuracy | `doc/user/environments.md:12` | "**Enable MCP Server** toggle" | label `Enable MCP (Model Context Protocol)` (`core/environment_messages.py:51`, used at `ui/widgets/environments/environment_variables_widget.py:100`) | minor search friction | use the real label | `F-P3-002` | `TD-4` |
| `F-P3-002` | `doc/mcp_integration.md` names the MCP checkbox "Enable MCP Server" | hygiene | Accuracy | `doc/mcp_integration.md:73`–`74` | "still has **Enable MCP Server** selected" | as `F-P3-001` | minor | use the real label | `F-P3-001` | `TD-4` |
| `F-P3-003` | Raised to P2 in the rework: see `F-P2-038` | — | — | `examples/README.md:7` | — | — | — | — | `F-P2-038` | — |
| `F-P3-004` | `solid_audit.md` baseline column contradicts its own refresh note | hygiene: caps still hold | Freshness | `doc/dev/solid_audit.md:62`–`63`, `:115` | baseline `445` file / `398` class LOC | `:115` records `462` / `414`; `pypost/ui/main_window.py` has `462` lines | readers compare against stale numbers | update the table | `R-P2-002` (`PYPOST-768`) residual | `TD-9` |
| `F-P3-005` | ADR index metadata incomplete | hygiene | ADR | `doc/adr/README.md:19`–`21`, `:25`–`27`; `doc/dev/architecture.md` | "Append a row … with links to both artifacts" | `ADR-008`–`ADR-010` have no Jira key; no row links an `ai-tasks/<ID>/20-architecture.md`; `architecture.md` does not link the index (asked by `R-P1-002`) | provenance lost | add task links and the back-link when converting to full records | `R-P1-002` (`PYPOST-766`) residual | `TD-1` |
| `F-P3-006` | `27` anchors resolve on GitHub but not with the repository slugify | hygiene: links work on GitHub | Link | `17` files, list in `E-5.2` (for example `doc/dev/README.md` `2`, `testing.md` `5`) | anchors with punctuation or emphasis in headings | GitHub slug matches, `md.py` repository slugify does not | a future repository link check would report them | normalize headings or anchors before extending the gate | `F-P2-031` | `TD-6` |
| `F-P3-007` | Code Audit hub omits the second-round audit reports | hygiene | Completeness | `doc/dev/documentation_audit.md:35`–`47` | hub of audit summaries and full reports | "Full report" column links only `PYPOST-684`–`691` and `40`; `PYPOST-1613`–`1618` reports are not linked although their summaries were updated | readers miss current reports | Step 8 rewrite of the hub | `R-P2-001` (`PYPOST-767`) residual | Step 8 refresh |
| `F-P3-008` | `solid_audit.md` has no "Related Audits" footer | hygiene | Completeness | `doc/dev/solid_audit.md` | every `*_audit.md` links its siblings | `8` of `9` audit summaries have the footer | inconsistent navigation | add the footer | `R-P2-001`, `R-P3-003` (`PYPOST-767`, `775`) residual | `TD-9` |
| `F-P3-009` | `builtin-mcp.md` has no developer-guide cross-link | hygiene | Completeness | `doc/user/builtin-mcp.md` | user and developer MCP guides cross-link | `mcp-tools.md`, `mcp-client.md` link developer pages; `builtin-mcp.md` does not (the reverse link exists at `predefined_collection_library.md:636`) | one-way navigation | add a "See also" link | `R-P3-002` (`PYPOST-774`) residual | `TD-3` |
| `F-P3-010` | Inline Jira URLs returned to audit summaries | hygiene: convention | Freshness | `security_audit.md` (`52`), `architecture_audit.md` (`30`), `observability_audit.md` (`88`), `performance_audit.md` (`66`), `test_audit.md` (`35`), `maintainability_audit.md` (`32`) | `PYPOST-769` chose "link `60-tech-debt.md` only" | at `51910393` `security_audit.md` had `0`, `architecture_audit.md` `5` | the agreed pattern is not followed | decide the pattern again and record it in `documentation_audit.md` | `R-P2-003` (`PYPOST-769`) Regressed | `TD-9` |
| `F-P3-011` | `70-dev-docs.md` documented as retired but still produced | hygiene | Artifact drift | `ai_task_artifacts_verification.md:61`; `setup.md:387`–`389` | "The obsolete `70-dev-docs.md` task-local file is retired" | `ai-tasks/PYPOST-1613`–`1618/70-dev-docs.md` exist | conflicting convention | state whether audits keep it | `R-P2-006` residual | `TD-11` |
| `F-P3-012` | Baseline refresh documented as a raw `python` command | hygiene | Artifact drift | `setup.md:426`; `ai_task_artifacts_verification.md:100`, `:170` | `python scripts/verify_ai_task_artifacts.py --update-baseline` | `AGENTS.md:17` forbids raw tools; no Make target wraps the flag | agents must break a rule to follow the doc | add a Make target or document the exception | — | `TD-11` |
| `F-P3-013` | `doc/adr/` long lines | hygiene | Lint | `doc/adr/README.md` | — | `L-1` `10` (table rows) | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-014` | `doc/dev/` long lines | hygiene | Lint | `131` files | — | `L-1` `3,266` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-015` | `doc/dev/` trailing whitespace | hygiene | Lint | `13` files (most in `hotkeys.md` `16`) | — | `L-2` `61` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-016` | `doc/dev/` non-`-` bullets | hygiene | Lint | `mcp_integration.md` (`87`), `gui_testing.md`, `mcp_client_draft_tab.md` | — | `L-5` `89` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-017` | `doc/dev/` heading level skip | hygiene | Lint | `setup.md:376` | — | `X-1` `1` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-018` | `doc/dev/` headings without blank lines | hygiene | Lint | `20` files | — | `X-3` `175` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-019` | `doc/dev/` fences without blank lines | hygiene | Lint | `11` files (`28`) plus `21` files inside lists (`137`) | — | `X-4` `28` + `137` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-020` | `doc/dev/` tables without blank lines | hygiene | Lint | `ui_actions.md:157`, `ui_identity.md:24`, `ui_wait.md:158` | — | `X-5` `3` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-021` | `doc/dev/` fences without a language | hygiene | Lint | `20` files | — | `X-6` `28` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-022` | `doc/dev/tech-debt/` long lines | hygiene | Lint | `4` files | — | `L-1` `12` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-023` | `doc/dev/tech-debt/` headings without blank lines | hygiene | Lint | `PYPOST-11.md`, `PYPOST-21.md`, `PYPOST-25.md` | — | `X-3` `10` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-024` | Operator documents long lines | hygiene | Lint | `prometheus_monitoring.md` (`36`), `mcp_integration.md` (`7`) | — | `L-1` `43` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-025` | Operator documents trailing whitespace | hygiene | Lint | `doc/prometheus_monitoring.md:132` | — | `L-2` `1` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-026` | Operator documents fences without a language | hygiene | Lint | `doc/mcp_integration.md` (`2`, for example `:34`) | — | `X-6` `2` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-027` | Other-area long lines | hygiene | Lint | `ai-tasks/00-tech-debt-consolidated.md` (`957`), `examples/README.md` (`10`), `tests/fixtures/legacy_collections/README.md` (`3`) | — | `L-1` `970` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-028` | `AGENTS.md` long lines | hygiene | Lint | `AGENTS.md:9`, `:12`, `:13`, `:17` | — | `L-1` `4` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-029` | `README.md` uses `*` bullets | hygiene | Lint | `README.md` (`21` lines) | — | `L-5` `21` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-030` | `README.md` fences without blank lines | hygiene | Lint | `README.md` (`1` plus `4` in lists) | — | `X-4` `1` + `4` | see note | see note | `F-P2-031` | `TD-7` |
| `F-P3-031` | `daemon.md` diagrams name a CLI, a class, and a transport that do not exist | hygiene | Accuracy | `doc/dev/daemon.md:28`, `:50`, `:52` | "CLI: pypost-agent"; "DaemonStorage"; "MCPServerManager (Uvicorn / Stdio tools)" | entry point is `pypost-agent-ui-mcp` (`pyproject.toml:49`; `daemon.md:141` itself is correct); daemon storage is module functions (`core/daemon_storage.py:47`–`122`); `pypost/core` has no stdio transport, endpoints are Streamable HTTP and legacy SSE (`core/metrics_server.py:166`–`167`), stdio exists only in the agent UI sidecar (`agent/ui_actions_mcp.py:21`) | minor confusion | fix the three labels | — | `TD-8` |
| `F-P3-032` | Raw `pytest` and `python` commands in contributor guides | hygiene: commands work, they break the Make-only rule | Convention | `testing.md` (`20` lines, for example `:353`, `:576`, `:2353`); `environment_storage_async.md:257`, `:329`; `sensitive_data_masking_policy.md:72`, `:103`, `:118`, `:124`; `mcp_process_isolation.md:918`–`919`, `:946`; `tech_debt_inventory.md:13`, `:67`, `:68`, `:74`; `tech_debt_jira_sync.md:69` | run `pytest …` / `python3 scripts/…` | `AGENTS.md:15`–`17` requires `make` targets; `make test PYTEST_ARGS=…` exists (`Makefile`) | agents must break a rule to follow the doc | use `make test PYTEST_ARGS=…` or add targets | `F-P3-012` | `TD-11` |
| `F-P3-033` | `tech_debt_inventory.md` names the wrong workflow step | hygiene | Convention | `doc/dev/tech_debt_inventory.md:5` | "steps 6 record technical debt" | tech debt is Step 7 (`60-tech-debt.md`, `td-60-tech-debt`) | minor confusion | fix the step number | — | `TD-11` |
| `F-P3-034` | `documentation_audit.md` states the `PYPOST-690` snapshot in the present tense | hygiene: the page is the audit hub | Freshness | `doc/dev/documentation_audit.md:17`–`20`, `:27`–`28`, `:53`–`57`, `:73`, `:77`, `:90`–`93` | "No `doc/adr/`"; counts `60` / `141` / `595` | ADR index exists; now `176` / `333` / `1,315` tracked; `4` Inaccurate count flags (`E-9`) | readers take old numbers as current | label the snapshot as `PYPOST-690` baseline | `F-P3-007` | Step 8 refresh |
| `F-P3-035` | Masking guide describes a masked re-render that no longer happens | hygiene: the outcome (redaction) holds | Accuracy | `doc/dev/sensitive_data_masking_policy.md:7`, `:44`–`45` | the policy renders a masked copy | since `bda19ecc` transport-resolved fields are redacted by value (`core/request_service.py:257`–`262`; `core/sensitive_data_masking_policy.py:28`–`33`, `:71`–`75`) | wrong mental model | describe redaction by value | `F-P2-037`, `F-P3-037` | `TD-10` |
| `F-P3-036` | Masking guide cites a renamed test | hygiene | Freshness | `doc/dev/sensitive_data_masking_policy.md:83` | `test_history_stores_raw_template_when_no_template_service` | renamed `test_history_uses_resolved_url_without_injected_template_service` (`tests/test_request_service.py:240`) | dead pointer | update the name | `F-P2-016` | `TD-10` |
| `F-P3-037` | `request_execution.md` says hidden-key history is re-rendered | hygiene | Accuracy | `doc/dev/request_execution.md:51`–`52` | history re-renders with masked values | redaction by value when resolved fields exist (`core/sensitive_data_masking_policy.py:28`–`33`, `:71`–`75`) | wrong mental model | align with the masking guide | `F-P3-035` | `TD-9` |
| `F-P3-038` | `request_execution.md` says the MCP Client tab records history | hygiene | Accuracy | `doc/dev/request_execution.md:63` | outbound MCP Client calls are recorded | no history call in `ui/presenters/mcp_client_presenter.py` or `mcp_client_worker.py`; contradicts the guide's own `:31`–`33` | contributors expect entries | correct the table | — | `TD-9` |
| `F-P3-039` | `solid_audit.md` says `RequestService` creates an MCP client | hygiene | Freshness | `doc/dev/solid_audit.md:22`–`23` | `RequestService` builds the MCP client | removed with `_execute_mcp` (`6f0b83d3`, 2026-08-26) | stale design note | remove the sentence | `F-P2-013` | `TD-9` |
| `F-P3-040` | `environment_storage_async.md` startup snippet shows a removed branch | hygiene | Freshness | `doc/dev/environment_storage_async.md:136`–`148`, `:202`–`204` | unencrypted path restores tabs immediately | since `8b5956b3` (2026-07-14) `MainWindow` waits for `collections_loaded` and `environments_loaded` (`ui/main_window.py:154`–`160`) | wrong startup model | update the snippet | — | `TD-9` |
| `F-P3-041` | `template_service.md` allow-list lists five functions | hygiene | Accuracy | `doc/dev/template_service.md:45` | five allowed functions | catalog has `8` (`to_adf`, `to_json_string`, `to_json` missing; `core/function_registry.py:57`–`66`) | incomplete reference | list all eight | `F-P2-007` | `TD-9` |
| `F-P3-042` | `template_service.md` says `RequestService` calls `render_string` | hygiene | Freshness | `doc/dev/template_service.md:14`, `:60`, `:63` | `RequestService` renders via `render_string` | no call in `core/request_service.py`; HTTP rendering is `HTTPClient._render_request_field` (`core/http_client.py:103`–`172`) | wrong call graph | update the flow | `ADR-008` row (9.1) | `TD-9` |
| `F-P3-043` | `collection_tree_actions.md` omits MCP Client rows | hygiene | Completeness | `doc/dev/collection_tree_actions.md:5`–`9`, `:78`–`82`, `:149`–`161` | menus for request and WebSocket rows | MCP Client rows and three callbacks (`ui/presenters/collection_tree_actions.py:52`–`56`, `:111`–`160`), added by `01a84600` before the guide's last change | incomplete reference | add the rows | `F-P2-039` | `TD-9` |
| `F-P3-044` | `library_manager_ui.md` puts the connection registry in the config directory | hygiene: `:304` is correct | Accuracy | `doc/dev/library_manager_ui.md:76`–`77` | registry in the PyPost configuration directory | default `~/.pypost/library_connections.json` (`core/library_connection_store.py:23`), not `user_config_dir` (`core/config_manager.py:9`) | wrong path | fix the path | — | `TD-9` |
| `F-P3-045` | `git_library_service.md` operation lists omit commit and push | hygiene | Completeness | `doc/dev/git_library_service.md:12`, `:54`, `:137` | list of Git operations | `GitOperationType.COMMIT`, `PUSH` (`models/git_library.py:85`–`86`); `commit`, `push`, `commit_at`, `push_at` (`core/git_service.py:946`, `:1027`, `:1125`, `:1144`) | incomplete reference | add the operations | `F-P2-018` | `TD-9` |
| `F-P3-046` | `setup.md` describes `make check`, `test-slow`, and the CI composite wrongly | hygiene | Accuracy | `doc/dev/setup.md:300`, `:343`, `:358`–`360`, `:437` | `make check` = lint + fast tests; `test-slow` = install smoke; composite used by three jobs | `check` also runs `verify-ai-tasks` (`Makefile:251`); `test-slow` runs slow tests and `check-package-data` (`Makefile:183`–`185`); four jobs use the composite (`.github/workflows/test.yml:27`) | wrong expectations of the gate | correct the descriptions | `F-P2-034` | `TD-11` |
| `F-P3-047` | `agent_ui_actions_mcp.md` test count and residual list disagree | hygiene | Accuracy | `doc/dev/agent_ui_actions_mcp.md:453`, `:472`, `:501`–`505` | "eleven attach tests"; protocol-version reject is a manual check | `12` tests in `tests/test_agent_ui_attach.py` (incl. `:53`); the guide's own table calls the reject automated | minor confusion | fix the count and list | — | `TD-9` |
| `F-P3-048` | `mcp_concurrent_multiserver.md` snippet calls a non-existent method | hygiene | Accuracy | `doc/dev/mcp_concurrent_multiserver.md:225` | `manager.set_secret_supplier(...)` | method is `set_hidden_keys_supplier` (`core/qt/mcp_server.py:111`) | copy-paste fails | rename | `F-P2-030` (same guide) | `TD-9` |
| `F-P3-049` | `user_guide.md` topic set and mapping table are incomplete | hygiene | Completeness | `doc/dev/user_guide.md:33`–`46`, `:92`–`104`, `:109` | fixed set of `12` topics; example port `8000` | the index has `14` (WebSocket and MCP Client, `doc/user/README.md:27`–`28`) with no mapping rows; no runtime default is `8000` (`mcp_port` `1080`, `models/settings.py:139`) | maintainers miss two pages | add the topics and rows | `F-P2-026` (`:56`) | `TD-3` |
| `F-P3-050` | `mcp_process_isolation.md` names, intervals, and messages differ from the code | hygiene | Accuracy | `doc/dev/mcp_process_isolation.md:122`, `:417`, `:551`, `:559`, `:1028` | `_handle_worker_message`; `100 ms` poll; restart message text; "7 acceptance criteria" | dispatcher `_apply_ipc_message` (`core/mcp_process_supervisor.py:623`); loop `50 ms` (`:745`; the guide says `50 ms` at `:744`); message "Restarting after unexpected exit (attempt N/M, delay Xs)" (`core/mcp_server_registry.py:1590`–`1593`); `8` criteria listed; `default_worker_rss_estimate_mb` is documented "(`> 0.0`)", the field is `ge=0.0` (`models/settings.py:21`) | minor confusion | fix the five lines | `F-P2-034` (`:952`) | `TD-9` |
| `F-P3-051` | Developer `mcp_integration.md` has stale anchors, names, and status notes | hygiene | Freshness | `doc/dev/mcp_integration.md:140`, `:142`, `:181`, `:299`, `:556`, `:915`–`916`, `:1099`, `:1194`–`1197`, `:1217`–`1218` | line anchors; `qt/metrics.py` implements `track_*`; config field list; EnvPresenter cache; MCP-TM-7/8 "remain" | `main_window.py:107`/`142`/`166` are now `:112`/`:146`/`:184`, `main_window_signals.py:18`/`21`/`31` now `:38`/`:45`/`:77`; implementer `core/qt/metrics_tracking.py`; fields `library_*`, `server_type`, `upstream_*`, `headers`, `timeout` missing (`models/settings.py:73`–`89`); no `_current_variables` (`ui/presenters/env_presenter.py:84`); MCP-TM-7/8 shipped (`01a84600`, `67823a8e`; `mcp_clients` in `models/models.py:150`) | contributors follow stale pointers | refresh the sections | `F-P2-015` (`:216`), `F-P2-028` (`:853`) | `TD-9` |
| `F-P3-052` | `testing.md` examples, counts, and CI description drifted | hygiene | Freshness | `doc/dev/testing.md:16`, `:65`, `:1219`, `:1392`–`1398`, `:1596`–`1607`, `:1619`, `:2109`, `:2214`–`2223`, `:2236`, `:2550` | see Evidence | imports a non-existent `pypost.core.config.Config`; marker table omits `live_jira` (`pyproject.toml:104`); `fail_under = 70` is in `[tool.coverage.report]` (`pyproject.toml:116`), not `addopts`, CI reads it (`test.yml:186`–`196`), text says "60% reached"; "7 files" lists `9`; "three jobs" vs four; cache key lists `5` files vs `7` (`test.yml:117`–`124`); `check-lock-dev` uv pinned `0.11.31`, not latest; log allowlist baseline `165` vs `195` (`tests/expected_log_allowlist.yaml:7`); `make test-slow` is called the Makefile install smoke (`:16`, `:65`), it runs every `-m slow` test (`13` modules) and depends on `check-package-data` (`Makefile:183`–`185`) | contributors copy wrong examples | refresh each passage | `F-P2-015`, `F-P2-016`, `F-P2-026` (same guide) | `TD-9` |
| `F-P3-053` | Stale size figures presented as current | hygiene | Freshness | `doc/dev/architecture_audit.md:85`; `mcp_client_draft_tab.md:839`, `:842`; `websocket_draft_tab.md:345`, `:349` | `55` modules over `250` LOC; "Current snapshot" `1039`/`1165` lines | recompute: `87` modules (`75` not in `FILE_CAPS`); `ui/presenters/tabs_presenter.py` has `1,080` lines | readers trust old sizes | label as dated or remove | — | `TD-9` |
| `F-P3-054` | `examples/README.md` Jira tool count is `22`, the collection has `23` | hygiene | Accuracy | `examples/README.md:18`, `:136` | "22 REST tools"; the Included table lists every tool | `23` requests, all `expose_as_mcp` (the `requests` array from `examples/collections/jira_mcp.json:32`; count: `python3 -c 'import json; r=json.load(open("examples/collections/jira_mcp.json"))["requests"]; print(len(r), sum(x.get("expose_as_mcp", False) for x in r))'` prints `23 23`); `jira-get-current-user` added by `cdb67571` (2026-08-03) is not in the table | minor | update the count and table | — | `TD-4` |
| `F-P3-055` | `environments.md` says imported files need `name` and `variables` | hygiene | Accuracy | `doc/user/environments.md:44` | "`name` and `variables` are required" | `Environment.name` defaults to "New Environment" (`models/models.py:160`); `variables` defaults to an empty dict (`models/models.py:161`) | users over-prepare files | say optional with defaults | — | `TD-4` |

---

## 15. Remediation Directions and Proposed Follow-up Items (`FR-12`)

Index-format direction: **full ADR records** (section 9.4). Each `TD-n` is a `Debt` candidate for
epic `PYPOST-1612`; the orchestrator creates the issues in Phase D after running the Jira query
ledger. Priorities follow the highest owned severity (`P1` High, `P2` Medium, `P3` Low).

| ID | Title | Priority | Owned findings | Affected documents | Acceptance criteria | Distinct from | Original key |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `TD-1` | ADR full records, part 1: runtime and concurrency decisions | High | `F-P1-003`, `F-P1-004`, `F-P1-007`, `F-P1-008`, `F-P1-009`, `F-P1-011`, `F-P2-022`, `F-P2-023`, `F-P3-005` | `doc/adr/` | Record template with context, alternatives, decision, consequences, status, date, supersession; index with lifecycle columns; records for daemon, agent sidecar and IPC, process isolation, standalone MCP, cancellation and zombie reaper, `core/qt` layer; `ADR-002` and `ADR-004` amended; every row links its task record; `architecture.md` links the index | `PYPOST-1613` `F-P1-001` (code layering) | `PYPOST-766` (`R-P1-002`, residual `F-P3-005`) |
| `TD-2` | ADR full records, part 2: subsystems and backends | High | `F-P1-005`, `F-P1-006`, `F-P1-010`, `F-P1-012`, `F-P2-025` | `doc/adr/` | Records for Git libraries, WebSocket, OpenTelemetry backend, encryption at rest; `ADR-005` and `ADR-007` amended | `PYPOST-1628`, `1629`, `1631` (code); `PYPOST-1667` (decides OpenTelemetry wire or retire) | `PYPOST-766` (`R-P1-002`: the `10` missing ADR-required rows are its residuals) |
| `TD-3` | User Guide completeness: libraries, daemon, index | High | `F-P1-001`, `F-P2-008`, `F-P2-009`, `F-P2-038`, `F-P3-009`, `F-P3-049` | `doc/user/`, `examples/README.md`, `doc/dev/user_guide.md` | `doc/user/libraries.md` and a daemon operation page exist and are indexed; `builtin-mcp.md` indexed; no shortcut claims without a binding; `user_guide.md` topic set matches the index; `make lint-docs` passes | `PYPOST-1629` (overlay encryption: the page states the current state) | `PYPOST-774` (`R-P3-002`, residual `F-P3-009`) |
| `TD-4` | User Guide accuracy: settings, WebSocket, MCP tools, MCP Client, hotkeys, templating, environments, examples | Medium | `F-P2-001`–`F-P2-007`, `F-P2-039`, `F-P2-040`, `F-P3-001`, `F-P3-002`, `F-P3-054`, `F-P3-055` | `settings.md`, `websocket.md`, `mcp-tools.md`, `mcp-client.md`, `interface.md`, `hotkeys.md`, `templating.md`, `environments.md`, `doc/mcp_integration.md`, `examples/README.md` | All `77` Inaccurate claims in `E-2` outside `prometheus_monitoring.md` and `examples/README.md:7` corrected and re-verified against code; settings tables generated from or checked against `AppSettings` | `PYPOST-1667` (`prometheus_monitoring.md` drift) | — |
| `TD-5` | Self-contained contributor workflow | High | `F-P1-002`, `F-P2-026` | `doc/dev/setup.md`, `AGENTS.md`, `testing.md`, `gui_testing.md`, `user_guide.md`, `tech_debt_inventory.md`, `tech_debt_jira_sync.md`, `tech-debt-diff.md` | `0` links or code-span paths into `.cursor/` or `.claude/`; an in-repo workflow overview; documented prerequisites for Jira MCP and `td-log` | — | `PYPOST-772` (`R-P2-006`, residual `F-P1-002`) |
| `TD-6` | Extend Markdown gates and fix links | Medium | `F-P2-027`–`F-P2-031`, `F-P3-006` | `scripts/lint_user_docs.py`, `scripts/check_user_docs_links.py`, all ungated areas | Link check covers all `204` inventory files with `0` broken relative links and anchors; `0` `file://` links; format check runs on all areas against a committed legacy baseline; CI runs both | `PYPOST-1635` (CI parity for `lint-tests` and `typecheck`); `PYPOST-1667` (metric drift in `prometheus_monitoring.md`) | — |
| `TD-7` | Markdown hygiene in ungated documents | Low | `F-P3-013`–`F-P3-030` | `doc/dev/`, `doc/adr/`, operator, root, other | Legacy lint baseline from `TD-6` reduced to `0` for `X-*` rules and `L-2`, `L-5`; `L-1` reduced by area | `TD-6` (gate) | — |
| `TD-8` | Onboarding architecture guides refresh | Medium | `F-P2-010`–`F-P2-014`, `F-P3-031` | `doc/dev/README.md`, `architecture.md`, `presenter_architecture.md`, `testability.md`, `websocket_architecture.md`, `daemon.md` | `0` confirmed stale references and `0` open `E-7` discrepancies in these files; TOC lists all guides (or a TOC check exists); counts generated or removed | `PYPOST-1613` `F-P2-006` (source of `DI-6`–`DI-8`) | `PYPOST-765` (`R-P1-001`, residual `F-P2-010`) |
| `TD-9` | Stale references, narrative drift, and audit-summary conventions in `doc/dev/` | Medium | `F-P2-015`–`F-P2-017`, `F-P3-004`, `F-P3-008`, `F-P3-010`, `F-P3-037`–`F-P3-045`, `F-P3-047`, `F-P3-048`, `F-P3-050`–`F-P3-053` | `E-3.2` files outside `TD-8`; `request_execution.md`, `solid_audit.md`, `environment_storage_async.md`, `template_service.md`, `collection_tree_actions.md`, `library_manager_ui.md`, `git_library_service.md`, `agent_ui_actions_mcp.md`, `mcp_concurrent_multiserver.md`, `mcp_process_isolation.md`, `mcp_integration.md` (dev), `testing.md`, `architecture_audit.md`, `mcp_client_draft_tab.md`, `websocket_draft_tab.md` | `S-3`-style reference check reports `0` confirmed broken references; every `E-7` discrepancy owned here closed; one Jira-link pattern for audit summaries | `PYPOST-1554` (snapshot files under `ai-tasks/`); `PYPOST-1657`, `PYPOST-1668` (Covered counts) | `PYPOST-767`, `PYPOST-768`, `PYPOST-769`, `PYPOST-775` (residuals `F-P3-008`, `F-P3-004`, `F-P3-010`, `F-P3-008`) |
| `TD-10` | Security-control assurances and the MCP proxy reference in `doc/dev/` | Medium | `F-P2-018`–`F-P2-021`, `F-P2-035`–`F-P2-037`, `F-P3-035`, `F-P3-036` | `git_library_service.md`, `library_manifest_and_overlay.md`, `mcp_proxy.md`, `mcp_trust_model.md`, `architecture.md` (script runner), `sensitive_data_masking_policy.md` | Each guide states the current behavior; re-checked and updated after `PYPOST-1627`, `1628`, `1629`, `1631`, `1632` land | `PYPOST-1627`, `1628`, `1629`, `1631`, `1632` own the code changes only | — |
| `TD-11` | Artifact verifier and convention documents | Medium | `F-P2-032`–`F-P2-034`, `F-P3-011`, `F-P3-012`, `F-P3-032`, `F-P3-033`, `F-P3-046` | `scripts/verify_ai_task_artifacts.py`, baseline, `ai_task_artifacts_verification.md`, `setup.md`, `static_type_checking.md`, `mcp_process_isolation.md`, `testing.md`, `tech_debt_inventory.md`, `tech_debt_jira_sync.md`, CI | Legacy shapes recognized and grandfathered; audit-file rule data-driven; CI runs the check or documents stop claiming it; Make targets for baseline refresh and focused test runs documented instead of raw commands; `70-dev-docs` convention decided | `PYPOST-1635` | `PYPOST-772` (`R-P2-006`, residuals `F-P2-034`, `F-P3-011`) |

"Original key" is the `PYPOST-690` follow-up whose residual the item carries (section 12.2);
each mapping was checked against the residual column there. `PYPOST-776` (`R-P3-004`) has no
item because its residual is Covered by `PYPOST-1554`; `PYPOST-770`, `771`, `773` are Resolved.

**Ownership ledger:** every finding has exactly one owner: `TD-1` `9`, `TD-2` `5`, `TD-3` `6`,
`TD-4` `13`, `TD-5` `2`, `TD-6` `6`, `TD-7` `18`, `TD-8` `6`, `TD-9` `21`, `TD-10` `9`,
`TD-11` `8`, Step 8 refresh `2` (`F-P3-007`, `F-P3-034`); total `105` (`12` P1, `39` P2, `54`
P3; `F-P2-024` withdrawn, `F-P3-003` raised to `F-P2-038`). Covered (open in Step 7, no item):
`R-P3-004` → `PYPOST-1554`; `31` `prometheus_monitoring.md` claims → `PYPOST-1667`;
`static_type_checking.md:21`, `:25`, `:416`, `:421` → `PYPOST-1657`; `logging.md:65` →
`PYPOST-1668`.

**Step 7:** candidate `TD-12` (failing test `FT-1`) was dropped: `PYPOST-1338` and
`PYPOST-1318` (To Do, ledger `J-14`) already own both nodes. `TD-1`–`TD-11` keep their IDs;
the final list, estimates, and coordination notes are in [60-tech-debt.md](60-tech-debt.md).

---

## 16. Appendix

### G. Scanner sources (verbatim)

Each listing is the file as run for the final numbers, from
`/tmp/claude-501/s/111847176385/scratchpad/p1619/`. Four-backtick fences are used because two
sources contain triple-backtick fixtures.

#### G-1 `scan/guard.py`

````python
"""PYPOST-1619 scanner guard: write/network/process audit hook and read-only git helper.

Imported by every scanner S-1..S-8 before any work. Standard library only.
"""
from __future__ import annotations

import os
import subprocess
import sys

OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1619/out"
REPO = "/home/src"
GIT_READONLY = {"ls-files", "log", "show", "rev-parse", "cat-file", "ls-tree", "check-ignore"}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
_FS_EVENTS = {"os.remove", "os.rename", "os.mkdir", "os.rmdir", "os.chmod", "shutil.rmtree"}


def _inside_out(path) -> bool:
    if isinstance(path, int):
        return True  # already-open descriptor; its open was checked
    if isinstance(path, bytes):
        path = path.decode("utf-8", "replace")
    real = os.path.realpath(str(path))
    return real == OUT or real.startswith(OUT + os.sep)


def _hook(event: str, args: tuple) -> None:
    if event == "open":
        path, mode, flags = (list(args) + [None, None, None])[:3]
        writing = False
        if isinstance(mode, str) and any(c in mode for c in "wax+"):
            writing = True
        if isinstance(flags, int) and flags & _WRITE_FLAGS:
            writing = True
        if writing and not _inside_out(path):
            raise PermissionError(f"guard: write outside out/: {path!r} {mode!r}")
    elif event in _FS_EVENTS:
        for a in args[:2]:
            if isinstance(a, (str, bytes, os.PathLike)) and not _inside_out(a):
                raise PermissionError(f"guard: {event} outside out/: {a!r}")
    elif event in ("socket.connect", "socket.getaddrinfo", "socket.bind"):
        raise PermissionError(f"guard: network blocked: {event}")
    elif event == "subprocess.Popen":
        executable, argv = args[0], list(args[1] or [])
        if os.path.basename(str(executable)) != "git" or not argv:
            raise PermissionError(f"guard: process blocked: {executable!r}")
        sub = None
        i = 1
        while i < len(argv):
            a = str(argv[i])
            if a == "-C":
                i += 2
                continue
            if a.startswith("-"):
                i += 1
                continue
            sub = a
            break
        if sub not in GIT_READONLY or "--no-optional-locks" not in argv:
            raise PermissionError(f"guard: git subcommand blocked: {argv!r}")
    elif event in ("os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"):
        raise PermissionError(f"guard: process blocked: {event}")


sys.addaudithook(_hook)


def git(*argv: str, repo: str = REPO) -> str:
    """Run a read-only git command and return stdout (text)."""
    cmd = ["git", "--no-optional-locks", "-C", repo, *argv]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return res.stdout


def head() -> str:
    return git("rev-parse", "HEAD").strip()


def inventory() -> list[str]:
    """M-2: tracked *.md minus historical task folders, audit reports, sprints."""
    excluded = ("ai-tasks/PYPOST-", "ai-tasks/_audit/", "ai-sprints/", "ai-tasks/sprint-")
    files = [p for p in git("ls-files", "*.md").splitlines() if p]
    return sorted(p for p in files if not p.startswith(excluded))


def tracked() -> set[str]:
    return set(p for p in git("ls-files").splitlines() if p)


def out_path(name: str) -> str:
    return os.path.join(OUT, name)


def read(rel: str) -> str:
    with open(os.path.join(REPO, rel), encoding="utf-8", errors="replace") as fh:
        return fh.read()
````

#### G-2 `scan/md.py`

````python
"""PYPOST-1619 shared Markdown helpers (CommonMark-style fences, code spans, headings)."""
import re

FENCE_OPEN = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")


def fence_states(lines):
    """Return (states, unclosed_line). states[i] in {None,'open','in','close'}.

    Opening run of >=3 backticks/tildes (any indentation, list items included); closed by a run of
    the same character at least as long with nothing else on the line. Backtick info strings may
    not contain backticks.
    """
    states = [None] * len(lines)
    infos = [None] * len(lines)
    cur = None  # (char, length, line_index)
    for i, line in enumerate(lines):
        if cur is None:
            m = FENCE_OPEN.match(line)
            if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
                cur = (m.group(2)[0], len(m.group(2)), i)
                states[i] = "open"
                infos[i] = m.group(3).strip()
        else:
            s = line.strip()
            if s and set(s) == {cur[0]} and len(s) >= cur[1]:
                states[i] = "close"
                cur = None
            else:
                states[i] = "in"
    return states, infos, (cur[2] + 1 if cur else None)


CODE_SPAN = re.compile(r"(`+)(.+?)(?<!`)\1(?!`)")


def blank_code_spans(line):
    return CODE_SPAN.sub(lambda m: " " * len(m.group(0)), line)


ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")


def atx_headings(lines, states):
    """Yield (index, level, text) for ATX headings outside fences."""
    for i, line in enumerate(lines):
        if states[i] is not None:
            continue
        m = ATX.match(line)
        if m and (m.group(2) is not None or line.strip("# \t") == ""):
            text = re.sub(r"[ \t]+#+[ \t]*$", "", m.group(2) or "").strip()
            yield i, len(m.group(1)), text


def gh_slug_base(text):
    """GitHub-style slug (github-slugger behaviour on rendered text)."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # links/images -> text
    text = re.sub(r"<[^>]+>", "", text)  # inline HTML tags
    text = text.replace("`", "")
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*", r"\1", text)
    text = text.lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def gh_anchors(text):
    lines = text.splitlines()
    states, _, _ = fence_states(lines)
    seen = {}
    anchors = set()
    for _, _, h in atx_headings(lines, states):
        base = gh_slug_base(h)
        n = seen.get(base, 0)
        anchors.add(base if n == 0 else f"{base}-{n}")
        seen[base] = n + 1
    for m in re.finditer(r'<[a-zA-Z][a-zA-Z0-9]*\s[^>]*?\b(?:id|name)=["\']([^"\']+)["\']', text):
        anchors.add(m.group(1))
    return anchors
````

#### G-3 `scan/s1_inventory.py`

````python
"""S-1 (M-2, M-3): inventory enumeration and attributes. Output: out/s1_inventory.jsonl."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402  (installs the audit hook)

FMT = set([f"doc/user/{n}" for n in os.listdir(os.path.join(guard.REPO, "doc/user"))
           if n.endswith(".md")] + ["doc/README.md"])
LINK = FMT | {"README.md", "examples/README.md"}
OPERATOR = {"doc/mcp_integration.md", "doc/prometheus_monitoring.md"}
ROOT = {"README.md", "doc/README.md", "AGENTS.md"}

# M-14 subsystem vocabulary (ordered; first keyword hit in path stem, then heading, wins)
VOCAB = [
    ("cancellation/zombie", r"zombie|cancel|thread_join|abort|shutdown"),
    ("mcp", r"mcp"),
    ("git/library", r"git|librar"),
    ("daemon", r"daemon|headless"),
    ("websocket", r"websocket|\bws\b"),
    ("agent", r"agent"),
    ("metrics", r"metric|prometheus|otel|telemetry|observab|logging"),
    ("template", r"template|variable|autocomplete"),
    ("collection", r"collection|import|export|postman|openapi|curl"),
    ("environment", r"environment|\benv\b"),
    ("history", r"history"),
    ("encryption", r"encrypt|secret|mask|sensitive|security|trust"),
    ("settings", r"setting|config|theme|hotkey|shortcut"),
    ("http/request", r"request|response|http|stream|body|header|auth"),
    ("ui", r"ui_|tab|editor|tree|dialog|window|presenter|view|fold|search|layout"),
    ("testing", r"test"),
    ("workflow/audit", r"audit|tech_debt|tech-debt|ai_task|workflow|setup|readme|guide"),
]


def area(p):
    if p.startswith("doc/dev/tech-debt/"):
        return "doc/dev/tech-debt/"
    if p.startswith("doc/dev/"):
        return "doc/dev/"
    if p.startswith("doc/user/"):
        return "doc/user/"
    if p.startswith("doc/adr/"):
        return "doc/adr/"
    if p in OPERATOR:
        return "operator"
    if p in ROOT:
        return "root"
    return "other"


def audience(p):
    if p.startswith("doc/user/") or p in ("README.md", "doc/README.md", "examples/README.md"):
        return "user"
    if p in OPERATOR:
        return "operator"
    if p == "AGENTS.md":
        return "agent"
    if p.startswith("doc/adr/"):
        return "maintainer"
    if p.startswith("doc/dev/"):
        b = os.path.basename(p)
        if (p.startswith("doc/dev/tech-debt/") or b.endswith("_audit.md")
                or b.startswith("tech_debt_")):
            return "maintainer"
        return "contributor"
    if p in ("tech-debt-diff.md", "ai-tasks/00-tech-debt-consolidated.md"):
        return "maintainer"
    return "contributor"


def subject(p, text):
    h = ""
    for line in text.splitlines():
        m = re.match(r"^#\s+(.*)", line)
        if m:
            h = m.group(1).strip()
            break
    stem = os.path.basename(p).lower()
    for name, rx in VOCAB:
        if re.search(rx, stem):
            return name, h
    for name, rx in VOCAB:
        if re.search(rx, h.lower()):
            return name, h
    return "general", h


def main():
    commit = guard.head()
    inv = guard.inventory()
    with open(guard.out_path("s1_inventory.jsonl"), "w", encoding="utf-8") as out:
        for p in inv:
            text = guard.read(p)
            last = guard.git("log", "-1", "--format=%h %ad", "--date=short", "--", p).split()
            subj, h1 = subject(p, text)
            rec = {
                "commit": commit[:8], "path": p, "area": area(p), "audience": audience(p),
                "subject": subj, "h1": h1, "lines": len(text.splitlines()),
                "last_commit": last[0], "last_date": last[1],
                "fmt_gate": p in FMT, "link_gate": p in LINK,
            }
            out.write(json.dumps(rec) + "\n")
    print(f"S-1 {commit[:8]} inventory={len(inv)}")


if __name__ == "__main__":
    main()
````

#### G-4 `scan/s2_s4_scan.py`

````python
"""S-2 (M-5) claim candidates for the FR-2 set and S-4 (M-10, M-12) freshness flags for the FR-4 set.

Outputs: out/s2_candidates.jsonl, out/s4_flags.jsonl, out/s2_s4_summary.json
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import md  # noqa: E402

FR2 = None  # computed from inventory
C_RULES = [
    ("C-1", re.compile(r"\bmake\s+[a-z][\w-]*|\bpypost(-daemon|-agent-ui-mcp)?\b(?![./_-])|"
                       r"(?<![\w-])--[a-z][\w-]+|\bpython3?\s+-m\s+\S+|\bpip install\b")),
    ("C-2", re.compile(r"(?<![\w.])(~/|\./|/)?[\w.-]+/[\w./-]+\.(json|ya?ml|md|py|toml|txt|log|db)\b|"
                       r"~/\.\w+|%APPDATA%|Application Support|\.config/")),
    ("C-4", re.compile(r"\b[a-z]+(_[a-z0-9]+)+_(total|seconds|bytes|active)\b|/metrics\b")),
    ("C-5", re.compile(r"\b(stdio|streamable[- ]http|sse|websocket)\b|localhost:\d+|127\.0\.0\.1(:\d+)?|"
                       r"\bport\s+`?\d{2,5}", re.I)),
    ("C-6", re.compile(r"\b\d[\d,.]*\s*(ms|s|seconds|MiB|MB|KiB|KB|GiB|bytes|entries|characters|"
                       r"lines|requests|retries|%)\b")),
    ("C-7", re.compile(r"\b(Ctrl|Shift|Alt|Cmd|Meta)\s*\+\s*\w+|\*\*[A-Z][^*]{1,40}\*\*\s*(>|→)|"
                       r"(\*\*[^*]+\*\*|[A-Z]\w+)\s*(>|→)\s*\*?\*?[A-Z]|\bF\d{1,2}\b")),
    ("C-8", re.compile(r"\b\d+\s+(built-in\s+)?(tools|servers|tabs|collections|examples|metrics|"
                       r"settings|sections|files|steps)\b")),
]
SETTING = re.compile(r"`[a-z][a-z0-9]*(_[a-z0-9]+)+`")
COUNT = re.compile(r"\b\d[\d,]*\s+(Python\s+)?(modules|files|tests|test files|documents|docs|lines|LOC|"
                   r"classes|servers|tools|metrics|instruments|targets|folders|tasks|rows)\b")
ASOF = re.compile(r"\bas of\b|\bcurrently\b|at the time of writing|\b20\d\d-\d\d-\d\d\b", re.I)
GATE = re.compile(r"\b(CI|GitHub Actions|workflow|pipeline|pre-commit|make check|enforced|runs on)\b")
GATE_NAME = re.compile(r"make \w|scripts/|lint|verify|gate|check")


def main():
    commit = guard.head()[:8]
    inv = guard.inventory()
    fr2 = [p for p in inv if p.startswith("doc/user/") or p in (
        "doc/mcp_integration.md", "doc/prometheus_monitoring.md", "doc/README.md", "README.md",
        "examples/README.md")]
    fr4 = [p for p in inv if not p.startswith("doc/dev/tech-debt/")]
    s2 = collections.defaultdict(collections.Counter)
    s4 = collections.defaultdict(collections.Counter)
    with open(guard.out_path("s2_candidates.jsonl"), "w") as out:
        for p in fr2:
            lines = guard.read(p).splitlines()
            for i, ln in enumerate(lines):
                types = [t for t, rx in C_RULES if rx.search(ln)]
                if SETTING.search(ln) and re.search(r"setting|config|default", ln, re.I):
                    types.append("C-3")
                for t in sorted(set(types)):
                    s2[p][t] += 1
                    out.write(json.dumps({"commit": commit, "doc": p, "line": i + 1, "type": t,
                                          "text": ln.strip()[:200]}) + "\n")
    with open(guard.out_path("s4_flags.jsonl"), "w") as out:
        for p in fr4:
            lines = guard.read(p).splitlines()
            st, _, _ = md.fence_states(lines)
            heading = ""
            for i, ln in enumerate(lines):
                if st[i] is None and ln.startswith("#"):
                    heading = ln
                if st[i] is not None:
                    continue
                hist = bool(re.search(r"histor|changelog|archive", heading, re.I) or "~~" in ln)
                kinds = []
                if COUNT.search(ln):
                    kinds.append("count")
                if ASOF.search(ln) and re.search(r"\b(is|are|has|have|contains|lists)\b", ln):
                    kinds.append("asof")
                if GATE.search(ln) and GATE_NAME.search(ln):
                    kinds.append("gate")
                for k in kinds:
                    s4[p][k] += 1
                    out.write(json.dumps({"commit": commit, "doc": p, "line": i + 1, "kind": k,
                                          "historical": hist, "text": ln.strip()[:220]}) + "\n")
    with open(guard.out_path("s2_s4_summary.json"), "w") as fh:
        json.dump({"commit": commit, "fr2_files": len(fr2), "fr4_files": len(fr4), "s2": s2,
                   "s4": s4}, fh, indent=1)
    t2, t4 = collections.Counter(), collections.Counter()
    for c in s2.values():
        t2.update(c)
    for c in s4.values():
        t4.update(c)
    print(f"S-2 {commit} files={len(fr2)} candidates={dict(t2)}; S-4 files={len(fr4)} flags={dict(t4)}")


if __name__ == "__main__":
    main()
````

#### G-5 `scan/s2_verify.py`

````python
"""S-2 verifier (M-5/M-6): extract FR-2 claims by type and check them against code oracles.

Claims: C-1 make/entry/flag, C-2 repo paths and data file names, C-3 settings keys, C-4 metric
names, C-5 ports/transports, C-7 bold UI labels, menu paths, hotkeys. Verdict 'Accurate' when the
oracle matches; 'Review' otherwise (resolved by hand into Inaccurate/Unverifiable/Accurate via
out/s2_overrides.json). Output: out/s2_claims.jsonl, out/s2_claims_summary.json
"""
import ast
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import md  # noqa: E402


def code_strings():
    strs, names = set(), set()
    for p in guard.tracked():
        if p.startswith("pypost/") and p.endswith(".py"):
            try:
                tree = ast.parse(guard.read(p))
            except SyntaxError:
                continue
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str):
                    strs.add(n.value)
                elif isinstance(n, ast.JoinedStr):
                    strs.add("".join(v.value for v in n.values if isinstance(v, ast.Constant)))
                elif isinstance(n, (ast.AnnAssign,)) and isinstance(n.target, ast.Name):
                    names.add(n.target.id)
                elif isinstance(n, ast.Assign):
                    names.update(t.id for t in n.targets if isinstance(t, ast.Name))
    return strs, names


def norm(s):
    return s.replace("…", "...").replace("&", "").strip().rstrip(":").strip()


def main():
    commit = guard.head()[:8]
    strs, names = code_strings()
    blob = "\n".join(norm(s) for s in strs)
    hot = set()
    for s in strs:
        if re.fullmatch(r"(Ctrl|Shift|Alt|Meta|F\d+)([+][\w,]+)*|F\d+|Ctrl\+.+", s):
            hot.add(s)
    hot |= {"Ctrl+C", "Ctrl+Enter"}  # QKeySequence.Copy (history_panel.py:144); Return alias
    make = set(re.findall(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", guard.read("Makefile"), re.M))
    tracked = guard.tracked()
    dirs = {"/".join(p.split("/")[:k]) for p in tracked for k in range(1, p.count("/") + 1)}
    pp = guard.read("pyproject.toml")
    scripts = set(re.findall(r'^([a-z0-9-]+)\s*=\s*"pypost', pp, re.M))
    metric_names = set()
    for p in ("pypost/core/metrics_registry.py", "pypost/core/metrics_otel.py"):
        metric_names |= set(re.findall(r'^\s+"([a-z][a-z0-9_]+)",\s*$', guard.read(p), re.M))
    inv = guard.inventory()
    fr2 = [p for p in inv if p.startswith("doc/user/") or p in (
        "doc/mcp_integration.md", "doc/prometheus_monitoring.md", "doc/README.md", "README.md",
        "examples/README.md")]
    out = []
    for doc in fr2:
        lines = guard.read(doc).splitlines()
        st, infos, _ = md.fence_states(lines)
        for i, ln in enumerate(lines):
            n = i + 1
            claims = []
            if st[i] == "in":
                s = ln.strip()
                m = re.match(r"^(make\s+[\w-]+|pypost(-daemon|-agent-ui-mcp)?\b|python3? -m [\w.]+)", s)
                if m:
                    claims.append(("C-1", m.group(1)))
                continue
            if st[i] is not None:
                continue
            for m in re.finditer(r"\*\*([^*]{2,80}?)\*\*", ln):
                lab = m.group(1).strip()
                if lab.endswith((":", ".")) or len(lab.split()) > 7 or not lab[0].isupper():
                    continue
                claims.append(("C-7", lab))
            for m in md.CODE_SPAN.finditer(ln):
                tok = m.group(2).strip()
                if re.fullmatch(r"((Ctrl|Shift|Alt|Cmd|Meta)\+)+[\w,.]+|F\d{1,2}|Esc|Tab|Delete|"
                                r"Backspace|Enter", tok):
                    claims.append(("C-7k", tok))
                elif re.fullmatch(r"make [\w-]+", tok) or re.fullmatch(r"pypost(-daemon|-agent-ui-mcp)?",
                                                                       tok):
                    claims.append(("C-1", tok))
                elif re.fullmatch(r"--[a-z][\w-]+", tok):
                    claims.append(("C-1f", tok))
                elif re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+_(total|seconds|bytes|active|bucket|count|sum|info)",
                                  tok):
                    claims.append(("C-4", tok))
                elif re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+", tok) and re.search(
                        r"setting|default|\|\s*`", ln, re.I):
                    claims.append(("C-3", tok))
                elif re.fullmatch(r"(examples|doc|pypost|scripts|tests|config)/[\w./<>*-]+", tok):
                    claims.append(("C-2", tok))
                elif re.fullmatch(r"[\w.-]+\.(json|ya?ml|log)", tok):
                    claims.append(("C-2d", tok))
                elif re.fullmatch(r"https?://(127\.0\.0\.1|localhost|<[^>]+>):[\w<>-]+/(mcp|metrics|sse)\S*",
                                  tok):
                    claims.append(("C-5", tok))
            for c_type, tok in claims:
                v, ev = "Review", ""
                if c_type == "C-7":
                    parts = [norm(x) for x in re.split(r"\s*(?:→|->|>)\s*", tok)]
                    if all(p and p in blob for p in parts):
                        v, ev = "Accurate", "string literal in pypost/ (by code reading)"
                elif c_type == "C-7k":
                    keys = tok.replace("Enter", "Return")
                    if tok in hot or keys in hot:
                        v, ev = "Accurate", "shortcut literal in pypost/ui/ (by code reading)"
                elif c_type == "C-1":
                    t = tok.split()
                    if t[0] == "make" and t[1] in make:
                        v, ev = "Accurate", f"Makefile target {t[1]}"
                    elif t[0] in scripts:
                        v, ev = "Accurate", f"pyproject [project.scripts] {t[0]}"
                    elif t[0].startswith("python") and t[-1] in ("pypost", "pypost.daemon",
                                                                 "pypost.agent.ui_actions_mcp"):
                        mod = t[-1].replace(".", "/")
                        if (mod + "/__main__.py" in tracked) or (mod + ".py" in tracked):
                            v, ev = "Accurate", f"{mod} runnable module"
                elif c_type == "C-1f":
                    if tok in blob:
                        v, ev = "Accurate", "add_argument literal"
                elif c_type == "C-4":
                    base = re.sub(r"_(bucket|count|sum)$", "", tok)
                    if tok in metric_names or base in metric_names or tok + "_total" in metric_names:
                        v, ev = "Accurate", "metric constructor name in metrics_registry.py/metrics_otel.py"
                elif c_type == "C-3":
                    if tok in names:
                        v, ev = "Accurate", "field/assignment name in pypost/"
                elif c_type == "C-2":
                    t = tok.rstrip("/")
                    if t in tracked or t in dirs:
                        v, ev = "Accurate", "tracked path"
                elif c_type == "C-2d":
                    if tok in strs or any(tok in s for s in strs):
                        v, ev = "Accurate", "file name literal in pypost/"
                out.append({"commit": commit, "doc": doc, "line": n, "type": c_type[:3],
                            "subtype": c_type, "claim": tok, "verdict": v, "evidence": ev})
    with open(guard.out_path("s2_claims.jsonl"), "w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    c = collections.Counter((r["doc"], r["verdict"]) for r in out)
    print(f"S-2v {commit} claims={len(out)} review={sum(1 for r in out if r['verdict'] == 'Review')}")


if __name__ == "__main__":
    main()
````

#### G-6 `scan/s2_resolve.py`

````python
"""S-2 resolution (M-5 accept/reject/add, M-6 verdicts): apply hand decisions to s2_claims.jsonl.

Every decision below was checked by reading the cited code. Output: out/s2_final.jsonl and
out/s2_final_summary.json (counts per document and type, Inaccurate shares).
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

S, H, W, MT, I, EX, ST, M = ("doc/user/settings.md", "doc/user/hotkeys.md", "doc/user/websocket.md",
                             "doc/user/mcp-tools.md", "doc/user/interface.md", "examples/README.md",
                             "doc/user/settings.md", "doc/mcp_integration.md")
WSM = "pypost/models/settings.py:164-172; pypost/models/websocket.py:20-31"
DECIDE = {  # (doc, line, claim) -> (verdict, evidence)
    (S, 33, "ws_max_stream_buffer_bytes"): ("Inaccurate", f"no such field; {WSM}"),
    (S, 34, "ws_heartbeat_interval_sec"): ("Inaccurate", f"ws_default_heartbeat.interval_seconds; {WSM}"),
    (S, 35, "ws_heartbeat_timeout_sec"): ("Inaccurate", f"ws_default_heartbeat.timeout_seconds; {WSM}"),
    (S, 36, "ws_reconnect_max_attempts"): ("Inaccurate", f"ws_default_reconnect.max_attempts; {WSM}"),
    (S, 37, "ws_reconnect_backoff_base_sec"): ("Inaccurate", f"initial_delay_seconds; {WSM}"),
    (S, 38, "ws_reconnect_backoff_max_sec"): ("Inaccurate", f"max_delay_seconds=30.0; {WSM}"),
    (S, 39, "ws_mcp_probe_max_duration_sec"): ("Inaccurate", "ws_mcp_probe_max_duration_ms=10_000 "
                                               "(settings.py:171)"),
    (W, 91, "ws_max_stream_buffer_bytes"): ("Inaccurate", "no such field; ws_session_memory_budget_"
                                            "bytes / ws_max_stream_entries (settings.py:164-165)"),
    (W, 120, "max_duration_sec"): ("Inaccurate", "profile field mcp_probe_max_duration_ms "
                                   "(models/websocket.py:75), default 10 s (settings.py:171)"),
    (MT, 109, "max_duration_sec"): ("Inaccurate", "profile field mcp_probe_max_duration_ms "
                                    "(models/websocket.py:75), default 10 s (settings.py:171)"),
    (W, 83, "NDJSON"): ("Inaccurate", "export offers JSON and plain-text transcripts only "
                        "(ui/widgets/websocket/stream_view.py:955-956)"),
    (W, 84, "CSV"): ("Inaccurate", "export offers JSON and plain-text transcripts only "
                     "(stream_view.py:955-956)"),
    (H, 86, "F3"): ("Inaccurate", "no F3 binding; Enter = next (ui/widgets/response_view.py:91)"),
    (H, 86, "Shift+F3"): ("Inaccurate", "no Shift+F3 binding (response_view.py:91, :116)"),
    (H, 87, "Esc"): ("Inaccurate", "response search has no Escape handler (response_view.py)"),
    (EX, 7, "Ctrl+Shift+L"): ("Inaccurate", "Library Manager action has no shortcut "
                              "(ui/main_window.py:226-227)"),
    ("doc/user/environments.md", 12, "Enable MCP Server"): (
        "Inaccurate", "label is 'Enable MCP (Model Context Protocol)' (core/environment_messages.py:51)"),
    (M, 74, "Enable MCP Server"): (
        "Inaccurate", "label is 'Enable MCP (Model Context Protocol)' (core/environment_messages.py:51)"),
    (H, 24, "Alt+1"): ("Accurate", "f'Alt+{index}' (ui/main_window.py:296)"),
    (H, 24, "Alt+9"): ("Accurate", "f'Alt+{index}' (ui/main_window.py:296)"),
    (I, 61, "Alt+1"): ("Accurate", "ui/main_window.py:296"),
    (I, 61, "Alt+9"): ("Accurate", "ui/main_window.py:296"),
    (H, 80, "Tab"): ("Accurate", "indent handling in ui/widgets/code_editor.py (by code reading)"),
    (H, 80, "Shift+Tab"): ("Accurate", "unindent in code_editor.py (by code reading)"),
    ("doc/user/requests.md", 54, "Delete"): ("Accurate", "ui/widgets/hidden_fields_table.py:117"),
    ("doc/user/requests.md", 54, "Backspace"): ("Accurate", "ui/widgets/hidden_fields_table.py:117"),
}
UEXT = {(H, 79, "Ctrl+Z"), (H, 79, "Ctrl+Y"), (H, 81, "Ctrl+A"), (H, 91, "Cmd+C"), (H, 96, "Cmd+Q"),
        (H, 96, "Cmd+,"), (H, 96, "Cmd+N"), (H, 96, "Cmd+W"), (H, 97, "Cmd+Enter")}
ADDED = [  # claims the scanner did not propose, added during reading
    (S, 32, "C-6", "ws_max_concurrent_sessions default 10", "Inaccurate", "default 8 (settings.py:172)"),
    (S, 40, "C-6", "ws_mcp_probe_max_messages default 100", "Inaccurate", "default 10 (settings.py:170)"),
    (S, 39, "C-6", "probe duration default 30.0 s", "Inaccurate", "10_000 ms (settings.py:171)"),
    (S, 34, "C-6", "heartbeat interval default 30.0", "Accurate", "interval_seconds=30 (websocket.py:22)"),
    (S, 35, "C-6", "heartbeat timeout default 10.0", "Accurate", "timeout_seconds=10 (websocket.py:23)"),
    (S, 36, "C-6", "reconnect max attempts default 5", "Accurate", "max_attempts=5 (websocket.py:28)"),
    (S, 37, "C-6", "backoff base default 1.0", "Accurate", "initial_delay_seconds=1.0 (websocket.py:29)"),
    (S, 38, "C-6", "backoff max default 60.0", "Inaccurate", "max_delay_seconds=30.0 (websocket.py:31)"),
    (S, 33, "C-6", "stream buffer default 10485760", "Inaccurate", "budget 67_108_864 (settings.py:165)"),
    (S, 72, "C-3", "PYPOST_ENCRYPTION_KEY", "Inaccurate", "PYPOST_ENV_ENCRYPTION_KEY "
     "(core/key_sources/env.py:26; settings/encryption_config_section.py:72)"),
    (S, 72, "C-7", "Environment Variable", "Accurate", "encryption_config_section.py:72"),
    (S, 73, "C-7", "OS Keyring", "Accurate", "encryption_config_section.py:76"),
    (S, 74, "C-7", "Secret Store File (explicit key file path)", "Inaccurate", "spec file via "
     "PYPOST_ENV_ENCRYPTION_SECRETS_FILE (encryption_config_section.py:80)"),
    (S, 81, "C-7", "Verify Key", "Inaccurate", "button 'Verify encryption' "
     "(settings/encryption_migration_section.py:72)"),
    (S, 83, "C-7", "Encrypt Plaintext", "Accurate", "'Encrypt plaintext hidden values' (:80)"),
    (S, 85, "C-7", "Re-encrypt (Key Rotation)", "Accurate", "'Re-encrypt all environments' (:75)"),
    (S, 7, "C-6", "font size default 12", "Accurate", "settings.py:129"),
    (S, 8, "C-6", "indent default 2", "Accurate", "settings.py:130"),
    (S, 9, "C-3", "theme system/light/dark", "Accurate", "ThemeSetting (settings.py:10)"),
    (S, 13, "C-6", "request timeout default 60 s", "Accurate", "settings.py:132"),
    (S, 46, "C-5", "MCP 127.0.0.1:1080", "Accurate", "settings.py:139-140"),
    (S, 47, "C-5", "metrics 127.0.0.1:9080", "Accurate", "settings.py:152-153"),
    ("doc/user/getting-started.md", 54, "C-5", "MCP default port 1080", "Accurate",
     "settings.py:139 (legacy prefill only; per-row port required, settings.py:76)"),
    ("doc/user/getting-started.md", 55, "C-5", "metrics default port 9080", "Accurate",
     "settings.py:152"),
    ("README.md", 25, "C-5", "/metrics default port 9080", "Accurate", "metrics_server.py:165; "
     "settings.py:152"),
    ("README.md", 56, "C-1", "Python 3.11+", "Accurate", "pyproject.toml:11"),
    ("README.md", 84, "C-1", "pip install -e \".[dev,otel]\"", "Accurate", "pyproject.toml:29-42"),
    ("README.md", 99, "C-1", "PYTHONPATH=. python pypost/main.py", "Accurate", "pypost/main.py:201"),
    ("README.md", 109, "C-1", "make clean removes temp files and venv", "Accurate", "Makefile:281-284"),
    ("doc/user/getting-started.md", 5, "C-1", "Python 3.11 or newer", "Accurate",
     "pyproject.toml:11"),
    ("doc/user/getting-started.md", 23, "C-1", "pip install -e \".[dev,otel]\"", "Accurate",
     "pyproject.toml:29-42"),
    ("doc/user/getting-started.md", 50, "C-1", "PYTHONPATH=. python pypost/main.py", "Accurate",
     "pypost/main.py:201"),
    ("doc/user/getting-started.md", 57, "C-1", "python -m pypost.daemon", "Accurate",
     "pypost/daemon.py:79"),
    ("doc/user/requests.md", 78, "C-6", "body truncated around 50 MB", "Accurate",
     "max_response_bytes=52_428_800 (settings.py:163)"),
    (I, 83, "C-7", "export (JSON, NDJSON, CSV)", "Inaccurate", "JSON and plain-text transcripts "
     "only (stream_view.py:955-956)"),
    (W, 121, "C-6", "max_messages default 100", "Inaccurate", "default 10 (settings.py:170); profile "
     "field mcp_probe_max_messages (models/websocket.py:74)"),
    (W, 120, "C-6", "probe duration default 30s", "Inaccurate", "10_000 ms (settings.py:171)"),
    (MT, 110, "C-6", "max_messages default 100", "Inaccurate", "default 10 (settings.py:170)"),
    (MT, 109, "C-6", "probe duration default 30s", "Inaccurate", "10_000 ms (settings.py:171)"),
    ("doc/user/templating.md", 4, "C-7", "Jinja2-style {{ name }} syntax", "Accurate",
     "jinja2.Environment in core/template_service.py"),
    ("doc/user/templating.md", 27, "C-3", "urlencode", "Accurate", "core/function_registry.py:58"),
    ("doc/user/templating.md", 28, "C-3", "md5", "Accurate", "core/function_registry.py:59"),
    ("doc/user/templating.md", 29, "C-3", "base64", "Accurate", "core/function_registry.py:60"),
    ("doc/user/templating.md", 22, "C-3", "only urlencode, md5, base64 are permitted", "Inaccurate",
     "default catalog also has to_int, env, to_adf, to_json_string, to_json "
     "(core/function_registry.py:57-66); env() is documented in environments.md:148"),
    ("doc/user/templating.md", 48, "C-3", "mcp.request.<param> placeholders", "Accurate",
     "core/mcp_secrets_policy.py:16"),
    ("doc/README.md", 7, "C-2", "user/README.md", "Accurate", "tracked; S-6 Resolved"),
    ("doc/README.md", 14, "C-2", "mcp_integration.md", "Accurate", "tracked; S-6 Resolved"),
    ("doc/README.md", 15, "C-2", "prometheus_monitoring.md", "Accurate", "tracked; S-6 Resolved"),
    ("doc/README.md", 19, "C-2", "dev/README.md", "Accurate", "tracked; S-6 Resolved"),
    ("doc/README.md", 20, "C-2", "adr/README.md", "Accurate", "tracked; S-6 Resolved"),
]


def main():
    commit = guard.head()[:8]
    recs = [json.loads(x) for x in open(guard.out_path("s2_claims.jsonl"))]
    strs_blob = []
    for p in guard.tracked():
        if p.startswith("pypost/") and p.endswith(".py"):
            strs_blob.append(guard.read(p))
    code = "\n".join(strs_blob)
    ex = "\n".join(guard.read(p) for p in guard.tracked() if p.startswith("examples/")
                   and p.endswith((".json", ".yaml")))
    tracked = guard.tracked()
    final, rejected = [], collections.Counter()
    for r in recs:
        key = (r["doc"], r["line"], r["claim"])
        if key in DECIDE:
            r["verdict"], r["evidence"] = DECIDE[key]
        elif key in UEXT:
            r["verdict"], r["evidence"] = "Unverifiable", "U-EXT: Qt/macOS platform default binding"
        elif r["verdict"] == "Review":
            t = r["claim"]
            if r["subtype"] == "C-5":
                r["verdict"], r["evidence"] = "Accurate", ("MCP_STREAMABLE_HTTP_PATH='/mcp' "
                                                           "(core/mcp_transport_routes.py:8); /metrics "
                                                           "mount (metrics_server.py:165-166)")
            elif r["subtype"] in ("C-3", "C-4") and re.search(r'["\']' + re.escape(t) + r'["\']', code):
                r["verdict"], r["evidence"] = "Accurate", "string literal (label value/key) in pypost/"
            elif r["subtype"] in ("C-3", "C-4") and t in code:
                r["verdict"], r["evidence"] = "Accurate", "identifier in pypost/"
            elif r["doc"] == "examples/README.md" and (t in ex):
                r["verdict"], r["evidence"] = "Accurate", "present in examples/*.json|yaml"
            elif r["subtype"] == "C-2d" and any(p.endswith("/" + t) for p in tracked):
                r["verdict"], r["evidence"] = "Accurate", "tracked examples file"
            elif r["subtype"] == "C-2d" and t in ("prometheus.yml", "ci.yml"):
                rejected["external fact"] += 1
                continue
            elif r["subtype"] == "C-7":
                rejected["not a claim (prose emphasis or section label)"] += 1
                continue
            else:
                r["verdict"], r["evidence"] = "Unverifiable", ("U-DYNAMIC: tool names derived from request names at runtime" if r["doc"] == "examples/README.md" else "U-DYNAMIC: label value produced from an enum value, not a literal")
        final.append(r)
    for doc, line, typ, claim, verdict, ev in ADDED:
        final.append({"commit": commit, "doc": doc, "line": line, "type": typ, "subtype": "added",
                      "claim": claim, "verdict": verdict, "evidence": ev})
    with open(guard.out_path("s2_final.jsonl"), "w") as fh:
        for r in sorted(final, key=lambda x: (x["doc"], x["line"])):
            fh.write(json.dumps(r) + "\n")
    per_doc = collections.defaultdict(collections.Counter)
    per_type = collections.defaultdict(collections.Counter)
    for r in final:
        per_doc[r["doc"]][r["verdict"]] += 1
        per_type[r["type"]][r["verdict"]] += 1
    summary = {"commit": commit, "proposed": len(recs), "added": len(ADDED),
               "rejected": dict(rejected), "final": len(final), "per_doc": per_doc,
               "per_type": per_type}
    with open(guard.out_path("s2_final_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    tot = collections.Counter(r["verdict"] for r in final)
    print(f"S-2r {commit} proposed={len(recs)} rejected={sum(rejected.values())} added={len(ADDED)} "
          f"final={len(final)} {dict(tot)}")


if __name__ == "__main__":
    main()
````

#### G-7 `scan/s3_refs.py`

````python
"""S-3 (M-7): mechanical reference resolution with AST symbol, settings, metric, Makefile indexes.

Outputs: out/s3_refs.jsonl (one record per reference), out/s3_summary.json (per-file counts)
"""
import ast
import builtins
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import md  # noqa: E402
from s6_links import extract_strict  # noqa: E402

REPO = guard.REPO
TOP = {"pypost", "tests", "scripts", "doc", "ai-tasks", "examples", "config", ".github",
       "ai-sprints", "requirements", "docker", "tools"}
EXT = (".py", ".md", ".json", ".toml", ".yml", ".yaml", ".txt", ".ini", ".cfg", ".in", ".lock")
METRIC_CTORS = {"Counter", "Gauge", "Histogram", "Summary", "Info", "Enum", "create_counter",
                "create_histogram", "create_up_down_counter", "create_gauge",
                "create_observable_gauge", "create_observable_counter",
                "create_observable_up_down_counter"}
METRIC_CTX = re.compile(r"metric|counter|gauge|histogram|prometheus|instrument|/metrics", re.I)
METRIC_TOK = re.compile(r"^(pypost_[a-z0-9_]+|[a-z][a-z0-9]*(_[a-z0-9]+)*_(total|seconds|bytes|active|"
                        r"bucket|ratio|info|count|sum))$")
SETTINGS_CTX = re.compile(r"\bsettings?\b|\bconfig\b|Settings dialog|Preferences", re.I)


class Index:
    def __init__(self):
        self.tracked = guard.tracked()
        self.dirs = set()
        self.base = collections.defaultdict(list)
        for p in self.tracked:
            parts = p.split("/")
            for k in range(1, len(parts)):
                self.dirs.add("/".join(parts[:k]))
            self.base[parts[-1]].append(p)
        self.names = set()      # every def/class/assign name
        self.classes = set()
        self.qual = set()       # Class.method, Class.attr, module_stem.func
        self.external = set(dir(builtins))
        self.settings = set()
        self.metrics = set()
        self.strings = set()    # pypost_* string constants (Qt objectName values)
        self.argflags = set()
        self.tests = collections.defaultdict(set)
        self.modules = set()
        for p in self.tracked:
            if not p.endswith(".py") or not p.startswith(("pypost/", "scripts/", "tests/")):
                continue
            mod = p[:-3].replace("/", ".")
            if mod.endswith(".__init__"):
                mod = mod[: -len(".__init__")]
            self.modules.add(mod)
            try:
                tree = ast.parse(guard.read(p))
            except SyntaxError:
                continue
            stem = os.path.basename(p)[:-3]
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.names.add(node.name)
                    if p.startswith("tests/") and node.name.startswith("test"):
                        self.tests[p].add(node.name)
                elif isinstance(node, ast.ClassDef):
                    self.names.add(node.name)
                    self.classes.add(node.name)
                    for ch in node.body:
                        if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            self.qual.add(f"{node.name}.{ch.name}")
                            if p.startswith("tests/") and ch.name.startswith("test"):
                                self.tests[p].add(f"{node.name}::{ch.name}")
                                self.tests[p].add(ch.name)
                        for t in self._targets(ch):
                            self.qual.add(f"{node.name}.{t}")
                            self.names.add(t)
                            if p.startswith("pypost/models/") or "settings" in p:
                                self.settings.add(t)
                elif isinstance(node, ast.ImportFrom):
                    if node.module and not node.module.startswith("pypost") and node.level == 0:
                        for a in node.names:
                            self.external.add(a.asname or a.name)
                elif isinstance(node, ast.Import):
                    for a in node.names:
                        if not a.name.startswith("pypost"):
                            self.external.add((a.asname or a.name).split(".")[0])
                elif isinstance(node, ast.Call):
                    f = node.func
                    if isinstance(f, ast.Attribute) and f.attr == "add_argument":
                        for a in node.args:
                            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                                self.argflags.add(a.value)
                if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                        and p.startswith("pypost/")):
                    for m in re.finditer(r"\bpypost_[a-z0-9_]+", node.value):
                        self.strings.add(m.group(0))
                if isinstance(node, ast.Call) and p.startswith("pypost/") and node.args:
                    f = node.func
                    fname = f.id if isinstance(f, ast.Name) else (
                        f.attr if isinstance(f, ast.Attribute) else "")
                    a0 = node.args[0]
                    if (fname in METRIC_CTORS and isinstance(a0, ast.Constant)
                            and isinstance(a0.value, str)):
                        self.metrics.add(a0.value)
            for ch in tree.body:
                for t in self._targets(ch):
                    self.names.add(t)
                    self.qual.add(f"{stem}.{t}")
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    self.qual.add(f"{stem}.{ch.name}")
        mk = guard.read("Makefile")
        self.make = set(re.findall(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", mk, re.M))
        for m in re.finditer(r"^\.PHONY:(.*)$", mk, re.M):
            self.make.update(m.group(1).split())
        pp = guard.read("pyproject.toml")
        sec = pp.split("[project.scripts]", 1)[1].split("\n[", 1)[0] if "[project.scripts]" in pp else ""
        self.scripts = set(re.findall(r"^([A-Za-z0-9_-]+)\s*=", sec, re.M))

    @staticmethod
    def _targets(node):
        out = []
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name):
                    out.append(t.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            out.append(node.target.id)
        return out


def tokens(text):
    """Yield (line, token, context, origin) from code spans, link targets, make/python fences."""
    lines = text.splitlines()
    st, _, _ = md.fence_states(lines)
    for i, ln in enumerate(lines):
        if st[i] == "in":
            s = ln.strip()
            if s.startswith(("make ", "python")):
                yield i + 1, s, ln, "fence"
            continue
        if st[i] is not None:
            continue
        for m in md.CODE_SPAN.finditer(ln):
            yield i + 1, m.group(2).strip(), ln, "span"
    for line, kind, _, target in extract_strict(text):
        if kind in ("inline", "image", "refdef"):
            t = target
            if t.startswith("file://"):
                t = t[len("file://"):]
            elif re.match(r"^[a-z]+:", t) or t.startswith("#"):
                continue
            yield line, t, lines[line - 1], "link"


CAMEL = re.compile(r"^_?[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*$")
SNAKE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$")


def classify(tok, ctx, origin, src):
    t = tok.strip().strip(",;")
    if origin == "fence":
        m = re.match(r"^make\s+([A-Za-z0-9_.-]+)", t)
        if m:
            return "R-5", m.group(1)
        m = re.search(r"\b(scripts/[\w./-]+\.py)", t)
        if m:
            return "R-6", m.group(1)
        m = re.search(r"-m\s+(pypost[\w.]*)", t)
        if m:
            return "R-2", m.group(1)
        return None, None
    if origin == "link":
        rel = t.split("#")[0]
        if rel.startswith(REPO + "/"):
            return "R-1", "/" + rel[len(REPO) + 1:]
        if not rel or rel.startswith("/"):
            return None, None
        return "R-1", "@" + os.path.normpath(os.path.join(os.path.dirname(src), rel))
    m = re.match(r"^make\s+([A-Za-z0-9_.-]+)$", t)
    if m:
        return "R-5", m.group(1)
    if re.search(r"[<>{}*$|\s]", t.replace(" ", "")) and not t.startswith("make "):
        return None, None
    if " " in t:
        return None, None
    t = re.sub(r"(:\d+([-–]\d+)?|#L\d+(-L\d+)?)$", "", t)
    if t.startswith(REPO + "/"):
        t = t[len(REPO) + 1:]
    if re.match(r"^tests/[\w/.-]+\.py(::[\w:\[\]-]+)?$", t):
        return "R-9", t
    if re.match(r"^scripts/[\w/.-]+$", t):
        return "R-6", t
    first = t.split("/")[0]
    if ("/" in t and (first in TOP or first.startswith("."))) or (t.endswith(EXT) and "(" not in t):
        if first.startswith((".cursor", ".claude", ".venv")):
            return "R-1x", t
        return "R-1", t
    if re.match(r"^pypost(\.[A-Za-z_]\w*)+$", t):
        return "R-2", t
    if re.match(r"^pypost_[a-z0-9_]+$", t) and not METRIC_CTX.search(ctx):
        return "R-10", t  # extension kind: Qt objectName / string identifier
    if METRIC_TOK.match(t) and (t.startswith("pypost_") or METRIC_CTX.search(ctx)):
        return "R-8", t
    if re.match(r"^[A-Za-z_][\w]*(\.[A-Za-z_]\w*)?\(\)?\)?$", t) or re.match(
            r"^[A-Za-z_]\w*\.[A-Za-z_]\w*(\(\))?$", t):
        return "R-4", t
    if CAMEL.match(t):
        return "R-3", t
    if SNAKE.match(t) and SETTINGS_CTX.search(ctx):
        return "R-7", t
    return None, None


def resolve(kind, tok, ix, src):
    if kind == "R-1":
        if tok.startswith("@"):
            p = tok[1:]
        elif tok.startswith("/"):
            p = tok[1:]
        else:
            p = tok
        p = p.rstrip("/")
        if p in ix.tracked or p in ix.dirs:
            return "Resolved", p
        if "/" not in p:
            hits = ix.base.get(p, [])
            if len(hits) == 1:
                return "Resolved", hits[0]
            if len(hits) > 1:
                return "Ambiguous", len(hits)
        if not tok.startswith(("@", "/")):
            rel = os.path.normpath(os.path.join(os.path.dirname(src), p))
            if rel in ix.tracked or rel in ix.dirs:
                return "Resolved", rel
            for pre in ("pypost/", "doc/dev/", "pypost/core/", "pypost/ui/"):
                if pre + p in ix.tracked:
                    return "Resolved", pre + p
        return "Broken", None
    if kind == "R-1x":
        return "Broken", "git-ignored"
    if kind == "R-2":
        parts = tok.split(".")
        for k in range(len(parts), 0, -1):
            mod = ".".join(parts[:k])
            if mod in ix.modules:
                rest = parts[k:]
                if not rest or rest[0] in ix.names:
                    return "Resolved", mod
                return "Broken", mod
        return "Broken", None
    if kind == "R-3":
        if tok in ix.names:
            return "Resolved", None
        if tok in ix.external:
            return "External", None
        return "Broken", None
    if kind == "R-4":
        name = tok.rstrip("()")
        if "." in name:
            a, b = name.split(".", 1)
            if name in ix.qual:
                return "Resolved", None
            if a in ix.external or a in ("self", "cls", "os", "sys", "json", "re", "time"):
                return "External", None
            if b in ix.names and a not in ix.names:
                return "Ambiguous", None
            return "Broken", None
        if name in ix.names:
            return "Resolved", None
        if name in ix.external:
            return "External", None
        return "Broken", None
    if kind == "R-5":
        return ("Resolved" if tok in ix.make else "Broken"), None
    if kind == "R-6":
        p = tok.split()[0]
        return ("Resolved" if p in ix.tracked or p in ix.dirs else "Broken"), None
    if kind == "R-7":
        if tok in ix.settings:
            return "Resolved", None
        if tok in ix.names:
            return "Ambiguous", None
        return "Broken", None
    if kind == "R-8":
        cand = {tok, re.sub(r"_(bucket|count|sum|created)$", "", tok)}
        cand |= {c[: -len("_total")] for c in cand if c.endswith("_total")}
        if cand & ix.metrics or {c + "_total" for c in cand} & ix.metrics:
            return "Resolved", None
        return "Broken", None
    if kind == "R-10":
        return ("Resolved" if tok in ix.strings or tok in ix.names else "Broken"), None
    if kind == "R-9":
        path, _, node = tok.partition("::")
        if path not in ix.tracked:
            return "Broken", None
        if node:
            n = re.sub(r"\[.*\]$", "", node)
            last = n.split("::")[-1]
            if n in ix.tests[path] or last in ix.tests[path]:
                return "Resolved", None
            return "Broken", "node"
        return "Resolved", None
    return "Broken", None


def main():
    commit = guard.head()[:8]
    ix = Index()
    inv = guard.inventory()
    scope = [p for p in inv if (p.startswith("doc/dev/") and not p.startswith("doc/dev/tech-debt/"))
             or p in ("AGENTS.md", "config/test/README.md", "tests/fixtures/legacy_collections/README.md",
                      "tech-debt-diff.md", "doc/adr/README.md",
                      "ai-tasks/00-tech-debt-consolidated.md")]
    per = {}
    with open(guard.out_path("s3_refs.jsonl"), "w") as out:
        for p in scope:
            c = collections.Counter()
            for line, tok, ctx, origin in tokens(guard.read(p)):
                kind, norm = classify(tok, ctx, origin, p)
                if not kind:
                    continue
                status, res = resolve(kind, norm, ix, p)
                c["found"] += 1
                c[status] += 1
                c[f"{kind}:{status}"] += 1
                out.write(json.dumps({"commit": commit, "doc": p, "line": line, "kind": kind,
                                      "token": norm, "status": status, "resolved_to": res}) + "\n")
            per[p] = c
    with open(guard.out_path("s3_summary.json"), "w") as fh:
        json.dump({"commit": commit, "files": len(scope), "per_file": per,
                   "index": {"symbols": len(ix.names), "classes": len(ix.classes),
                             "metrics": len(ix.metrics), "settings": len(ix.settings),
                             "make": len(ix.make), "modules": len(ix.modules),
                             "scripts": sorted(ix.scripts)}}, fh, indent=1)
    tot = collections.Counter()
    for c in per.values():
        tot.update(c)
    print(f"S-3 {commit} files={len(scope)} found={tot['found']} resolved={tot['Resolved']} "
          f"broken={tot['Broken']} ambiguous={tot['Ambiguous']} external={tot['External']}")


if __name__ == "__main__":
    main()
````

#### G-8 `scan/s3_confirm.py`

````python
"""S-3 confirmation pass (M-7 hand-confirmation, M-9 dating): classify every Broken reference.

Each Broken record becomes Confirmed (with removal/rename commit when history has one) or a
false positive with a reason code. Outputs: out/s3_confirmed.jsonl, out/s3_confirm_summary.json
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

RUNTIME = re.compile(r"(^|/)(settings|history|overlay|connections|library_connections|diagnostics|"
                     r"ui_snapshot|collections|collection|pypost-library|cli|env)\.(json|ya?ml)$|"
                     r"\.lock$|pytest-output\.txt$|\.mcp-library-save-journal\.json$|pyvenv\.cfg$")


# M-10: references presented as historical (removed/replaced wording, debt ledger rows), read by hand.
HISTORICAL = {("doc/dev/architecture.md", 156), ("doc/dev/template_service.md", 6),
              ("doc/dev/template_service.md", 230), ("doc/dev/template_service.md", 231),
              ("doc/dev/template_service.md", 249), ("ai-tasks/00-tech-debt-consolidated.md", 125)}


# Manual confirmation (M-7 "confirmed by hand"): tokens checked one by one and removed, with reason.
MANUAL_FP = {
    "pthread_join()": "FP-EXTERNAL-API", "PosixPath": "FP-EXTERNAL-API", "Backspace": "FP-KEY-NAME",
    "TerminateProcess": "FP-EXTERNAL-API", "Cookie": "FP-HTTP-HEADER", "CSafeLoader": "FP-EXTERNAL-API",
    "CTracer": "FP-EXTERNAL-API", "urllib3.PoolManager": "FP-EXTERNAL-API", "setsid()": "FP-EXTERNAL-API",
    "libqcocoa.dylib": "FP-EXTERNAL-API", "Unlinked": "FP-PROSE", "Property": "FP-EXTERNAL-API",
    "SslHandshakeFailedError": "FP-EXTERNAL-API", "HostNotFoundError": "FP-EXTERNAL-API",
    "SandboxedEnvironment": "FP-NEGATED-MENTION", "pypost/env-encryption": "FP-KEYRING-SERVICE-NAME",
    "askpass.py": "FP-RUNTIME", ".venv/": "FP-RUNTIME", ".venv/bin/python": "FP-RUNTIME",
    ".venv/bin/uv": "FP-RUNTIME", "inv_scan.py": "FP-SCRATCH-SCRIPT",
    "pypost/agent/module.py": "FP-PLACEHOLDER", "pypost/agent_extra/module.py": "FP-PLACEHOLDER",
    "tests/test_noop.py": "FP-TMP-FIXTURE", "tests/helpers/agent_e2e_tree.click_tree_row_by_text":
    "FP-MODULE-DOT-FUNCTION-OK", "tests/helpers/remote_collection_faults": "FP-MODULE-PATH-OK",
    "pypost/ui/main_window_signals.py:18,21,31": "FP-PATH-OK-LINE-LIST",
}


def code_corpus():
    words = set()
    for p in guard.tracked():
        if p.endswith(".py") and p.startswith(("pypost/", "scripts/", "tests/")):
            words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", guard.read(p)))
    return words


def deleted_paths():
    out = {}
    cur = None
    log = guard.git("log", "--diff-filter=DR", "--name-status", "--format=>%h %ad",
                    "--date=short", "--", "pypost", "tests", "scripts", "doc")
    for line in log.splitlines():
        if line.startswith(">"):
            cur = line[1:].split()
        elif line and cur:
            parts = line.split("\t")
            if parts[0] == "D":
                out.setdefault(parts[1], (cur[0], cur[1], None))
            elif parts[0].startswith("R"):
                out.setdefault(parts[1], (cur[0], cur[1], parts[2]))
    return out


def fp_reason(r, tracked_base):
    k, t = r["kind"], r["token"] or ""
    if k == "R-1":
        p = t.lstrip("@/")
        if any(x in p for x in ("...", "…", "path/to", "%2", "<", "{")) or p.startswith("tmp_path"):
            return "FP-PLACEHOLDER"
        if p.startswith(("~", "tmp/", ".git/", ".dist-info", ".coverage")) or RUNTIME.search(p):
            return "FP-RUNTIME"
        if re.fullmatch(r"\.[a-z]+", p):
            return "FP-EXTENSION"
        if re.fullmatch(r"(tools|resources|prompts)/(list|call|read)|\.\./x|a\.md|ci\.yml|dir/ci\.yml",
                        p):
            return "FP-PROTOCOL-OR-EXAMPLE"
        if "/" not in p and not p.endswith((".py", ".md")):
            return "FP-RUNTIME"
        base = os.path.basename(p.split("::")[0].split(":")[0])
        if p.startswith(("collections/", "environments/", "ms/")) or (
                "/" in p and not p.startswith(("pypost/", "tests/", "scripts/", "doc/", "core/",
                                               "ui/", "ai-tasks/", ".cursor", ".claude"))
                and base in tracked_base):
            return "FP-CONTEXT-RELATIVE"
    if k == "R-5" and t in ("PYTHON", "-p"):
        return "FP-PARSE"
    if k == "R-8" and not t.startswith("pypost_") and t not in ():
        return "FP-EXAMPLE-NAME"
    return None


def main():
    commit = guard.head()[:8]
    tracked = guard.tracked()
    tracked_base = {os.path.basename(p) for p in tracked}
    words = code_corpus()
    deleted = deleted_paths()
    recs = [json.loads(line) for line in open(guard.out_path("s3_refs.jsonl"))]
    out = []
    for r in recs:
        if r["status"] != "Broken":
            continue
        t = r["token"] or ""
        reason = fp_reason(r, tracked_base)
        if r["kind"] == "R-1":
            p = t.lstrip("@/")
            head = re.split(r"::|:(?=[A-Za-z_])", p)[0]
            if not reason and head != p and (head in tracked):
                sym = re.split(r"::|:", p)[-1]
                reason = "FP-PATH-OK-SYMBOL-OK" if sym in words else None
                if not reason:
                    r["note"] = f"path exists, symbol {sym} absent"
            for cand in (p, "pypost/" + p):
                if cand in deleted:
                    c, d, new = deleted[cand]
                    r["removed"] = {"commit": c, "date": d, "renamed_to": new}
                    break
        elif r["kind"] in ("R-3", "R-4", "R-7"):
            name = t.rstrip("()").split(".")[-1]
            if re.match(r"^Q[A-Z]", name):
                reason = "FP-QT-EXTERNAL"
            elif name in words:
                reason = "FP-TEXT-PRESENT"
        elif r["kind"] == "R-9":
            path = t.split("::")[0]
            if path in deleted:
                c, d, new = deleted[path]
                r["removed"] = {"commit": c, "date": d, "renamed_to": new}
            if path in tracked:
                r["note"] = "file exists, node absent"
                node = t.split("::")[-1]
                if not node or node in words:
                    reason = "FP-NODE-TEXT-PRESENT" if node else "FP-PARSE"
        if (r["doc"], r["line"]) in HISTORICAL:
            reason = "FP-HISTORICAL"
        if t in MANUAL_FP or t.lstrip("@/") in MANUAL_FP:
            reason = MANUAL_FP.get(t) or MANUAL_FP[t.lstrip("@/")]
        r["confirm"] = reason or "Confirmed"
        out.append(r)
    with open(guard.out_path("s3_confirmed.jsonl"), "w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    c = collections.Counter((r["kind"], r["confirm"]) for r in out)
    files = collections.Counter(r["doc"] for r in out if r["confirm"] == "Confirmed")
    with open(guard.out_path("s3_confirm_summary.json"), "w") as fh:
        json.dump({"commit": commit, "by_kind": {f"{a}|{b}": n for (a, b), n in c.items()},
                   "confirmed_per_file": files}, fh, indent=1)
    print(f"S-3c {commit} broken={len(out)} confirmed={sum(files.values())} "
          f"files_with_confirmed={len(files)}")


if __name__ == "__main__":
    main()
````

#### G-9 `scan/s5_lint.py`

````python
"""S-5 (M-18): Markdown rules L-1..L-5 (gate semantics) and X-1..X-12 (extra list).

Usage: s5_lint.py <repo> [--files <path>...]   (fixture mode prints records as JSON lines)
Outputs: out/s5_records.jsonl, out/s5_copy.jsonl, out/s5_summary.json
"""
import collections
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import md  # noqa: E402
from s6_links import extract_strict  # noqa: E402

# ---- BEGIN verbatim copy: scripts/lint_user_docs.py:24-72 (4727e37c) ----
_ATX_HEADER_NO_SPACE = re.compile(r"^#+[^ \t\n#]")
_SETEXT_UNDERLINE = re.compile(r"^[=\-]{3,}\s*$")
_UNORDERED_LIST_ASTERISK = re.compile(r"^(\s*)\*\s+")
_UNORDERED_LIST_PLUS = re.compile(r"^(\s*)\+\s+")


def lint_markdown_file(path: Path) -> list[str]:
    """Lint a markdown file and return a list of error strings."""
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    in_code_block = False

    for line_no, line in enumerate(lines, start=1):
        # Code fence tracking
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_code_block = not in_code_block

        # Trailing whitespace check (applies everywhere)
        if line.endswith(" ") or line.endswith("\t"):
            errors.append(f"{path}:{line_no}: trailing whitespace")

        if in_code_block:
            continue

        # Line length check (<= 100)
        if len(line) > 100:
            errors.append(
                f"{path}:{line_no}: line length {len(line)} exceeds 100 characters"
            )

        # ATX header checks
        if _ATX_HEADER_NO_SPACE.match(line):
            errors.append(
                f"{path}:{line_no}: invalid header (missing space after '#' in ATX header)"
            )
        if _SETEXT_UNDERLINE.match(line) and line_no > 1 and lines[line_no - 2].strip():
            errors.append(
                f"{path}:{line_no}: Setext header style forbidden; use ATX headers (# ...)"
            )

        # Bullet list consistency check (enforce '-' in doc/user/ and doc/README.md)
        if _UNORDERED_LIST_ASTERISK.match(line) or _UNORDERED_LIST_PLUS.match(line):
            errors.append(
                f"{path}:{line_no}: inconsistent bullet marker; use '-' for unordered list items"
            )

    return errors
# ---- END verbatim copy ----

COPY_RULE = {"trailing whitespace": "L-2", "line length": "L-1", "invalid header": "L-3",
             "Setext header": "L-4", "inconsistent bullet": "L-5"}
BAD_TEXT = {"here", "click here", "there", "link", "this link", "this", "this page", "more",
            "read more"}
TABLE_DELIM = re.compile(r"^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)+\|?\s*$")


def base_rules(lines, fence_mode="gate"):
    """L-1..L-5, own implementation of the gate semantics (independent of the copy)."""
    recs = []
    if fence_mode == "gate":
        inside = []
        flag = False
        for ln in lines:
            if ln.strip()[:3] in ("```", "~~~"):
                flag = not flag
            inside.append(flag)
    else:
        st, _, _ = md.fence_states(lines)
        inside = [s in ("open", "in") for s in st]  # gate counts the closing line as outside
    for i, ln in enumerate(lines):
        n = i + 1
        if ln[-1:] in (" ", "\t"):
            recs.append((n, "L-2"))
        if inside[i]:
            continue
        if len(ln) > 100:
            recs.append((n, "L-1"))
        if ln.startswith("#") and len(ln) > 1:
            k = len(ln) - len(ln.lstrip("#"))
            if k < len(ln) and ln[k] not in " \t\n#":
                recs.append((n, "L-3"))
        if (re.fullmatch(r"[=\-]{3,}\s*", ln) and i > 0 and lines[i - 1].strip()):
            recs.append((n, "L-4"))
        s = ln.lstrip()
        if s[:1] in ("*", "+") and len(s) > 1 and s[1] in " \t":
            recs.append((n, "L-5"))
    return recs


def extra_rules(raw, text, lines):
    recs = []
    if raw.startswith(b"\xef\xbb\xbf"):
        recs.append((1, "X-7"))
    else:
        try:
            raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            recs.append((1, "X-7"))
    if b"\r" in raw:
        recs.append((1, "X-8"))
    st, infos, unclosed = md.fence_states(lines)
    heads = list(md.atx_headings(lines, st))
    prev = None
    for i, lvl, _ in heads:
        if prev is not None and lvl > prev + 1:
            recs.append((i + 1, "X-1"))
        prev = lvl
    h1 = [i for i, lvl, _ in heads if lvl == 1]
    if not h1:
        recs.append((1, "X-2"))
    else:
        if heads[0][1] != 1:
            recs.append((heads[0][0] + 1, "X-2"))
        for i in h1[1:]:
            recs.append((i + 1, "X-2"))
    last = len(lines) - 1
    for i, _, _ in heads:
        if i > 0 and lines[i - 1].strip():
            recs.append((i + 1, "X-3"))
        if i < last and lines[i + 1].strip():
            recs.append((i + 1, "X-3"))
    for i, s in enumerate(st):
        indented = bool(re.match(r"^\s+", lines[i]))
        tag = "X-4/list" if indented else "X-4"
        if s == "open":
            if i > 0 and lines[i - 1].strip():
                recs.append((i + 1, tag))
            if not infos[i]:
                recs.append((i + 1, "X-6"))
        elif s == "close" and i < last and lines[i + 1].strip():
            recs.append((i + 1, tag))
    # tables
    i = 0
    while i < len(lines) - 1:
        if (st[i] is None and "|" in lines[i] and st[i + 1] is None
                and TABLE_DELIM.match(lines[i + 1]) and lines[i].strip()):
            start = i
            j = i + 2
            while j < len(lines) and st[j] is None and lines[j].strip() and "|" in lines[j]:
                j += 1
            if start > 0 and lines[start - 1].strip():
                recs.append((start + 1, "X-5"))
            if j < len(lines) and lines[j].strip():
                recs.append((j, "X-5"))
            i = j
        else:
            i += 1
    for line, kind, ltext, _ in extract_strict(text):
        if kind == "inline":
            t = re.sub(r"[`\s]+", " ", ltext).strip().strip(".,:;!?()[]\"'").strip().lower()
            if not t or t in BAD_TEXT:
                recs.append((line, "X-9"))
        elif kind == "image" and not ltext.strip():
            recs.append((line, "X-10"))
    for i, ln in enumerate(lines):
        if st[i] is None:
            for m in re.finditer(r"<img\b[^>]*>", ln, re.I):
                if not re.search(r"\balt=[\"'][^\"']+[\"']", m.group(0), re.I):
                    recs.append((i + 1, "X-10"))
            if "\t" in ln:
                recs.append((i + 1, "X-11"))
    if unclosed:
        recs.append((unclosed, "X-12"))
    return recs


def lint_file(full):
    with open(full, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    recs = base_rules(lines) + extra_rules(raw, text, lines)
    cm = base_rules(lines, fence_mode="commonmark")
    return sorted(recs), lines, (set(base_rules(lines)) ^ set(cm))


def main():
    if len(sys.argv) > 2 and sys.argv[2] == "--files":
        for f in sys.argv[3:]:
            recs, _, _ = lint_file(f)
            print(json.dumps({"file": os.path.basename(f), "records": recs}))
        return
    commit = guard.head()[:8]
    inv = guard.inventory()
    per = collections.defaultdict(collections.Counter)
    table_l1 = collections.Counter()
    linkonly_l1 = collections.Counter()
    fence_diff = {}
    copy_mismatch = []
    with open(guard.out_path("s5_records.jsonl"), "w") as out, \
            open(guard.out_path("s5_copy.jsonl"), "w") as cout:
        for p in inv:
            full = os.path.join(guard.REPO, p)
            recs, lines, diff = lint_file(full)
            if diff:
                fence_diff[p] = len(diff)
            for n, rule in recs:
                out.write(json.dumps({"commit": commit, "path": p, "line": n, "rule": rule}) + "\n")
                per[p][rule] += 1
                if rule == "L-1":
                    s = lines[n - 1].strip()
                    if s.startswith("|"):
                        table_l1[p] += 1
                    elif re.fullmatch(r"[-*\d.\s]*\[[^\]]*\]\([^)]*\)[.,;]?", s):
                        linkonly_l1[p] += 1
            copy = []
            for e in lint_markdown_file(Path(full)):
                m = re.match(r"^.*?:(\d+): (.*)$", e)
                rule = next(v for k, v in COPY_RULE.items() if m.group(2).startswith(k))
                copy.append((int(m.group(1)), rule))
                cout.write(json.dumps([p, int(m.group(1)), rule]) + "\n")
            mine = sorted((n, r) for n, r in recs if r.startswith("L-"))
            if mine != sorted(copy):
                copy_mismatch.append(p)
    summary = {"commit": commit, "files": len(inv), "per_file": per,
               "table_l1": table_l1, "linkonly_l1": linkonly_l1, "fence_diff": fence_diff,
               "copy_mismatch": copy_mismatch}
    with open(guard.out_path("s5_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    tot = collections.Counter()
    for c in per.values():
        tot.update(c)
    print(f"S-5 {commit} files={len(inv)} copy_mismatch={len(copy_mismatch)} totals={dict(tot)}")


if __name__ == "__main__":
    main()
````

#### G-10 `scan/s6_links.py`

````python
"""S-6 (M-19, M-4): links and anchors (strict + parity), verbatim gate copy, reachability.

Usage: s6_links.py <repo> [--fixture <file> <virtual-src-rel>]
Outputs: out/s6_strict.jsonl, out/s6_parity.jsonl, out/s6_copy.jsonl, out/s6_summary.json
"""
import collections
import json
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import md  # noqa: E402

# ---- BEGIN verbatim copy: scripts/check_user_docs_links.py:26-98 (4727e37c) ----
_LINK_PATTERN = re.compile(r"\[([^\]]*)\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
_EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "conversation:", "file:")


def slugify(text: str) -> str:
    """Convert heading text to GitHub Markdown anchor slug."""
    # Strip markdown links inside heading: [text](url) -> text
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    # Strip code backticks, punctuation
    text = re.sub(r"[^\w\s-]", "", text.lower())
    # Replace whitespace/underscores with hyphens
    slug = re.sub(r"[\s_]+", "-", text.strip())
    return slug


def extract_anchors(path: Path) -> set[str]:
    """Extract heading slugs and HTML name/id attributes from a markdown file."""
    text = path.read_text(encoding="utf-8")
    anchors: set[str] = set()
    for line in text.splitlines():
        # Match ATX heading: # Heading
        m = re.match(r"^#+\s+(.*)", line)
        if m:
            heading = m.group(1).strip()
            anchors.add(slugify(heading))
        # Match HTML anchors: <a id="..." name="...">
        for tag_match in re.finditer(r'<[a-zA-Z0-9_-]+\s+[^>]*?(?:id|name)=["\']([^"\']+)["\']', line):
            anchors.add(tag_match.group(1))
    return anchors


def check_file_links(file_path: Path) -> list[str]:
    """Check all relative links in a single markdown file."""
    errors: list[str] = []
    text = file_path.read_text(encoding="utf-8")

    # Cache target anchors
    anchor_cache: dict[Path, set[str]] = {}

    for line_no, line in enumerate(text.splitlines(), start=1):
        for m in _LINK_PATTERN.finditer(line):
            target = m.group(2).strip()
            if target.startswith(_EXTERNAL_SCHEMES):
                continue

            if "#" in target:
                file_part, anchor_part = target.split("#", 1)
            else:
                file_part, anchor_part = target, ""

            if file_part:
                dest_path = (file_path.parent / file_part).resolve()
            else:
                dest_path = file_path.resolve()

            if not dest_path.exists():
                errors.append(
                    f"{file_path}:{line_no}: broken relative link target '{target}' "
                    f"(file not found: {dest_path})"
                )
                continue

            if anchor_part:
                if dest_path not in anchor_cache:
                    anchor_cache[dest_path] = extract_anchors(dest_path)
                valid_anchors = anchor_cache[dest_path]
                if anchor_part not in valid_anchors:
                    errors.append(
                        f"{file_path}:{line_no}: broken anchor '#{anchor_part}' in '{target}' "
                        f"(valid anchors in {dest_path.name}: {sorted(valid_anchors)})"
                    )

    return errors
# ---- END verbatim copy ----

REPO = guard.REPO
INLINE = re.compile(
    r"(!?)\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
REFDEF = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*<?([^\s>]+)>?")
AUTOLINK = re.compile(r"<((?:https?|mailto|file|ftp):[^>\s]+)>")
HTMLATTR = re.compile(r"\b(?:href|src)=[\"']([^\"']+)[\"']")
SPECIAL = ("ai-tasks/", "ai-sprints/", "ai-tasks/_audit/")

_ignore_cache = {}


def is_ignored(rel):
    if rel not in _ignore_cache:
        try:
            guard.git("check-ignore", "-q", "--", rel)
            _ignore_cache[rel] = True
        except subprocess.CalledProcessError:
            _ignore_cache[rel] = False
    return _ignore_cache[rel]


def _blocks(lines, states):
    """Group lines outside fences into blocks (paragraph-level; table/heading lines alone)."""
    block = []
    for i, raw in enumerate(lines):
        if states[i] is not None or not raw.strip():
            if block:
                yield block
            block = []
            continue
        s = raw.lstrip()
        if s.startswith(("|", "#")):
            if block:
                yield block
            yield [i]
            block = []
            continue
        block.append(i)
    if block:
        yield block


def extract_strict(text):
    """Strict mode: inline links/images (CommonMark: may span lines inside a paragraph),
    reference definitions, autolinks, HTML href/src; fenced code and code spans excluded."""
    lines = text.splitlines()
    states, _, _ = md.fence_states(lines)
    out = []
    for block in _blocks(lines, states):
        clean = [md.blank_code_spans(lines[i]) for i in block]
        joined = "\n".join(clean)
        original = "\n".join(lines[i] for i in block)  # same offsets; code spans kept
        starts, pos = [], 0
        for c in clean:
            starts.append(pos)
            pos += len(c) + 1

        def line_of(off):
            k = 0
            while k + 1 < len(starts) and starts[k + 1] <= off:
                k += 1
            return block[k] + 1

        for m in INLINE.finditer(joined):
            tgt = m.group(3)
            if tgt.startswith("<") and tgt.endswith(">"):
                tgt = tgt[1:-1]
            out.append((line_of(m.start()), "image" if m.group(1) else "inline",
                        " ".join(original[m.start(2):m.end(2)].split()), tgt))
        for k, line in enumerate(clean):
            m = REFDEF.match(line)
            if m:
                out.append((block[k] + 1, "refdef", m.group(1), m.group(2)))
            for m in AUTOLINK.finditer(line):
                out.append((block[k] + 1, "autolink", "", m.group(1)))
            for m in HTMLATTR.finditer(line):
                out.append((block[k] + 1, "html", "", m.group(1)))
    out.sort(key=lambda r: r[0])
    return out


class Ctx:
    def __init__(self):
        self.tracked = guard.tracked()
        self.dirs = set()
        for p in self.tracked:
            parts = p.split("/")
            for k in range(1, len(parts)):
                self.dirs.add("/".join(parts[:k]))
        self.gh_cache = {}
        self.repo_cache = {}

    def anchors(self, rel):
        if rel not in self.gh_cache:
            full = os.path.join(REPO, rel)
            with open(full, encoding="utf-8", errors="replace") as fh:
                t = fh.read()
            self.gh_cache[rel] = md.gh_anchors(t)
            self.repo_cache[rel] = extract_anchors(Path(full))
        return self.gh_cache[rel], self.repo_cache[rel]


def classify(ctx, src_rel, target):
    t = urllib.parse.unquote(target)
    low = t.lower()
    rec = {"target": target}
    if low.startswith(("http://", "https://", "mailto:", "ftp:")):
        rec["class"] = "external"
        return rec
    if low.startswith("file:"):
        rec["class"] = "file-url"
        path = re.sub(r"^file://", "", t).split("#")[0]
        rel = path[len(REPO) + 1:] if path.startswith(REPO + "/") else None
        rec["fileurl_repo_rel"] = rel
        rel = rel.rstrip("/") if rel else rel
        rec["fileurl_tracked"] = bool(rel and (rel in ctx.tracked or rel in ctx.dirs))
        return rec
    if re.match(r"^[a-z][a-z0-9+.-]*:", low):
        rec["class"] = "other-scheme"
        return rec
    if t.startswith("/"):
        rec["class"] = "root-absolute"
        return rec
    file_part, _, anchor = t.partition("#")
    rec["anchor"] = anchor
    if not file_part:
        rec["class"] = "same-file anchor"
        dest = src_rel
    else:
        rec["class"] = "relative"
        joined = os.path.normpath(os.path.join(os.path.dirname(src_rel), file_part))
        dest = joined
    if dest.startswith("..") or os.path.isabs(dest):
        rec.update(status="Outside repository", cause="outside repository", dest=dest)
        return rec
    rec["dest"] = dest
    rec["special"] = next((s.rstrip("/") for s in reversed(SPECIAL) if dest.startswith(s)), None)
    full = os.path.join(REPO, dest)
    if dest in ctx.tracked or dest in ctx.dirs or dest == ".":
        rec["status"] = "Resolved"
    elif os.path.exists(full) or is_ignored(dest):
        rec["status"] = "Local-only" if os.path.exists(full) else "Missing"
        rec["cause"] = "git-ignored path" if is_ignored(dest) else "untracked path"
    else:
        rec["status"] = "Missing"
        rec["cause"] = "missing file"
        tail = re.sub(r"^(\.\./)+", "", file_part)
        anc = os.path.dirname(src_rel)
        while True:
            cand = os.path.normpath(os.path.join(anc, tail))
            if cand in ctx.tracked or cand in ctx.dirs:
                rec["cause"] = "wrong relative depth"
                rec["depth_fix"] = cand
                break
            if anc in ("", "."):
                break
            anc = os.path.dirname(anc)
    if rec["status"] == "Resolved" and anchor:
        if dest.endswith(".md") and dest in ctx.tracked:
            gh, rp = ctx.anchors(dest)
            g, r = anchor in gh, anchor in rp
            rec["anchor_gh"], rec["anchor_repo"] = g, r
            if g and r:
                rec["anchor_status"] = "ok"
            elif not g and not r:
                rec["anchor_status"] = "broken"
                rec["cause"] = "broken anchor"
            else:
                rec["anchor_status"] = "slug disagreement"
                rec["cause"] = "slug disagreement"
        else:
            rec["anchor_status"] = "line anchor, not checked"
    return rec


def scan_strict(ctx, text, src_rel):
    recs = []
    for line, kind, ltext, target in extract_strict(text):
        r = classify(ctx, src_rel, target)
        r.update(src=src_rel, line=line, kind=kind, text=ltext)
        recs.append(r)
    return recs


def scan_parity(text, src_full):
    """Independent re-implementation of the gate semantics (repo pattern, no fence exclusion)."""
    errs = []
    src_dir = os.path.dirname(src_full)
    for n, line in enumerate(text.splitlines(), start=1):
        for m in _LINK_PATTERN.finditer(line):
            target = m.group(2).strip()
            if target.startswith(("http://", "https://", "mailto:", "conversation:", "file:")):
                continue
            fp, sep, anc = target.partition("#")
            dest = os.path.realpath(os.path.join(src_dir, fp)) if fp else os.path.realpath(src_full)
            if not os.path.exists(dest):
                errs.append((n, "link", target))
                continue
            if sep and anc:
                with open(dest, encoding="utf-8") as fh:
                    t = fh.read()
                valid = set()
                for ln in t.splitlines():
                    mm = re.match(r"^#+\s+(.*)", ln)
                    if mm:
                        h = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", mm.group(1).strip())
                        h = re.sub(r"[^\w\s-]", "", h.lower())
                        valid.add(re.sub(r"[\s_]+", "-", h.strip()))
                    for tm in re.finditer(
                            r'<[a-zA-Z0-9_-]+\s+[^>]*?(?:id|name)=["\']([^"\']+)["\']', ln):
                        valid.add(tm.group(1))
                if anc not in valid:
                    errs.append((n, "anchor", target))
    return errs


def copy_errors(src_full):
    out = []
    for e in check_file_links(Path(src_full)):
        m = re.match(r"^.*?:(\d+): broken (relative link target|anchor) '#?(.*?)'(?: in '(.*?)')?",
                     e)
        kind = "link" if m.group(2).startswith("relative") else "anchor"
        target = m.group(3) if kind == "link" else m.group(4)
        out.append((int(m.group(1)), kind, target))
    return out


def main():
    commit = guard.head()[:8]
    ctx = Ctx()
    if len(sys.argv) > 2 and sys.argv[2] == "--fixture":
        fx, vsrc = sys.argv[3], sys.argv[4]
        with open(fx, encoding="utf-8") as fh:
            recs = scan_strict(ctx, fh.read(), vsrc)
        for r in recs:
            print(json.dumps(r))
        return
    inv = guard.inventory()
    inv_set = set(inv)
    strict_all, parity_all, copy_all = [], [], []
    for p in inv:
        text = guard.read(p)
        full = os.path.join(REPO, p)
        strict_all += scan_strict(ctx, text, p)
        parity_all += [(p,) + e for e in scan_parity(text, full)]
        copy_all += [(p,) + e for e in copy_errors(full)]
    with open(guard.out_path("s6_strict.jsonl"), "w") as fh:
        for r in strict_all:
            r["commit"] = commit
            fh.write(json.dumps(r) + "\n")
    with open(guard.out_path("s6_parity.jsonl"), "w") as fh:
        for e in parity_all:
            fh.write(json.dumps(e) + "\n")
    with open(guard.out_path("s6_copy.jsonl"), "w") as fh:
        for e in copy_all:
            fh.write(json.dumps(e) + "\n")
    # M-4 reachability
    edges = collections.defaultdict(set)
    for r in strict_all:
        d = r.get("dest")
        if r.get("status") == "Resolved" and d in inv_set and d != r["src"]:
            edges[r["src"]].add(d)
    roots = ["README.md", "doc/README.md", "doc/dev/README.md", "doc/user/README.md",
             "doc/adr/README.md"]
    direct = set().union(*(edges[x] for x in roots)) | set(roots)
    seen, frontier = set(roots), list(roots)
    while frontier:
        nxt = []
        for n in frontier:
            for d in edges[n]:
                if d not in seen:
                    seen.add(d)
                    nxt.append(d)
        frontier = nxt
    devfiles = [p for p in inv if p.startswith("doc/dev/") and p != "doc/dev/README.md"]
    toc_missing = sorted(p for p in devfiles if p not in edges["doc/dev/README.md"])
    summary = {
        "commit": commit, "files": len(inv), "links": len(strict_all),
        "parity_eq_copy": sorted(parity_all) == sorted(copy_all),
        "parity_errors": len(parity_all), "copy_errors": len(copy_all),
        "reachable": sorted(seen), "direct": sorted(direct),
        "orphans": sorted(set(inv) - seen),
        "indirect_only": sorted(seen - direct),
        "toc_dev_total": len(devfiles), "toc_missing": toc_missing,
        "edges": {k: sorted(v) for k, v in edges.items()},
    }
    with open(guard.out_path("s6_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    print(f"S-6 {commit} files={len(inv)} links={len(strict_all)} parity={len(parity_all)} "
          f"copy={len(copy_all)} eq={summary['parity_eq_copy']} orphans={len(summary['orphans'])} "
          f"toc_missing={len(toc_missing)}/{len(devfiles)}")


if __name__ == "__main__":
    main()
````

#### G-11 `scan/s7_shapes.py`

````python
"""S-7 (M-21): verifier replica, roadmap shapes, buckets, hidden violations.

Outputs: out/s7_shapes.jsonl, out/s7_summary.json
"""
import collections
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

# ---- BEGIN verbatim copy: scripts/verify_ai_task_artifacts.py:21-69 (4727e37c) ----
STANDARD_FILES: tuple[str, ...] = (
    "00-roadmap.md",
    "10-requirements.md",
    "20-architecture.md",
    "40-code-cleanup.md",
    "50-observability.md",
    "60-tech-debt.md",
)

AUDIT_FILES: tuple[str, ...] = (
    "00-roadmap.md",
    "10-requirements.md",
    "20-architecture.md",
    "30-audit-report.md",
    "40-code-cleanup.md",
    "50-observability.md",
    "60-tech-debt.md",
)

CODE_AUDIT_TASKS = frozenset(f"PYPOST-{number}" for number in range(684, 690))

_COLLAPSED_STEP_RE = re.compile(
    r"^\s*-\s*\[(?P<mark>x| )\]\s+\*?\*?STEP\s+1[\-–]8",
    re.IGNORECASE | re.MULTILINE,
)
_STEP_LINE_RE = re.compile(
    r"^\s*-\s*\[(?P<mark>x| )\]\s+\*?\*?STEP\s+(?P<number>\d+)\s*:",
    re.IGNORECASE | re.MULTILINE,
)


def required_files_for_task(task_id: str) -> tuple[str, ...]:
    if task_id in CODE_AUDIT_TASKS:
        return AUDIT_FILES
    return STANDARD_FILES


def is_roadmap_completed(roadmap_text: str) -> bool:
    collapsed = _COLLAPSED_STEP_RE.search(roadmap_text)
    if collapsed is not None:
        return collapsed.group("mark").lower() == "x"

    step_status: dict[int, bool] = {}
    for match in _STEP_LINE_RE.finditer(roadmap_text):
        step_status[int(match.group("number"))] = match.group("mark").lower() == "x"

    if not step_status:
        return False
    return all(step_status.get(step, False) for step in range(1, 9))
# ---- END verbatim copy ----

CHECKBOX_STEP = re.compile(r"^\s*-\s*\[(?P<mark>[^\]])\]\s+\*?\*?STEP\s+(?P<number>\d+)",
                           re.IGNORECASE | re.MULTILINE)
COMMIT_X = re.compile(r"^\s*-\s*\[[xX]\]\s+\*?\*?COMMIT", re.MULTILINE)


def shape_of(text):
    if is_roadmap_completed(text):
        return 2
    coll = _COLLAPSED_STEP_RE.search(text)
    if coll is not None and coll.group("mark") == " ":
        return 3
    boxes = [(m.group("mark").lower(), int(m.group("number"))) for m in CHECKBOX_STEP.finditer(text)]
    if not boxes:
        return 4
    parse = {}
    for m in _STEP_LINE_RE.finditer(text):
        parse[int(m.group("number"))] = m.group("mark").lower() == "x"
    if not parse:
        return 5
    if all(parse.get(s, False) for s in range(1, 8)) and not any(n == 8 for _, n in boxes):
        return 6
    if any(mk in (" ", "/") for mk, _ in boxes):
        return 7
    return 8


def bucket_of(text):
    boxes = [(m.group("mark").lower(), int(m.group("number"))) for m in CHECKBOX_STEP.finditer(text)]
    nums = {n for _, n in boxes}
    if COMMIT_X.search(text) or (boxes and all(mk == "x" for mk, _ in boxes)
                                 and all(s in nums for s in range(1, 8))):
        return "Closed-unrecognized"
    coll = _COLLAPSED_STEP_RE.search(text)
    if any(mk in (" ", "/") for mk, _ in boxes) or (coll and coll.group("mark") == " "):
        return "Open"
    return "Indeterminate"


NAMES = {1: "No roadmap", 2: "Complete (verifier)", 3: "Collapsed open", 4: "No step lines",
         5: "Nonstandard syntax", 6: "Seven-step", 7: "Partial",
         8: "Missing step line(s) / Other"}


def main():
    commit = guard.head()[:8]
    tracked_dirs = set()
    for p in guard.git("ls-files", "ai-tasks").splitlines():
        parts = p.split("/")
        if len(parts) > 2 and parts[1].startswith("PYPOST-"):
            tracked_dirs.add(parts[1])
    root = Path(guard.REPO) / "ai-tasks"
    rows = []
    for d in sorted(root.iterdir()):
        if not d.is_dir() or not d.name.startswith("PYPOST-"):
            continue
        rm = d / "00-roadmap.md"
        files = {f.name for f in d.iterdir() if f.is_file()}
        if not rm.is_file():
            shape, bucket = 1, "Indeterminate"
        else:
            text = rm.read_text(encoding="utf-8")
            shape = shape_of(text)
            bucket = None if shape == 2 else bucket_of(text)
        missing = sorted(f for f in required_files_for_task(d.name) if f not in files)
        rows.append({"commit": commit, "task": d.name, "tracked": d.name in tracked_dirs,
                     "shape": shape, "shape_name": NAMES[shape], "bucket": bucket,
                     "missing": missing, "has_60": "60-tech-debt.md" in files,
                     "has_roadmap": rm.is_file(), "audit_rule": d.name in CODE_AUDIT_TASKS})
    with open(guard.out_path("s7_shapes.jsonl"), "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    shapes = collections.Counter(r["shape"] for r in rows)
    split = collections.defaultdict(collections.Counter)
    for r in rows:
        if r["shape"] != 2:
            split[r["shape"]][r["bucket"]] += 1
    hidden = {r["task"]: r["missing"] for r in rows
              if r["bucket"] == "Closed-unrecognized" and r["missing"]}
    complete_viol = {r["task"]: r["missing"] for r in rows if r["shape"] == 2 and r["missing"]}
    examples = {}
    for r in rows:
        examples.setdefault(r["shape"], r["task"])
    summary = {
        "commit": commit, "disk": len(rows), "tracked": sum(r["tracked"] for r in rows),
        "completed": shapes[2], "shapes": {NAMES[k]: shapes[k] for k in sorted(NAMES)},
        "split": {NAMES[k]: dict(v) for k, v in sorted(split.items())},
        "examples": {NAMES[k]: v for k, v in examples.items()},
        "hidden_violations": hidden, "complete_violations": complete_viol,
        "no_roadmap": [r["task"] for r in rows if not r["has_roadmap"]],
        "tracked_with_roadmap": sum(r["tracked"] and r["has_roadmap"] for r in rows),
        "tracked_with_60": sum(r["tracked"] and r["has_60"] for r in rows),
        "untracked": [r["task"] for r in rows if not r["tracked"]],
        "audit_tasks": {t: next((r["shape_name"] for r in rows if r["task"] == t), None)
                        for t in ["PYPOST-%d" % n for n in list(range(684, 692))
                                  + list(range(1613, 1621))]},
    }
    with open(guard.out_path("s7_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    print(f"S-7 {commit} disk={len(rows)} tracked={summary['tracked']} completed={shapes[2]} "
          f"shapes={summary['shapes']} hidden={len(hidden)}")


if __name__ == "__main__":
    main()
````

#### G-12 `scan/s8_history.py`

````python
"""S-8 (M-16): major-change candidates from git history (entry points, deps, module clusters,
first concurrency/IPC primitives, new doc/dev guides). Output: out/s8_history.json
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

SINCE = "2026-07-14"
PRIMS = ["subprocess", "multiprocessing", "socket", "threading.Thread", "asyncio.start_server",
         "uvicorn", "QLocalServer", "keyring", "opentelemetry"]


def first_commit(term):
    out = guard.git("log", "--reverse", "-S" + term, "--format=%h %ad %s", "--date=short", "--",
                    "pypost")
    lines = [ln for ln in out.splitlines() if ln]
    return lines[0] if lines else None


def main():
    commit = guard.head()[:8]
    # (a) entry points and (b) dependencies from pyproject history
    log = guard.git("log", "-p", "--format=>%h %ad %s", "--date=short", "--", "pyproject.toml")
    eps, deps, cur = [], [], None
    for ln in log.splitlines():
        if ln.startswith(">"):
            cur = ln[1:]
        elif re.match(r"^\+[a-z0-9-]+\s*=\s*\"pypost", ln):
            eps.append((cur, ln[1:].strip()))
        elif re.match(r"^\+\s*\"[A-Za-z0-9_.\[\]-]+\s*[<>=~!]", ln):
            deps.append((cur, ln[1:].strip()))
    # (c) module clusters added since SINCE
    added = guard.git("log", f"--since={SINCE}", "--diff-filter=A", "--name-only", "--format=>%h %ad %s",
                      "--date=short", "--", "pypost")
    clusters = collections.defaultdict(list)
    cur = None
    keys = collections.defaultdict(set)
    for ln in added.splitlines():
        if ln.startswith(">"):
            cur = ln[1:]
        elif ln.endswith(".py"):
            stem = os.path.basename(ln)[:-3].split("_")[0]
            sub = os.path.dirname(ln)
            k = f"{sub}:{stem}"
            clusters[k].append(ln)
            keys[k].update(re.findall(r"PYPOST-\d+", cur or ""))
    big = {k: {"modules": len(v), "keys": sorted(keys[k])[:12]} for k, v in clusters.items()
           if len(v) >= 3}
    # (d) first introduction of process / IPC / listener primitives
    prims = {t: first_commit(t) for t in PRIMS}
    # (f) doc/dev guides added since SINCE
    guides = guard.git("log", f"--since={SINCE}", "--diff-filter=A", "--name-only", "--format=",
                       "--", "doc/dev")
    guides = sorted({g for g in guides.splitlines() if g.endswith(".md")})
    out = {"commit": commit, "entry_points": eps, "deps_added": deps[-60:], "clusters": big,
           "primitives_first": prims, "guides_added_since": len(guides),
           "modules_added_since": sum(len(v) for v in clusters.values())}
    with open(guard.out_path("s8_history.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(f"S-8 {commit} entry_points={len(eps)} deps={len(deps)} clusters>=3={len(big)} "
          f"modules_added_since={out['modules_added_since']} guides_added_since={len(guides)}")


if __name__ == "__main__":
    main()
````

#### G-13 `scan/make_fixtures.py`

````python
"""Write SC-5 / SC-6 seeded fixtures under out/fixtures/ (guarded: writes only inside out/)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

LINT = os.path.join(guard.OUT, "fixtures", "lint")
LINKS = os.path.join(guard.OUT, "fixtures", "links")
H = "# Fixture\n\nIntro paragraph.\n\n"
LONG = "word " * 20 + "x"  # 101 characters
FIX = {
    "clean": (H + "A [descriptive link](https://example.com).\n\n## Section\n\n- item\n\n"
              "```text\ncode\n```\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n![alt text](i.png)\n"),
    "L-1": H + LONG + "\n",
    "L-2": H + "Trailing space. \n",
    "L-3": H + "#NoSpace\n",
    "L-4": H + "Setext text\n---\n",
    "L-5": H + "* star item\n",
    "X-1": H + "### Skipped level\n",
    "X-2": H + "# Second top-level heading\n",
    "X-3": H + "## Heading\nText right after.\n",
    "X-4": H + "Text before fence.\n```text\ncode\n```\n",
    "X-5": H + "Text before table.\n| A | B |\n| --- | --- |\n| 1 | 2 |\n",
    "X-6": H + "```\ncode\n```\n",
    "X-7": None,  # binary, below
    "X-8": H + "Carriage return line.\r\n",
    "X-9": H + "See [here](https://example.com).\n",
    "X-10": H + "![](i.png)\n",
    "X-11": H + "Tab\there.\n",
    "X-12": H + "```text\nunclosed\n",
}
LINKFIX = """# Link fixture

- [missing file](does_not_exist_zz.md)
- [ignored path](../../.cursor/lsr/do-markdown.md)
- [outside repository](../../../etc/hosts)
- [wrong depth](user/README.md)
- [broken anchor](../README.md#no-such-anchor-zz)
- [slug disagreement](agent_dialog_settle.md#why-not-wait_for_snapshot--wait_for_widget)
- [file url](file:///home/src/README.md)
- [root absolute](/README.md)
- [external](https://example.com)
- [resolved link](../README.md)
- [resolved anchor](../README.md#user-guide)
"""


def main():
    os.makedirs(LINT, exist_ok=True)
    os.makedirs(LINKS, exist_ok=True)
    for name, body in FIX.items():
        path = os.path.join(LINT, f"{name}.md")
        with open(path, "wb") as fh:
            if body is None:
                fh.write((H + "Bad byte: ").encode() + b"\xff" + b"\n")
            else:
                fh.write(body.encode("utf-8"))
    with open(os.path.join(LINKS, "links.md"), "w", encoding="utf-8") as fh:
        fh.write(LINKFIX)
    print(f"fixtures: {len(FIX)} lint, 1 link file (11 links)")


if __name__ == "__main__":
    main()
````

#### G-14 `scan/p3_priority.py`

````python
"""Phase 3 priority-set evidence roll-up (M-8 support): per file, confirmed stale references,
broken links and anchors, file:// links, and S-4 count/as-of flags. Read-only; reads out/*.jsonl."""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

PRIORITY = ["doc/dev/README.md", "doc/dev/setup.md", "doc/dev/architecture.md",
            "doc/dev/presenter_architecture.md", "doc/dev/testability.md", "doc/dev/testing.md",
            "doc/dev/user_guide.md", "AGENTS.md", "doc/dev/solid_audit.md",
            "doc/dev/environment_storage_async.md", "doc/dev/mcp_integration.md",
            "doc/dev/sensitive_data_masking_policy.md", "doc/dev/mcp_trust_model.md",
            "doc/dev/template_service.md", "doc/dev/collection_tree_actions.md",
            "doc/dev/request_execution.md", "doc/dev/daemon.md", "doc/dev/websocket_architecture.md",
            "doc/dev/git_library_service.md", "doc/dev/library_manager_ui.md",
            "doc/dev/library_manifest_and_overlay.md", "doc/dev/mcp_concurrent_multiserver.md",
            "doc/dev/mcp_process_isolation.md", "doc/dev/zombie_thread_registry.md",
            "doc/dev/agent_lifecycle.md", "doc/dev/agent_ui_actions_mcp.md", "doc/dev/mcp_proxy.md",
            "doc/dev/ai_task_artifacts_verification.md", "doc/dev/tech_debt_inventory.md",
            "doc/dev/tech_debt_jira_sync.md", "doc/dev/documentation_audit.md"]


def load(name):
    return [json.loads(x) for x in open(guard.out_path(name))]


def main():
    conf = collections.defaultdict(list)
    for r in load("s3_confirmed.jsonl"):
        if r["confirm"] == "Confirmed":
            conf[r["doc"]].append(f'{r["line"]}:{r["token"]}')
    links = collections.defaultdict(lambda: collections.Counter())
    for r in load("s6_strict.jsonl"):
        if r["class"] == "file-url":
            links[r["src"]]["file-url"] += 1
        if r.get("status") == "Missing":
            links[r["src"]]["broken-link"] += 1
        if r.get("anchor_status") in ("broken", "slug disagreement"):
            links[r["src"]]["anchor-" + r["anchor_status"]] += 1
    s4 = collections.defaultdict(collections.Counter)
    for r in load("s4_flags.jsonl"):
        if not r.get("historical"):
            s4[r["doc"]][r["kind"]] += 1
    out = {}
    for p in PRIORITY:
        n = len(guard.read(p).splitlines())
        out[p] = {"lines": n, "confirmed": conf.get(p, []), "links": dict(links.get(p, {})),
                  "s4": dict(s4.get(p, {}))}
        print(f'{p} lines={n} conf={len(conf.get(p, []))} links={dict(links.get(p, {}))} '
              f's4={dict(s4.get(p, {}))}')
    print("total lines", sum(v["lines"] for v in out.values()))
    with open(guard.out_path("p3_priority.json"), "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    main()
````

#### G-15 `scan/gen_evidence.py`

````python
"""Generate 31-audit-evidence.md (E-1..E-9) from the scanner outputs in out/. Read-only on the repo.

Output: out/31-audit-evidence.md (copied into ai-tasks/PYPOST-1619/ by hand after review).
"""
import collections
import json
import re
import textwrap
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402


def load(name):
    return [json.loads(x) for x in open(guard.out_path(name))]


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def table(lines, header, rows):
    if lines and lines[-1] != "":
        lines.append("")
    lines.append("| " + " | ".join(header) + " |")
    lines.append("| " + " | ".join("---" for _ in header) + " |")
    for r in rows:
        lines.append("| " + " | ".join(cell(c) for c in r) + " |")
    lines.append("")


def main():
    commit = guard.head()[:8]
    inv = load("s1_inventory.jsonl")
    s6 = json.load(open(guard.out_path("s6_summary.json")))
    reach, direct = set(s6["reachable"]), set(s6["direct"])
    L = ["# PYPOST-1619: Audit Evidence (`E-1`–`E-9`)", "",
         f"Generated by `scan/gen_evidence.py` from the scanner outputs at audit commit `{commit}`.",
         "Companion to [30-audit-report.md](30-audit-report.md); every table here is summarized",
         "there. Paths are repository-relative. `Yes`/`No` gate columns mean the file is (not) in",
         "the default target list of `scripts/lint_user_docs.py` (format) or",
         "`scripts/check_user_docs_links.py` (links)."]

    # E-1 inventory
    L += ["", "## E-1 Documentation inventory (`FR-1`, `AC-2`)", "",
          f"`{len(inv)}` files. Reach: `D` = linked directly from an index (`README.md`,",
          "`doc/README.md`, `doc/user/README.md`, `doc/dev/README.md`, `doc/adr/README.md`),",
          "`I` = reachable only through other documents, `O` = orphan (no inbound link)."]
    L += ["", "Subject overrides after review (the `S-1` keyword rule put three entry documents under",
          "`workflow/audit`): `README.md` and `doc/README.md` are `general` (product overview and",
          "documentation hub); `config/test/README.md` is `testing` (MCP test configuration)."]
    subj_fix = {"README.md": "general", "doc/README.md": "general", "config/test/README.md": "testing"}
    rows = []
    for r in sorted(inv, key=lambda x: x["path"]):
        p = r["path"]
        r = dict(r, subject=subj_fix.get(p, r["subject"]))
        reach_s = "D" if p in direct else ("I" if p in reach else "O")
        rows.append([f"`{p}`", r["area"], r["audience"], r["subject"], r["lines"],
                     r["last_date"], f'`{r["last_commit"]}`', "Yes" if r["fmt_gate"] else "No",
                     "Yes" if r["link_gate"] else "No", reach_s])
    table(L, ["Path", "Area", "Audience", "Subject", "Lines", "Last change", "Commit", "Format gate",
              "Link gate", "Reach"], rows)

    # E-2 claim ledger (rework: s2v2, one claim per occurrence, oracle path:line per verdict)
    claims = load("s2v2_final.jsonl")
    rej = load("s2v2_rejected.jsonl")
    summ = json.load(open(guard.out_path("s2v2_summary.json")))
    vmap, vstat = {}, collections.Counter()
    for v in load("oracle_verify.jsonl"):
        vmap[(v["doc"], v["line"], v["claim"])] = (v["status"], v["why"])
        vstat[v["status"]] += 1
    L += ["## E-2 Claim ledger, user and operator documents (`FR-2`, `AC-3`)", "",
          f"`{summ['candidates']:,}` scanner candidates plus `{summ['added']}` claims added while reading every line",
          f"of the `21` files; `{summ['rejected']}` rejected under `M-5`, `{summ['final']:,}` graded.",
          "Types `C-1`–`C-9` as in the design. `Oracle` is the location that decides the verdict,",
          "re-validated at the audit commit: `path:line` for code, settings, and behavior claims;",
          "`git ls-files <path>` or the heading slug for path and anchor claims (`C-2`); the counted",
          "file for counts (`C-8`, count command in `Note`). Unverifiable claims have no oracle;",
          "`Note` names what was searched.", "",
          "**`Source` legend** (where the claim came from; values as they occur in the table):", "",
          "- `span`: backticked token in prose (`scan/s2v2_extract.py`);",
          "- `bold`: emphasized UI text (`**...**`);",
          "- `menu-path`: an `A → B` menu path; `keyseq`: a key sequence such as `Ctrl+Shift+F`;",
          "- `link`: Markdown link target (file, anchor, or URL); `port`: a port number in prose;",
          "- `units`: a number with a unit (limit or threshold); `count`: a number followed by a",
          "  counted noun;",
          "- `fence:<lang>`: command or configuration element inside a fenced block with that info",
          "  string (`fence:none` = no language);",
          "- `metric-row`: one fact from a metric table row of `prometheus_monitoring.md`",
          "  (`scan/s2v2_prom.py`: existence, type, labels, label values, production caller);",
          "- `reading`: a statement found while reading the line, not by a scanner.", "",
          "**`Check`** is the oracle verification by `scan/verify_oracles.py`: `PASS` means the oracle",
          "line contains the claimed text or the documented equivalent stated in `Why`; `NA` means the",
          "oracle is not a line (`git ls-files`, a count or absence command) or the claim is",
          f"Unverifiable. Result: `{vstat.get('PASS', 0):,}` PASS, `{vstat.get('NA', 0)}` NA, "
          f"`{vstat.get('FAIL', 0)}` FAIL."]
    rows = [[f'`{r["doc"]}`', r["line"], r["type"], r["source"], f'`{r["claim"]}`',
             r["verdict"] + (f' ({r["reason"]})' if r.get("reason") else ""),
             "; ".join(r.get("oracle") or []) or "—", r.get("note") or "",
             vmap.get((r["doc"], r["line"], r["claim"]), ("—", ""))[0],
             vmap.get((r["doc"], r["line"], r["claim"]), ("—", ""))[1]] for r in claims]
    table(L, ["Document", "Line", "Type", "Source", "Claim", "Verdict", "Oracle", "Note", "Check", "Why"],
          rows)
    L += ["### E-2.1 Rejected candidates (`M-5`)", "",
          "Reasons: `not a claim` (emphasis or prose without a checkable fact), `example placeholder`,",
          "`external fact` (third-party behaviour), `duplicate span` (same token on the same line,",
          "counted once)."]
    rows = [[f'`{r["doc"]}`', r["line"], r["type"], f'`{r["claim"]}`', r["verdict"][2:]]
            for r in rej]
    table(L, ["Document", "Line", "Type", "Candidate", "Reason"], rows)

    # E-3 references
    refs = load("s3_refs.jsonl")
    conf = load("s3_confirmed.jsonl")
    per = collections.defaultdict(collections.Counter)
    for r in refs:
        per[r["doc"]][r["status"]] += 1
    confirmed = collections.Counter(r["doc"] for r in conf if r["confirm"] == "Confirmed")
    L += ["## E-3 Developer-document references (`FR-3`, `AC-4`)", "",
          "### E-3.1 References checked per file", "",
          "`Broken (raw)` is the scanner status before the `M-7` confirmation pass; `Confirmed`",
          "is what remains after false-positive removal (reason codes in E-3.3)."]
    rows = []
    for d in sorted(per):
        c = per[d]
        rows.append([f"`{d}`", sum(c.values()), c["Resolved"], c["Broken"], c["Ambiguous"],
                     c["External"], confirmed.get(d, 0)])
    tot = collections.Counter()
    for c in per.values():
        tot.update(c)
    rows.append(["**Total**", sum(tot.values()), tot["Resolved"], tot["Broken"], tot["Ambiguous"],
                 tot["External"], sum(confirmed.values())])
    table(L, ["File", "Checked", "Resolved", "Broken (raw)", "Ambiguous", "External", "Confirmed"],
          rows)
    L += ["### E-3.2 Confirmed broken references", ""]
    rows = []
    for r in conf:
        if r["confirm"] != "Confirmed":
            continue
        rem = r.get("removed") or {}
        hist = (f'{rem.get("commit")} {rem.get("date")}' +
                (f' → `{rem["renamed_to"]}`' if rem.get("renamed_to") else "")) if rem else "—"
        rows.append([f'`{r["doc"]}`', r["line"], r["kind"], f'`{r["token"]}`', hist])
    table(L, ["File", "Line", "Kind", "Token", "Removed or renamed (`M-9`)"], rows)
    L += ["### E-3.3 False-positive reason codes", ""]
    fp = collections.Counter(r["confirm"] for r in conf)
    table(L, ["Confirmation result", "Count"], sorted(fp.items(), key=lambda x: -x[1]))

    # E-4 lint
    s5 = json.load(open(guard.out_path("s5_summary.json")))
    rules = ["L-1", "L-2", "L-3", "L-4", "L-5", "X-1", "X-2", "X-3", "X-4", "X-4/list", "X-5", "X-6",
             "X-7", "X-8", "X-9", "X-10", "X-11", "X-12"]
    area = {r["path"]: r["area"] for r in inv}
    L += ["## E-4 Markdown lint per file and rule (`FR-7`, `AC-8`)", "",
          f'`{len(s5["per_file"])}` of `{len(inv)}` files have at least one violation; files',
          "with zero violations are not listed. `X-4/list` is the subtotal of `X-4` fence spacing",
          "inside list items, reported separately. Rules with zero hits everywhere are omitted."]
    used = [r for r in rules if any(v.get(r) for v in s5["per_file"].values())]
    rows = []
    for p in sorted(s5["per_file"]):
        v = s5["per_file"][p]
        rows.append([f"`{p}`", area.get(p, "?")] + [v.get(r, 0) for r in used])
    table(L, ["File", "Area"] + used, rows)

    # E-5 links
    links = load("s6_strict.jsonl")
    L += ["## E-5 Links and anchors (`FR-7`, `AC-8`)", "", "### E-5.1 Broken relative links", ""]
    rows = [[f'`{r["src"]}`', r["line"], f'`{r["target"]}`', r.get("special") or "missing file"]
            for r in links if r.get("status") == "Missing"]
    table(L, ["Source", "Line", "Target", "Cause"], rows)
    L += ["### E-5.2 Broken anchors and slug disagreements", "",
          "`broken`: neither the GitHub slug nor the repository slugify matches a heading.",
          "`slug disagreement`: GitHub resolves it, the repository slugify does not."]
    rows = [[f'`{r["src"]}`', r["line"], f'`{r["target"]}`', r["anchor_status"]]
            for r in links if r.get("anchor_status") in ("broken", "slug disagreement",
                                                          "line anchor, not checked")]
    table(L, ["Source", "Line", "Target", "Status"], rows)
    L += ["### E-5.3 Absolute `file://` links per file", ""]
    fu = collections.Counter(r["src"] for r in links if r["class"] == "file-url")
    fl = collections.defaultdict(set)
    for r in links:
        if r["class"] == "file-url":
            fl[r["src"]].add(r["line"])
    rows = [[f"`{k}`", v, len(fl[k])] for k, v in fu.most_common()]
    rows.append(["**Total**", sum(fu.values()), sum(len(x) for x in fl.values())])
    table(L, ["File", "`file://` links", "Lines"], rows)
    L += ["### E-5.4 Link classes per area", ""]
    ca = collections.defaultdict(collections.Counter)
    for r in links:
        ca[area.get(r["src"], "?")][r["class"]] += 1
    cls = ["external", "relative", "file-url", "same-file anchor"]
    rows = [[a] + [ca[a][c] for c in cls] + [sum(ca[a].values())] for a in sorted(ca)]
    table(L, ["Area"] + cls + ["Total"], rows)

    # E-6 shapes
    shapes = load("s7_shapes.jsonl")
    s7 = json.load(open(guard.out_path("s7_summary.json")))
    L += ["## E-6 AI task roadmap shapes (`FR-8`, `AC-9`)", "", "### E-6.1 Shape table", ""]
    rows = []
    for name, n in s7["shapes"].items():
        split = s7["split"].get(name, {})
        rows.append([name, n, ", ".join(f"{k} {v}" for k, v in split.items()) or "—",
                     s7["examples"].get(name, "—")])
    table(L, ["Shape", "Folders", "Buckets", "Example"], rows)
    L += ["### E-6.2 Closed-unrecognized folders and the artifacts the check would report", "",
          "Folders the verifier does not treat as completed although every step is closed in a",
          "shape it does not parse. `Missing` is what `collect_violations` would report if it",
          "recognized them."]
    hv = s7["hidden_violations"]
    shape_of = {r["task"]: r["shape_name"] for r in shapes}
    grouped = collections.defaultdict(list)
    for t, miss in hv.items():
        grouped[(shape_of.get(t, "?"), ", ".join(f"`{m}`" for m in miss))].append(t)
    rows = [[k[0], k[1], len(v), ", ".join(sorted(v, key=lambda x: int(x.split("-")[1])))]
            for k, v in sorted(grouped.items(), key=lambda x: -len(x[1]))]
    table(L, ["Shape", "Missing", "Folders", "Tasks"], rows)
    L += ["### E-6.3 Audit tasks and the audit-file rule", ""]
    rows = [[t, s or "no folder", "Yes" if t in {f"PYPOST-{n}" for n in range(684, 690)} else "No"]
            for t, s in s7["audit_tasks"].items()]
    table(L, ["Task", "Shape", "`30-audit-report.md` required by the verifier"], rows)
    # E-7 narrative verdicts (M-8, full reading)
    nv = load("p8_verdicts.jsonl")
    L += ["## E-7 Narrative verdicts, priority set (`FR-3`, `M-8`)", "",
          "Each of the `31` documents was read in full. `Checked` lists the statements compared",
          "with the code (oracle in parentheses); `Discrepancies` lists every confirmed defect and",
          "the finding that grades it."]
    for r in nv:
        L += ["", f'### `{r["doc"]}` ({r["lines"]} lines): {r["verdict"]}', ""]
        def bullet(t):
            t = re.sub(r"(\S{81,})", lambda m: m.group(1).replace("/", " / "), t)
            return textwrap.wrap(t, 100, initial_indent="- ", subsequent_indent="  ",
                                 break_on_hyphens=False, break_long_words=False)
        for c in r["checked"]:
            L += bullet(f"Checked: {c}")
        if r["discrepancies"]:
            for d in r["discrepancies"]:
                L += bullet(f'Discrepancy `:{d["line"]}` ({d["sev"]}, {d["finding"]}'
                            + (f', covered: {d["covered"]}' if d.get("covered") else "")
                            + f'): {d["text"]}')
        else:
            L += ["- Discrepancies: none"]
    L += [""]
    # E-8 M-11
    m11 = load("m11.jsonl")
    L += ["## E-8 Subsystem-change dating, all `196` freshness documents (`FR-4`, `M-11`)", "",
          "Produced by `scan/m11.py`. Subsystem paths: the top-5 code targets of the document's",
          "`R-1`/`R-2` references plus every code target in its first section. Major change: a",
          "commit in `<last-change commit>..HEAD` (so commits on or before the document's last",
          "change are excluded) that touches those paths and adds or deletes a module, changes at",
          "least `200` lines in them, or is a `feat`/`feature` commit with a Jira key. The listing",
          "is not a finding; findings come only from confirmed stale claims."]
    ch = [r for r in m11 if r["major"]]
    L += ["", f"### E-8.1 Documents with a major subsystem change (`{len(ch)}`)", ""]
    rows = [[f'`{r["doc"]}`', r["last_date"], f'`{r["last_commit"]}`', len(r["major"]),
             f'`{r["major"][-1]["commit"]}` {r["major"][-1]["date"]}',
             f'`{r["major"][0]["commit"]}` {r["major"][0]["date"]}',
             ", ".join(f"`{p}`" for p in r["paths"][:5])] for r in ch]
    table(L, ["Document", "Last change", "Commit", "Major commits", "First", "Last",
              "Subsystem paths (top 5)"], rows)
    nc = [r for r in m11 if r["paths"] and not r["major"]]
    L += [f"### E-8.2 Documents with code paths and no major change since (`{len(nc)}`)", ""]
    table(L, ["Document", "Last change", "Subsystem paths (top 5)"],
          [[f'`{r["doc"]}`', r["last_date"], ", ".join(f"`{p}`" for p in r["paths"][:5])]
           for r in nc])
    npth = [r for r in m11 if not r["paths"]]
    L += [f"### E-8.3 Documents without code references (`{len(npth)}`)", "",
          "No `R-1`/`R-2` code target, so no subsystem to date (process, index, and user pages).", ""]
    table(L, ["Document", "Last change"], [[f'`{r["doc"]}`', r["last_date"]] for r in npth])
    # E-9 S-4 flags
    s4 = load("s4_verify.jsonl")
    cnt = collections.Counter(r["kind"] for r in s4)
    L += ["## E-9 Count, as-of, and gate flags (`FR-4`, `M-10`, `M-12`)", "",
          f'All `{len(s4)}` `S-4` flags: `{cnt["count"]}` count, `{cnt["asof"]}` as-of, `{cnt["gate"]}`',
          "gate. Produced by `scan/s4_gate.py` (Makefile targets and workflow names) and",
          "`scan/s4_verify.py` (per-flag verdict). Audit summaries dated 2026-12-06 or later were",
          "checked against the code at their own commit: `git diff <commit>..HEAD -- pypost scripts",
          "tests Makefile .github` is empty for all six, and spot recomputes match."]
    vc = collections.Counter((r["kind"], r["verdict"]) for r in s4)
    table(L, ["Kind", "Verdict", "Flags"], [[k[0], k[1], v] for k, v in sorted(vc.items())])
    rows = [[r["kind"], f'`{r["doc"]}`', r["line"], r["verdict"], r["finding"], r["evidence"]]
            for r in s4]
    table(L, ["Kind", "Document", "Line", "Verdict", "Finding", "Evidence"], rows)

    while L and L[-1] == "":
        L.pop()
    L = [x for i, x in enumerate(L) if not (x == "" and i and L[i - 1] == "")]
    with open(guard.out_path("31-audit-evidence.md"), "w") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"E {commit} lines={len(L)}")


if __name__ == "__main__":
    main()
````

#### G-16 `gates.sh`

````bash
#!/bin/bash
# PYPOST-1619 Phase 0 step 7: other allowlisted gates, once each, via td-log.
cd /home/src
O=/tmp/claude-501/s/111847176385/scratchpad/p1619/out/gates
mkdir -p "$O"
for t in help lint lint-docs check-docs-links typecheck verify-ai-tasks check-baseline-metrics check-mcp-fixtures check-ci-duration-evidence; do
  td-log run test --task PYPOST-1619 -- make $t > "$O/$t.log" 2>&1; echo "$t exit=$?" >> "$O/summary.txt"
done
echo DONE >> "$O/summary.txt"
````

#### G-17 `flake_runs.sh`

````bash
#!/bin/bash
# PYPOST-1619 AC-12 flake check: one make test re-run per failing file (its failing node IDs once each).
cd /home/src
O=/tmp/claude-501/s/111847176385/scratchpad/p1619/out/flake
mkdir -p "$O"
run() { n=$1; shift; td-log run test --task PYPOST-1619 -- make test PYTEST_ARGS="$*" > "$O/$n.log" 2>&1; echo "$n exit=$?" >> "$O/summary.txt"; }
T=tests
run bundled "$T/test_bundled_examples_packaging.py::test_explicit_packages_cover_application_tree_and_examples"
run import_profile "$T/test_collection_import_profile.py::test_plan_collection_import_large_dataset_performance $T/test_collection_import_profile.py::test_plan_collection_import_conflict_matrix_profile"
run env_dialog "$T/test_env_dialog.py"
run hidden_fields "$T/test_hidden_fields_syntax_validation_repro.py::test_model_setData_invalid_then_valid_updates_roles $T/test_hidden_fields_syntax_validation_repro.py::test_table_set_data_exposes_invalid_background_and_tooltip"
run seed "$T/test_makefile_install_seed_contract.py::test_committed_seed_covers_independent_source_inventory"
run autorestart "$T/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart"
run reconfigure "$T/test_mcp_process_reconfigure_repro.py::test_process_reconfigure_rejects_candidate_and_restores_service[before-bind-same-endpoint]"
run resource_limits "$T/test_mcp_process_resource_limits_repro.py::test_hard_memory_limit_escalates_and_terminates_runaway_worker"
run p1077 "$T/test_pypost_1077_verification_artifacts.py::test_dialog_audit_report_has_full_discovery_and_coherent_aggregates"
run p1287 "$T/test_pypost_1287_failing_repro.py::test_live_report_inventory_loc_matches_discovery"
run response_search "$T/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_enter_key_finds_next_match $T/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_new_response_clears_search_via_display_response $T/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_type_and_next_button_updates_match_counter $T/test_response_search_flow_integration.py::TestResponseSearchFlowIntegration::test_typed_query_with_no_matches"
run solid "$T/test_solid_audit_baseline.py::TestSolidAuditBaseline::test_markdown_snapshot_matches_current_metrics"
run tabs_presenter "$T/test_tabs_presenter_response_display.py"
echo DONE >> "$O/summary.txt"
````

#### G-18 `scan/oracle.py`

````python
"""PYPOST-1619 M-6 oracle index: every lookup returns oracle `path:line` locations.

Indexes (all at HEAD, tracked files only): string literals and defined names in pypost/ (AST
line numbers), Makefile targets, [project.scripts], add_argument flags, hotkey bindings and Qt key
handlers in pypost/ui/, metric instrument definitions, pydantic settings fields with defaults.
"""
import ast
import collections
import functools
import re

import guard

KEYNAMES = {"Esc": "Key_Escape", "Escape": "Key_Escape", "Enter": "Key_Return", "Return": "Key_Return",
            "Delete": "Key_Delete", "Backspace": "Key_Backspace", "Tab": "Key_Tab",
            "Shift+Tab": "Key_Backtab", "Up": "Key_Up", "Down": "Key_Down"}
KEY_RE = re.compile(r"(?:(?:Ctrl|Shift|Alt|Meta)\+)+[\w,.]+|F\d{1,2}")


@functools.lru_cache(None)
def _py():
    out = []
    for p in sorted(guard.tracked()):
        if p.startswith("pypost/") and p.endswith(".py"):
            src = guard.read(p)
            try:
                out.append((p, src, ast.parse(src)))
            except SyntaxError:
                pass
    return out


@functools.lru_cache(None)
def strings():
    idx = collections.defaultdict(list)
    for p, _, tree in _py():
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                idx[n.value].append(f"{p}:{n.lineno}")
            elif isinstance(n, ast.JoinedStr):
                s = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
                idx[s].append(f"{p}:{n.lineno}")
    return idx


@functools.lru_cache(None)
def defs():
    idx = collections.defaultdict(list)
    for p, _, tree in _py():
        for n in ast.walk(tree):
            if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                idx[n.name].append(f"{p}:{n.lineno}")
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                idx[n.target.id].append(f"{p}:{n.lineno}")
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        idx[t.id].append(f"{p}:{n.lineno}")
    return idx


def norm(s):
    return re.sub(r"\s+", " ", s.replace("…", "...").replace("&", "")).strip().rstrip(":.").strip()


@functools.lru_cache(None)
def norm_strings():
    idx = collections.defaultdict(list)
    for s, locs in strings().items():
        idx[norm(s)].extend(locs)
    return idx


def ui_label(label):
    """Exact (normalized) string literal; UI paths preferred. Returns list of path:line."""
    locs = norm_strings().get(norm(label), [])
    ui = [x for x in locs if x.startswith(("pypost/ui/", "pypost/core/environment_messages"))]
    return _pref(ui or locs)


def ui_label_prefix(label):
    """Literal that starts with the label (e.g. 'Export' -> 'Export...')."""
    n = norm(label)
    hits = []
    for s, locs in norm_strings().items():
        if s.startswith(n) and len(s) <= len(n) + 25:
            hits.extend(x for x in locs if x.startswith("pypost/ui/"))
    return sorted(hits)


@functools.lru_cache(None)
def make_targets():
    idx = {}
    for i, ln in enumerate(guard.read("Makefile").splitlines(), 1):
        m = re.match(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", ln)
        if m and m.group(1) not in idx:
            idx[m.group(1)] = f"Makefile:{i}"
    return idx


@functools.lru_cache(None)
def scripts():
    idx, sec = {}, None
    for i, ln in enumerate(guard.read("pyproject.toml").splitlines(), 1):
        if ln.startswith("["):
            sec = ln.strip()
        m = re.match(r'^([a-z0-9-]+)\s*=\s*"(pypost[^"]*)"', ln)
        if m and sec == "[project.scripts]":
            idx[m.group(1)] = f"pyproject.toml:{i}"
    return idx


@functools.lru_cache(None)
def argflags():
    idx = collections.defaultdict(list)
    for p, src, _ in _py():
        for i, ln in enumerate(src.splitlines(), 1):
            for m in re.finditer(r'add_argument\(\s*(?:"-\w",\s*)?"(--[\w-]+)"', ln):
                idx[m.group(1)].append(f"{p}:{i}")
    return idx


@functools.lru_cache(None)
def hotkeys():
    """Key string -> binding sites (keys=(...) tuples, setShortcut, QShortcut, Qt.Key_* handlers)."""
    idx = collections.defaultdict(list)
    for p, src, _ in _py():
        if not p.startswith("pypost/ui/"):
            continue
        for i, ln in enumerate(src.splitlines(), 1):
            code = ln.split("#", 1)[0]
            if '"""' in ln or ln.strip().startswith(("#", '"')) and "keys=" not in ln:
                pass
            for m in re.finditer(r'f?"((?:(?:Ctrl|Shift|Alt|Meta)\+)+[^"]+|F\d{1,2})"', code):
                k = m.group(1)
                if "{index}" in k:
                    for d in range(1, 10):
                        idx[k.replace("{index}", str(d))].append(f"{p}:{i}")
                idx[k].append(f"{p}:{i}")
            for m in re.finditer(r"Key\.?_?(Key_\w+|\bKey_\w+)", code):
                idx[m.group(1)].append(f"{p}:{i}")
            for m in re.finditer(r"StandardKey\.(\w+)", code):
                idx["StandardKey." + m.group(1)].append(f"{p}:{i}")
    return idx


PREF = ("pypost/ui/main_window.py", "pypost/ui/widgets/request_editor.py", "pypost/ui/widgets/response_view.py")


def _pref(locs):
    return sorted(locs, key=lambda x: next((i for i, p in enumerate(PREF) if x.startswith(p)), 9))


def hotkey(key):
    k = key.replace("Enter", "Return") if "+" in key else key
    if k in hotkeys():
        return _pref(hotkeys()[k])
    if key in KEYNAMES:
        return _pref(hotkeys().get(KEYNAMES[key], []))
    return []


@functools.lru_cache(None)
def metrics():
    idx = {}
    for p in ("pypost/core/metrics_registry.py", "pypost/core/metrics_otel.py"):
        for i, ln in enumerate(guard.read(p).splitlines(), 1):
            for m in re.finditer(r'"((?:pypost_)?[a-z][a-z0-9_]+)"', ln):
                idx.setdefault(m.group(1), f"{p}:{i}")
    return idx


def metric(name):
    base = re.sub(r"_(bucket|count|sum|created)$", "", name)
    for c in (name, base, re.sub(r"_total$", "", name), name + "_total"):
        if c in metrics():
            return [metrics()[c]]
    return []


@functools.lru_cache(None)
def settings_fields():
    """Pydantic/dataclass fields in pypost/models/: name -> [(path:line, default source)]."""
    idx = collections.defaultdict(list)
    for p, src, tree in _py():
        if not p.startswith(("pypost/models/", "pypost/core/key_sources/")):
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef):
                for b in n.body:
                    if isinstance(b, ast.AnnAssign) and isinstance(b.target, ast.Name):
                        d = ast.get_source_segment(src, b.value) if b.value else None
                        idx[b.target.id].append((f"{p}:{b.lineno}", d))
    return idx


def path(p):
    """Tracked file or directory -> 'git ls-files' evidence or None."""
    t = p.rstrip("/")
    tr = guard.tracked()
    if t in tr:
        return f"git ls-files {t}"
    if any(x.startswith(t + "/") for x in tr):
        return f"git ls-files {t}/ (directory)"
    return None


def grep(pattern, prefix="pypost/", flags=0, limit=3):
    """Regex over tracked text files under prefix -> path:line list (first `limit`)."""
    hits = []
    rx = re.compile(pattern, flags)
    for p in sorted(guard.tracked()):
        if not p.startswith(prefix) or not p.endswith((".py", ".toml", ".json", ".yaml", ".yml")):
            continue
        for i, ln in enumerate(guard.read(p).splitlines(), 1):
            if rx.search(ln):
                hits.append(f"{p}:{i}")
                if len(hits) >= limit:
                    return hits
    return hits
````

#### G-19 `scan/s2v2_extract.py`

````python
"""S-2 v2 (M-5 candidates + M-6 automatic oracle lookup) over the 21 FR-2 files.

One candidate per occurrence. Candidate sources (M-5): inline code spans, fence lines (one C-1 per
command; one claim per configuration element), relative links (C-2), bold labels and menu paths
(C-7), key sequences (C-7), localhost/port numbers (C-5), metric names (C-4), numbers with units
(C-6) and counted nouns (C-8). Every automatic verdict carries oracle path:line. Candidates with
no automatic verdict are 'Review' and must be decided in s2v2_decisions.py (accept with verdict,
or reject with an M-5 reason code). Output: out/s2v2_candidates.jsonl
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import md  # noqa: E402
import oracle  # noqa: E402

FR2 = ["README.md", "doc/README.md", "examples/README.md", "doc/mcp_integration.md",
       "doc/prometheus_monitoring.md"]
KEYSEQ = re.compile(r"(?<![\w+])((?:(?:Ctrl|Shift|Alt|Cmd|Meta)\+)+(?:F\d{1,2}|[A-Z0-9]\b|[,./=\-]|"
                    r"Enter|Return|Tab|Space|Delete|Backspace|Esc|Up|Down|Left|Right|PgUp|PgDn|"
                    r"Home|End|Insert)|\bF\d{1,2}\b)")
UNITS = re.compile(r"(?<![\w.])(\d[\d_,.]*)\s?(ms|milliseconds?|s|sec|seconds?|minutes?|min|hours?|"
                   r"MB|MiB|KB|KiB|GB|bytes?|%|chars?|characters|entries|messages|attempts|"
                   r"sessions)\b")
COUNTED = re.compile(r"(?<![\w.])(\d+)\s+(?:\w+\s){0,2}?(modules|files|tests|test files|documents|"
                     r"docs|lines|LOC|classes|servers|tools|metrics|instruments|targets|folders|"
                     r"tasks|rows|counters|gauges|histograms|functions|tabs|sections|examples|"
                     r"collections|requests|steps|columns|fields|types|labels)\b")
SHELL_INFO = {"", "bash", "sh", "shell", "console", "zsh", "powershell", "bat", "cmd"}
CMD_WORDS = {"make", "pypost", "pypost-daemon", "pypost-agent-ui-mcp", "python", "python3", "pip",
             "uv", "source", "git", "cd", "export", "curl", "npx", "docker", "set", "$env", "brew",
             "apt"}


def _tool_index():
    """MCP tool name (normalize_mcp_tool_name of request name, mcp_tool_contract.py:124) ->
    examples/collections/<file>.json:line of the request name."""
    idx = {}
    for p in sorted(guard.tracked()):
        if p.startswith("examples/collections/") and p.endswith(".json"):
            for i, ln in enumerate(guard.read(p).splitlines(), 1):
                m = re.match(r'\s*"name":\s*"([^"]+)"', ln)
                if m:
                    t = "".join(c if c.isalnum() else "_" for c in m.group(1).lower())
                    idx.setdefault(t, f"{p}:{i}")
    return idx


TOOLS = _tool_index()


def classify_span(tok, doc, line):
    if KEYSEQ.fullmatch(tok) or tok in oracle.KEYNAMES:
        return "C-7"
    first = tok.split()[0] if tok.split() else ""
    if first in CMD_WORDS or first.startswith(("PYTHONPATH=", ".venv/bin/")) or re.fullmatch(r"--[a-z][\w-]+(=\S+)?", tok):
        return "C-1"
    if "/metrics" in tok or re.fullmatch(r"pypost_\w+|\w+_(total|seconds|bytes|bucket)", tok):
        return "C-4"
    if re.search(r"(localhost|127\.0\.0\.1|0\.0\.0\.0|<host>)(:\S+)?|/mcp\b|/sse\b|^:\d{2,5}$", tok):
        return "C-5"
    if re.search(r"[/\\]", tok) or re.search(r"\.(json|ya?ml|toml|md|py|log|db|ini|txt|env)$", tok):
        return "C-2"
    if re.fullmatch(r"[a-z][a-z0-9]*(_[a-z0-9]+)+", tok):
        return "C-4" if doc == "doc/prometheus_monitoring.md" else "C-3"
    if re.fullmatch(r"\d[\d_,.]*\s?\w*", tok):
        return "C-6"
    return "C-?"


def auto(ctype, tok, doc):
    """-> (verdict, oracle list, note)."""
    if ctype == "C-7":
        k = tok.strip()
        if KEYSEQ.fullmatch(k) or k in oracle.KEYNAMES:
            locs = oracle.hotkey(k)
        else:
            parts = [p for p in re.split(r"\s*(?:→|->|>)\s*", k) if p]
            locs = []
            for p in parts:
                hit = oracle.ui_label(p)
                if not hit:
                    return "Review", [], ""
                locs.append(hit[0])
        return ("Accurate", locs[:3], "") if locs else ("Review", [], "")
    if ctype == "C-1":
        t = tok.split()
        if t and t[0] == "make" and len(t) > 1:
            loc = oracle.make_targets().get(t[1])
            return ("Accurate", [loc], "") if loc else ("Review", [], "")
        if t and t[0] in oracle.scripts() and len(t) == 1:
            return "Accurate", [oracle.scripts()[t[0]]], ""
        m = re.fullmatch(r"(--[a-z][\w-]+)(=\S+)?", tok)
        if m and oracle.argflags().get(m.group(1)):
            return "Accurate", oracle.argflags()[m.group(1)][:2], ""
        return "Review", [], ""
    if ctype == "C-4":
        locs = oracle.metric(tok.strip())
        return ("Accurate", locs, "") if locs else ("Review", [], "")
    if ctype == "C-2":
        t = tok.strip().rstrip(".,")
        ev = oracle.path(t)
        return ("Accurate", [ev], "") if ev else ("Review", [], "")
    if ctype == "C-3":
        f = oracle.settings_fields().get(tok)
        if f:
            return "Accurate", [f[0][0]], f"default {f[0][1]}"
        return "Review", [], ""
    return "Review", [], ""


def link_check(doc, target):
    if target.startswith(("http://", "https://", "mailto:")):
        return None
    pth, _, anchor = target.partition("#")
    base = os.path.dirname(doc)
    rel = os.path.normpath(os.path.join(base, pth)) if pth else doc
    ev = oracle.path(rel)
    if not ev:
        return "Inaccurate", [], f"target {rel} not tracked"
    if anchor and rel.endswith(".md"):
        if anchor not in md.gh_anchors(guard.read(rel)):
            return "Inaccurate", [ev], f"anchor #{anchor} not in {rel}"
        return "Accurate", [ev, f"{rel}#{anchor} (heading slug)"], ""
    return "Accurate", [ev], ""


def _lit_in(prefixes, tok):
    """Exact quoted literal in tracked files under prefixes -> path:line list."""
    rx = re.compile(r'["\']' + re.escape(tok) + r'["\']')
    hits = []
    for p in sorted(guard.tracked()):
        if p.startswith(prefixes) and p.endswith((".py", ".json", ".yaml", ".yml")):
            for i, ln in enumerate(guard.read(p).splitlines(), 1):
                if rx.search(ln):
                    hits.append(f"{p}:{i}")
                    if len(hits) >= 2:
                        return hits
    return hits


def refine(r):
    """Second automatic pass: model fields, metric label literals, example literals."""
    tok, doc = r["claim"].strip(), r["doc"]
    if doc == "doc/prometheus_monitoring.md" and r["type"] in ("C-?", "C-4", "C-3"):
        hits = _lit_in(("pypost/core/metrics",), tok)
        if hits:
            r.update(type="C-4", verdict="Accurate", oracle=hits, note="label name/value literal")
            return
    if doc == "doc/prometheus_monitoring.md" and re.fullmatch(r"[a-z_][a-z0-9_:]*", tok):
        hits = _lit_in(("pypost/",), tok)
        if hits:
            r.update(type="C-4", verdict="Accurate", oracle=hits, note="label value literal at emit site")
            return
    if re.fullmatch(r"[a-z_][a-z0-9_]*", tok) and r["type"] in ("C-?", "C-3"):
        f = oracle.settings_fields().get(tok)
        if f:
            r.update(type="C-3", verdict="Accurate", oracle=[f[0][0]], note="model field")
            return
    if tok in TOOLS:
        r.update(type="C-5", verdict="Accurate", oracle=[TOOLS[tok], "pypost/core/mcp_tool_contract.py:124"],
                 note="tool name = normalize_mcp_tool_name(request name)")
        return
    if doc == "examples/README.md" and r["type"] in ("C-?", "C-1", "C-2", "C-3", "C-5"):
        hits = _lit_in(("examples/",), tok)
        if hits:
            r.update(verdict="Accurate", oracle=hits, note="literal in examples data",
                     type="C-5" if r["type"] == "C-?" else r["type"])
            return
        ev = oracle.path("examples/" + tok)
        if ev:
            r.update(type="C-2", verdict="Accurate", oracle=[ev])
            return


def main():
    commit = guard.head()[:8]
    files = sorted(p for p in guard.inventory() if p.startswith("doc/user/")) + FR2
    out = []

    def add(doc, n, ctype, tok, src, v=None):
        if v is None:
            v = auto(ctype, tok, doc)
        out.append({"commit": commit, "doc": doc, "line": n, "type": ctype, "claim": tok,
                    "source": src, "verdict": v[0], "oracle": v[1], "note": v[2]})

    for doc in files:
        lines = guard.read(doc).splitlines()
        st, infos, _ = md.fence_states(lines)
        info = ""
        for i, ln in enumerate(lines):
            n = i + 1
            if st[i] == "open":
                info = (infos[i] or "").split()[0].lower() if infos[i] else ""
                continue
            if st[i] == "close":
                continue
            if st[i] == "in":
                s = ln.strip()
                if not s or s.startswith(("#", "//")):
                    continue
                if info in SHELL_INFO:
                    for cmd in re.split(r"\s*(?:&&|;)\s*", s):
                        if cmd and not re.fullmatch(r"[{}\[\],]+", cmd):
                            add(doc, n, "C-1", cmd, "fence:" + (info or "none"))
                elif info in ("json", "jsonc", "yaml", "yml", "toml", "ini"):
                    m = re.match(r'^"?([\w.-]+)"?\s*[:=]\s*(.*?),?$', s)
                    if m and m.group(2) not in ("{", "[", ""):
                        key = m.group(1)
                        ct = ("C-5" if key in ("url", "transport", "command", "args", "type",
                                               "host", "port", "targets", "metrics_path")
                              else "C-3")
                        add(doc, n, ct, f"{key}: {m.group(2)}", "fence:" + info)
                    elif m:
                        add(doc, n, "C-3", f"{m.group(1)} (object)", "fence:" + info)
                    elif re.fullmatch(r'-?\s*"?[\w.:/<>-]+"?,?', s):
                        add(doc, n, "C-5", s.strip(" ,-"), "fence:" + info)
                else:
                    for m in re.finditer(r"\b(pypost_\w+|[a-z]+_[a-z_]+_(?:total|seconds|bytes))\b", s):
                        add(doc, n, "C-4", m.group(1), "fence:" + (info or "none"))
                    if not re.search(r"pypost_\w+", s):
                        add(doc, n, "C-?", s[:90], "fence:" + (info or "none"))
                continue
            spans_blank = md.blank_code_spans(ln)
            for m in md.CODE_SPAN.finditer(ln):
                tok = m.group(2).strip()
                add(doc, n, classify_span(tok, doc, n), tok, "span")
            for m in re.finditer(r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)", spans_blank):
                tgt = m.group(2)
                v = link_check(doc, tgt)
                if v is None:
                    loc = re.search(r"(localhost|127\.0\.0\.1)", tgt)
                    add(doc, n, "C-5" if loc else "C-2x", tgt, "link",
                        None if loc else ("Rejected", [], "external fact"))
                else:
                    add(doc, n, "C-2", tgt, "link", v)
            for m in re.finditer(r"\*\*([^*]{2,80}?)\*\*", spans_blank):
                add(doc, n, "C-7", m.group(1).strip(), "bold")
            for m in re.finditer(r"([A-Z][\w .&'-]{1,30}(?:\s*(?:→|->|>)\s*[A-Z][\w .&'-]{1,30})+)",
                                 spans_blank):
                add(doc, n, "C-7", m.group(1).strip(), "menu-path")
            for m in KEYSEQ.finditer(spans_blank):
                add(doc, n, "C-7", m.group(1), "keyseq")
            for m in re.finditer(r"(?:localhost|127\.0\.0\.1|0\.0\.0\.0):\d+\S*|\bport\s+`?(\d{2,5})",
                                 spans_blank):
                add(doc, n, "C-5", m.group(0), "port")
            for m in UNITS.finditer(spans_blank):
                add(doc, n, "C-6", m.group(0), "units")
            for m in COUNTED.finditer(spans_blank):
                add(doc, n, "C-8", m.group(0), "count")
    for r in out:
        if r["verdict"] == "Review":
            refine(r)
    with open(guard.out_path("s2v2_candidates.jsonl"), "w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    import collections
    c = collections.Counter((r["type"], r["verdict"]) for r in out)
    print(f"S-2v2 {commit} files={len(files)} candidates={len(out)}")
    for k in sorted(c):
        print(" ", k, c[k])


if __name__ == "__main__":
    main()
````

#### G-20 `scan/s2v2_prom.py`

````python
"""M-6 oracle for doc/prometheus_monitoring.md metric rows (C-4).

Per table row: metric name -> constructor line in metrics_registry.py; type -> constructor class;
label names -> labelnames list of that constructor; each documented label value -> a literal at an
emit site: the registry track_* method body (and frozensets it uses) or a caller of that method in
pypost/ (call line +-6). Output: out/s2v2_prom.jsonl (doc line, claim, verdict, oracle).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402

REG = "pypost/core/metrics_registry.py"
DOC = "doc/prometheus_monitoring.md"


def main():
    src = guard.read(REG).splitlines()
    defs = {}
    for i, ln in enumerate(src):
        m = re.match(r"\s+self\.(\w+) = (Counter|Gauge|Histogram)\(", ln)
        if m:
            name = re.search(r'"(\w+)"', src[i + 1]).group(1)
            labels = []
            for j in range(i + 2, i + 8):
                lm = re.match(r"\s+\[([^\]]*)\],?$", src[j])
                if lm:
                    labels = re.findall(r'"(\w+)"', lm.group(1))
                    lab_line = j + 1
                    break
                if src[j].strip().startswith(")"):
                    break
            defs[name] = {"attr": m.group(1), "type": m.group(2), "line": i + 1, "labels": labels}
    # methods using each attribute
    meth_spans, cur = {}, None
    for i, ln in enumerate(src):
        m = re.match(r"    def (\w+)\(", ln)
        if m:
            cur = m.group(1)
            meth_spans[cur] = [i, i]
        elif cur:
            meth_spans[cur][1] = i
    frozen = {}
    for i, ln in enumerate(src):
        m = re.match(r"^(_[A-Z_]+) = frozenset\(", ln)
        if m:
            j = i
            body = []
            while True:
                body.append((j + 1, src[j]))
                if src[j].rstrip().endswith(")") and (src[j].startswith(")") or j == i):
                    break
                j += 1
                if j - i > 30:
                    break
            frozen[m.group(1)] = body
    py = [(p, guard.read(p).splitlines()) for p in sorted(guard.tracked())
          if p.startswith("pypost/") and p.endswith(".py") and not p.startswith("pypost/core/metrics_")
          and p != "pypost/core/qt/metrics_websocket.py"]
    out = []
    lines = guard.read(DOC).splitlines()
    for n, ln in enumerate(lines, 1):
        m = re.match(r"\| `(\w+)` \| (Counter|Gauge|Histogram) \| ([^|]*)\| (.*)\|\s*$", ln)
        if not m:
            continue
        name, typ, labcell, meaning = m.groups()
        d = defs.get(name)
        if not d:
            out.append(dict(line=n, claim=name, verdict="Inaccurate", oracle=[REG], note="no constructor"))
            continue
        out.append(dict(line=n, claim=f"{name} exists", verdict="Accurate", oracle=[f"{REG}:{d['line']}"], note=""))
        out.append(dict(line=n, claim=f"{name} type {typ}", verdict="Accurate" if typ == d["type"] else "Inaccurate",
                        oracle=[f"{REG}:{d['line']}"], note=f"constructor {d['type']}"))
        doc_labels = re.findall(r"`(\w+)`", labcell)
        out.append(dict(line=n, claim=f"{name} labels {doc_labels or '—'}",
                        verdict="Accurate" if doc_labels == d["labels"] else "Inaccurate",
                        oracle=[f"{REG}:{d['line'] + 2}"], note=f"labelnames {d['labels']}"))
        # emit-site evidence pool
        methods = [k for k, (a, b) in meth_spans.items()
                   if any(f"self.{d['attr']}." in src[x] or f"self.{d['attr']})" in src[x] for x in range(a, b + 1))]
        pool = []
        for k in methods:
            a, b = meth_spans[k]
            pool += [(f"{REG}:{x + 1}", src[x]) for x in range(a, b + 1)]
            for fz, body in frozen.items():
                if any(fz in src[x] for x in range(a, b + 1)):
                    pool += [(f"{REG}:{j}", t) for j, t in body]
            for p, pl in py:
                for i, t in enumerate(pl):
                    if re.search(r"\b" + k + r"\(", t) and "def " not in t:
                        pool += [(f"{p}:{x + 1}", pl[x]) for x in range(max(0, i - 6), min(len(pl), i + 7))]
        files = sorted({loc.rsplit(":", 1)[0] for loc, _ in pool if not loc.startswith(REG)})
        wide = [(f"{p}:{i + 1}", t) for p, pl in py if p in files for i, t in enumerate(pl)]
        enum_used = any(".value" in t or "category" in t for _, t in pool)
        enums = []
        if enum_used:
            for p, pl in py:
                for i, t in enumerate(pl):
                    if re.match(r"\s+[A-Z_]+ = \"", t):
                        enums.append((f"{p}:{i + 1}", t))
        vals = [v for v in re.findall(r"`([\w:]+)`", meaning) if v not in d["labels"] and not v.endswith("_total")]
        for v in vals:
            hit = [loc for loc, t in pool if re.search(r'["\']' + re.escape(v) + r'["\']', t)]
            if not hit:
                hit = [loc for loc, t in wide if re.search(r'["\']' + re.escape(v) + r'["\']', t)]
            if not hit and enum_used:
                hit = [loc for loc, t in enums if re.search(r'= "' + re.escape(v) + r'"', t)]
            if not hit and v in ("true", "false"):
                hit = [loc for loc, t in pool if "str(" in t and "lower()" in t]
            out.append(dict(line=n, claim=f"{name} value {v}", verdict="Accurate" if hit else "Review",
                            oracle=hit[:2], note="emit-site literal" if hit else
                            f"searched {', '.join(methods) or 'no track method'} body and callers"))
        if not methods:
            out.append(dict(line=n, claim=f"{name} emitted", verdict="Review", oracle=[], note="no track method"))
        else:
            callers = sorted({f"{p}:{i + 1}" for p, pl in py for i, t in enumerate(pl) for k in methods
                              if re.search(r"\b" + k + r"\(", t) and "def " not in t
                              and not p.startswith("pypost/core/qt/metrics")})
            out.append(dict(line=n, claim=f"{name} has a production caller",
                            verdict="Accurate" if callers else "Inaccurate",
                            oracle=(callers[:1] + [f"{REG}:{meth_spans[methods[0]][0] + 1}"]) if callers
                            else [f"{REG}:{meth_spans[methods[0]][0] + 1}"],
                            note="first production call site" if callers else f"{methods} never called outside metrics adapters"))
    with open(guard.out_path("s2v2_prom.jsonl"), "w") as fh:
        for r in out:
            r.update(doc=DOC, type="C-4")
            fh.write(json.dumps(r) + "\n")
    import collections
    print(len(out), collections.Counter(r["verdict"] for r in out))
    for r in out:
        if r["verdict"] != "Accurate":
            print(r["line"], r["claim"], r["verdict"], r["note"][:90])


if __name__ == "__main__":
    main()
````

#### G-21 `scan/s2v2_decisions.py`

````python
"""S-2 v2 hand decisions from the full reading of each FR-2 file (M-5 accept/reject/add, M-6).

D[(doc, line, claim)] = (verdict, oracle list, note[, type]) overrides one candidate.
W[(doc, line)] = (verdict, oracle list, note[, type]) applies to every Review candidate on a line.
ADD = [(doc, line, type, claim, verdict, oracle list, note)] claims the scanner did not propose.
Verdicts: Accurate, Inaccurate, U-RUNTIME, U-EXT, U-VAGUE, U-DYNAMIC, or R:<M-5 reject reason>
(not a claim, external fact, example placeholder, duplicate span).
"""
D, W, ADD = {}, {}, []
NC, PH, EXT, DUP = "R:not a claim", "R:example placeholder", "R:external fact", "R:duplicate span"
MS = "pypost/core/metrics_server.py:165"
SET = "pypost/models/settings.py"

# ---- README.md (109 lines, read in full)
R = "README.md"
for ln, c in [(17, "North star:"), (21, "Principles:"), (25, "Observability:"), (34, "Send HTTP Requests"),
              (35, "Collection Management"), (36, "Request Editor"), (37, "Response Viewer"),
              (38, "Environment Variables"), (40, "Templating"), (41, "MCP Tools"),
              (42, "Prometheus Metrics"), (65, "Install dependencies:")]:
    D[(R, ln, c)] = (NC, [], "bold feature/section lead-in, not a UI label")
D[(R, 25, "/metrics")] = ("Accurate", [MS], "")
D[(R, 25, "port 9080")] = ("Accurate", [f"{SET}:152"], "metrics_port default 9080")
D[(R, 42, "/metrics")] = ("Accurate", [MS], "")
D[(R, 61, "Makefile")] = ("Accurate", ["git ls-files Makefile"], "", "C-2")
D[(R, 69, ".venv")] = ("Accurate", ["Makefile:16", "Makefile:35"], "VENV := .venv", "C-2")
D[(R, 75, "python3 -m venv .venv")] = ("Accurate", ["Makefile:13", "Makefile:35"], "same command as make venv")
D[(R, 79, "source .venv/bin/activate")] = ("U-EXT", [], "venv activation script is created by CPython venv, not by PyPost")
D[(R, 80, ".venv\\Scripts\\activate")] = ("U-EXT", [], "Windows venv layout is CPython behaviour")
D[(R, 84, 'pip install -e ".[dev,otel]"')] = ("Accurate", ["pyproject.toml:30", "pyproject.toml:42", "Makefile:53"], "")
D[(R, 99, "PYTHONPATH=. python pypost/main.py")] = ("Accurate", ["pypost/main.py:201", "Makefile:156"], "")
ADD += [
    (R, 4, "C-9", "saved HTTP requests become tools for local AI agents via MCP", "Accurate",
     ["pypost/core/mcp_server_impl.py:344", "pypost/core/mcp_server_impl.py:135"], "register_tools/list_tools"),
    (R, 25, "C-4", "metrics cover request volume, MCP tool usage and errors", "Accurate",
     ["pypost/core/metrics_registry.py:267", "pypost/core/metrics_registry.py:390",
      "pypost/core/metrics_registry.py:300"], "requests_sent_total, mcp_tool_call_duration_seconds, request_errors_total"),
    (R, 27, "C-9", "operational events stay local; agent gets context in each tool response", "U-VAGUE", [],
     "searched mcp_server_impl.py response building; statement is a design principle, not falsifiable"),
    (R, 34, "C-9", "methods GET, POST, PUT, DELETE, PATCH", "Accurate", ["pypost/ui/widgets/request_editor.py:100"], ""),
    (R, 37, "C-9", "response viewer shows status, headers and body", "Accurate",
     ["pypost/ui/widgets/response_view.py:70", "pypost/ui/widgets/response_view.py:51"], ""),
    (R, 40, "C-9", "templating uses Jinja2", "Accurate", ["pypost/core/template_service.py:7"], ""),
    (R, 41, "C-9", "saved requests exposed as MCP tools", "Accurate", ["pypost/core/mcp_server_impl.py:344"], ""),
    (R, 42, "C-4", "/metrics has request, MCP and error counters", "Accurate",
     ["pypost/core/metrics_registry.py:267", "pypost/core/metrics_registry.py:358",
      "pypost/core/metrics_registry.py:300"], ""),
    (R, 43, "C-5", "metrics default port 9080 (second occurrence)", "Accurate", [f"{SET}:152"], ""),
    (R, 56, "C-1", "Python 3.11+", "Accurate", ["pyproject.toml:11"], "requires-python >=3.11"),
    (R, 57, "C-1", "Make optional (manual path exists)", "Accurate", ["Makefile:52", "pyproject.toml:30"], ""),
    (R, 69, "C-9", "make install creates .venv and installs all libraries", "Accurate",
     ["Makefile:34", "Makefile:35", "Makefile:53"], ""),
    (R, 92, "C-9", "make run starts the desktop app", "Accurate", ["Makefile:155", "Makefile:156"], ""),
    (R, 107, "C-9", "make lint runs flake8", "Accurate", ["Makefile:241"], ""),
    (R, 108, "C-9", "make test runs the pytest suite", "Accurate", ["Makefile:164", "scripts/run_parallel_tests.py:62"],
     "parallel pytest runner"),
    (R, 109, "C-9", "make clean removes temp files and the venv", "Accurate", ["Makefile:281", "Makefile:282", "Makefile:283"], ""),
]

# ---- doc/README.md (20 lines, read in full)
R = "doc/README.md"
D[(R, 7, "[User Guide](user/README.md)")] = (DUP, [], "same span as the C-2 link claim on line 7")
ADD += [(R, 9, "C-2", "user guide topics (11) each have a page", "Accurate",
         ["git ls-files doc/user/getting-started.md", "git ls-files doc/user/workflows.md"],
         "getting-started, requests, collections, environments, templating, scripts, history-and-curl, "
         "mcp-tools, settings, hotkeys, workflows all tracked")]

# ---- examples/README.md (410 lines, read in full)
R = "examples/README.md"
LIB = "examples/pypost-library.yaml"
for ln in (17, 27, 30, 38, 41, 50, 57):
    D[(R, ln, "End users.")] = (NC, [], "audience tag")
for ln in (23, 35, 47):
    D[(R, ln, "Contributors.")] = (NC, [], "audience tag")
for ln in (80, 168, 268):
    D[(R, ln, "Import the environment")] = (NC, [], "step lead-in")
for ln in (82, 170, 270):
    D[(R, ln, "Replace placeholders locally")] = (NC, [], "step lead-in")
for ln in (90, 176, 277):
    D[(R, ln, "Import the collection")] = (NC, [], "step lead-in")
for ln in (93, 179, 280):
    D[(R, ln, "Create and start an endpoint")] = (NC, [], "step lead-in")
for ln in (92, 178, 279):
    D[(R, ln, "Select")] = (NC, [], "step lead-in")
for ln in (153, 257, 378):
    D[(R, ln, "Explicit gaps")] = (NC, [], "section lead-in")
for c, ln in [("practical analog", 130), ("Included (MCP-exposed requests):", 134), ("fine-grained", 290),
              ("classic", 301), ("placeholders only", 394), ("Included (25 MCP tools):", 239),
              ("Included (30 MCP tools):", 355)]:
    D[(R, ln, c)] = (NC, [], "prose emphasis")
D[(R, 3, "Collection Library")] = ("Accurate", ["pypost/ui/main_window.py:226", f"{LIB}:1"],
                                   "library manifest format; Library Manager", "C-9")
D[(R, 7, "Ctrl+Shift+L")] = ("Inaccurate", ["pypost/ui/main_window.py:225", "pypost/ui/main_window.py:226"],
                             "Library Manager action has no setShortcut; no binding in hotkeys registry (main_window.py:229-348)")
for c, ln, at in [("jira_cloud", 13, 53), ("gitlab_com", 13, 56), ("github_com", 13, 59), ("gitlab_com", 184, 56),
                  ("github_com", 285, 59)]:
    D[(R, ln, c)] = ("Accurate", [f"{LIB}:{at}"], "preset id", "C-3")
for ln, env in [(29, "jira_cloud.json:16"), (40, "gitlab.json:16"), (52, "github.json:18"), (95, "jira_cloud.json:16"),
                (181, "gitlab.json:16"), (282, "github.json:18")]:
    D[(R, ln, "enable_mcp: true")] = ("Accurate", [f"examples/environments/{env}"], "legacy field present", "C-3")
D[(R, 18, "22 REST tools")] = ("Inaccurate", ["examples/collections/jira_mcp.json:3", "examples/collections/jira_mcp.json:4"],
                               "23 requests, all expose_as_mcp true (jira-get-current-user added by cdb67571, "
                               "2026-08-03); count via json.load(...)['requests']")
for ln, c in [(31, "25 REST tools"), (35, "25 GitLab tools"), (239, "25 MCP tools")]:
    D[(R, ln, c)] = ("Accurate", ["examples/collections/gitlab_mcp.json", "examples/collections/gitlab_mcp_rest_paths.json"],
                     "25 requests / 25 catalog tools (json.load count)")
for ln, c in [(42, "30 REST tools"), (355, "30 MCP tools")]:
    D[(R, ln, c)] = ("Accurate", ["examples/collections/github_mcp.json", "examples/collections/github_mcp_rest_paths.json"],
                     "30 requests / 30 catalog tools (json.load count)")
D[(R, 55, "127.0.0.1:1080")] = ("Accurate", ["examples/collections/mcp.json:25", "examples/collections/mcp.json:41"], "")
D[(R, 56, "9080")] = ("Accurate", ["examples/collections/mcp.json:9"], "", "C-5")
D[(R, 66, "Start Resumable File Upload")] = ("Accurate", ["examples/collections/google_drive.json:224"], "request name", "C-5")
D[(R, 69, "Upload File Chunk (Resumable)")] = ("Accurate", ["examples/collections/google_drive.json:246"], "request name", "C-5")
for ln in (67, 68, 71, 72):
    W[(R, ln)] = (EXT, [], "Google Drive API behaviour")
W[(R, 86)] = (PH, [], "")
W[(R, 88)] = (PH, [], "")
D[(R, 92, "Jira Cloud MCP")] = ("Accurate", ["examples/environments/jira_cloud.json:4"], "environment name", "C-3")
D[(R, 178, "GitLab MCP")] = ("Accurate", ["examples/environments/gitlab.json:4"], "environment name", "C-3")
D[(R, 279, "GitHub MCP")] = ("Accurate", ["examples/environments/github.json:4"], "environment name", "C-3")
for ln in (95, 181, 282):
    D[(R, ln, "/mcp")] = ("Accurate", ["pypost/core/mcp_transport_routes.py:8"], "")
D[(R, 99, "Authorization: Basic {{ base64(jira_credentials) }}")] = ("Accurate", ["examples/collections/jira_mcp.json:40"], "", "C-3")
D[(R, 110, "42")] = ("Accurate", ["pypost/core/function_registry.py:41"], "to_int accepts native int", "C-9")
D[(R, 110, '"42"')] = ("Accurate", ["pypost/core/function_registry.py:43"], "to_int accepts decimal string", "C-9")
D[(R, 144, "fields.parent")] = ("Accurate", ["examples/collections/jira_mcp.json:570"], "", "C-3")
D[(R, 161, "jira_batch_create_issues")] = ("Accurate", ["examples/collections/jira_mcp.json:3"],
                                           "absent: no request normalizes to this tool name", "C-5")
W[(R, 172)] = (PH, [], "")
W[(R, 189)] = (EXT, [], "GitLab token scopes")
W[(R, 190)] = (EXT, [], "GitLab token scopes")
D[(R, 194, "Authorization: Bearer {{ gitlab_token }}")] = ("Accurate", ["examples/collections/gitlab_mcp.json:40"], "", "C-3")
for ln in (196, 310):
    D[(R, ln, "Bearer")] = ("Accurate", ["pypost/core/sensitive_text_sanitizer.py:21", "pypost/core/sensitive_text_sanitizer.py:54"],
                            "Bearer values redacted", "C-9")
W[(R, 197)] = (EXT, [], "GitLab header alternative")
W[(R, 205)] = (PH, [], "")
D[(R, 206, "/api/v4/...")] = ("Accurate", ["examples/collections/gitlab_mcp.json:37", "examples/collections/gitlab_mcp.json:61"], "")
W[(R, 217)] = (PH, [], "")
for ln in (218, 219, 225):
    W[(R, ln)] = ("Accurate", ["pypost/core/function_registry.py:24", "examples/collections/gitlab_mcp.json:112"],
                  "urlencode(safe='') encodes '/' as %2F", "C-9")
D[(R, 220, "IID")] = (NC, [], "GitLab term")
for ln in (228, 231, 345, 347, 348):
    W[(R, ln)] = ("Accurate", ["pypost/core/http_client.py:48", "pypost/core/http_client.py:55"],
                  "_assert_no_dot_path_segments rejects whole '.'/'..' and blank segments", "C-9")
W[(R, 230)] = ("Accurate", ["pypost/core/http_client.py:56"], "only whole-segment dots rejected", "C-9")
D[(R, 253, "1")] = ("Accurate", ["examples/collections/gitlab_mcp.json:97"], "page default 1")
D[(R, 253, "20")] = ("Accurate", ["examples/collections/gitlab_mcp.json:103"], "per_page default 20")
D[(R, 255, "max_response_bytes")] = ("Accurate", [f"{SET}:163"], "", "C-3")
W[(R, 272)] = ("Accurate", ["examples/pypost-library.yaml:38"], "GHES base described in variable", "C-3")
W[(R, 273)] = (PH, [], "")
W[(R, 274)] = (PH, [], "")
D[(R, 293, "GET /user")] = ("Accurate", ["examples/collections/github_mcp.json:45"], "", "C-5")
for ln in (301, 302, 303, 304, 311, 339, 382, 384, 386):
    W[(R, ln)] = (EXT, [], "GitHub API/token behaviour")
D[(R, 308, "Authorization: Bearer {{ github_token }}")] = ("Accurate", ["examples/collections/github_mcp.json:49"], "", "C-3")
D[(R, 309, "Accept: application/vnd.github+json")] = ("Accurate", ["examples/collections/github_mcp.json:47"], "", "C-3")
D[(R, 309, "X-GitHub-Api-Version: 2022-11-28")] = ("Accurate", ["examples/collections/github_mcp.json:48"], "", "C-3")
W[(R, 317)] = ("Accurate", ["examples/pypost-library.yaml:38"], "", "C-3")
W[(R, 338)] = ("Accurate", ["examples/collections/github_mcp.json:180"], "workflow_id urlencoded as one segment", "C-9")
D[(R, 372, "1")] = ("Accurate", ["examples/collections/github_mcp.json:111"], "page default 1")
D[(R, 372, "30")] = ("Accurate", ["examples/collections/github_mcp.json:117"], "per_page default 30")
D[(R, 372, "100")] = (EXT, [], "GitHub API maximum")
W[(R, 394)] = (NC, [], "")
W[(R, 397)] = (PH, [], "token prefixes")
D[(R, 400, "environments.json")] = ("Accurate", [".gitignore:61"], "gitignored", "C-2")
D[(R, 402, "examples/{collections,environments}/")] = ("Accurate", ["git ls-files examples/collections/ (directory)",
                                                                    "git ls-files examples/environments/ (directory)"], "", "C-2")
for ln, c, f in [(404, "mcp.json", "collections/mcp.json"), (408, "jira_mcp.json", "collections/jira_mcp.json"),
                 (408, "jira_cloud.json", "environments/jira_cloud.json"), (409, "gitlab_mcp.json", "collections/gitlab_mcp.json"),
                 (409, "gitlab.json", "environments/gitlab.json"), (409, "github_mcp.json", "collections/github_mcp.json"),
                 (410, "github.json", "environments/github.json")]:
    D[(R, ln, c)] = ("Accurate", [f"git ls-files examples/{f}"], "", "C-2")
ADD += [
    (R, 13, "C-3", "presets never carry tokens", "Accurate", [f"{LIB}:52", f"{LIB}:62"], "presets hold URLs/project only"),
    (R, 136, "C-8", "Included table lists every MCP-exposed Jira request", "Inaccurate",
     ["examples/collections/jira_mcp.json:3"], "22 ids listed; jira-get-current-user (23rd) missing"),
    (R, 150, "C-9", "move-issues-to-backlog capped at 50 issues per batch", "U-EXT", [], "Jira Agile limit"),
    (R, 124, "C-9", "booleans/floats/padded/nonnumeric IDs rejected before HTTP", "Accurate",
     ["pypost/core/function_registry.py:41", "pypost/core/function_registry.py:45"], "to_int strict"),
    (R, 193, "C-9", "token never published in tool schema; agent cannot override", "Accurate",
     ["pypost/core/mcp_secrets_policy.py:62", "pypost/core/mcp_secrets_policy.py:70"], "inputSchema built without env or hidden secrets"),
    (R, 213, "C-9", "every project-scoped tool publishes optional gitlab_project", "Accurate",
     ["examples/collections/gitlab_mcp.json:112"], "mcp_params gitlab_project optional (by reading)"),
    (R, 253, "C-9", "gitlab_get_file returns raw content as text", "U-EXT", [], "GitLab raw endpoint"),
    (R, 343, "C-9", "dispatch inputs keep JSON types (to_json)", "Accurate", ["pypost/core/function_registry.py:65"], ""),
    (R, 374, "C-3", "event must be APPROVE/REQUEST_CHANGES/COMMENT", "Accurate", ["examples/collections/github_mcp.json:996"], ""),
]

# ---- doc/mcp_integration.md (166 lines, read in full)
R = "doc/mcp_integration.md"
IMPL = "pypost/core/mcp_server_impl.py"
ROUTES = "pypost/core/mcp_transport_routes.py:8"
SSE = "pypost/core/mcp_transport_routes.py:9"
DLG = "pypost/ui/dialogs/mcp_servers_dialog.py"
for c, ln in [("Model Context Protocol (MCP)", 6), ("Configure Request", 16), ("Create an endpoint", 21),
              ("Connect Agent", 29), ("list tools", 63), ("call tools", 64), ("JSON envelope", 80),
              ("Breaking change:", 104), ("not", 105), ("Verify in Cursor:", 111)]:
    D[(R, ln, c)] = (NC, [], "prose emphasis / step lead-in")
D[(R, 18, '"MCP Tool"')] = ("Accurate", ["pypost/ui/widgets/request_editor.py:131"], "QCheckBox('MCP Tool')")
D[(R, 19, "Ctrl+S")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:454", "pypost/ui/widgets/request_editor.py:462"], "")
D[(R, 19, "Save")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:454"], "save_action in request editor Actions menu")
D[(R, 22, "Add…")] = ("Accurate", [f"{DLG}:138"], "")
D[(R, 34, "http://127.0.0.1:1080/mcp")] = ("Accurate", [f"{SET}:139", f"{SET}:140", ROUTES], "legacy prefill host/port + /mcp route", "C-5")
D[(R, 37, "http://localhost:1080/mcp")] = ("Accurate", [ROUTES], "")
D[(R, 40, "http://127.0.0.1:9080/mcp")] = ("Accurate", [f"{SET}:152", f"{SET}:153", "pypost/core/metrics_server.py:166"], "")
D[(R, 40, "9080")] = ("Accurate", [f"{SET}:152"], "metrics_port", "C-5")
D[(R, 41, "/metrics")] = ("Accurate", [MS], "")
D[(R, 45, ".cursor/mcp.json")] = (EXT, [], "Cursor configuration location", "C-5")
for ln in (49, 50, 131, 132):
    W[(R, ln)] = (EXT, [], "client configuration schema (Cursor / Claude Desktop)")
for ln in (51, 133):
    W[(R, ln)] = ("Accurate", [f"{SET}:139", f"{SET}:140", ROUTES], "url element: default host/port + /mcp")
D[(R, 57, "Settings → Features → MCP")] = (EXT, [], "Cursor UI menu path")
D[(R, 61, "http://127.0.0.1:1080/mcp")] = ("Accurate", [ROUTES, f"{SET}:139"], "")
D[(R, 74, "Enable MCP Server")] = ("Inaccurate", ["pypost/core/environment_messages.py:51"],
                                  "label is 'Enable MCP (Model Context Protocol)'")
D[(R, 80, "call_tool")] = ("Accurate", [f"{IMPL}:70"], "call_tool handler returns envelope", "C-5")
D[(R, 80, "TextContent.text")] = ("Accurate", [f"{IMPL}:70"], "envelope serialized as text content", "C-5")
D[(R, 81, "json.loads")] = (NC, [], "client-side instruction")
D[(R, 86, "status")] = ("Accurate", [f"{IMPL}:86"], "", "C-5")
D[(R, 86, "int")] = ("Accurate", [f"{IMPL}:86"], "status_code int", "C-5")
D[(R, 86, "0")] = ("Accurate", [f"{IMPL}:66"], "status_code 0 = not completed", "C-5")
W[(R, 87)] = ("Accurate", [f"{IMPL}:87", f"{IMPL}:63"], "error = execution_error or status 0", "C-5")
D[(R, 88, "body")] = ("Accurate", [f"{IMPL}:88"], "", "C-5")
D[(R, 88, "str")] = ("Accurate", [f"{IMPL}:79"], "", "C-5")
W[(R, 89)] = ("Accurate", [f"{IMPL}:90", f"{IMPL}:91"], "logs only when script_logs", "C-5")
D[(R, 94, "import json")] = (NC, [], "client example code")
for ln, c, at in [(96, "payload = json.loads(result.content[0].text)", 70), (97, 'if payload["error"]:', 87),
                  (98, 'raise RuntimeError(payload.get("error_message", "PyPost execution failed"))', 95),
                  (99, 'http_status = payload["status"]', 86), (100, 'response_body = payload["body"]', 88),
                  (101, 'script_logs = payload.get("logs", [])', 91)]:
    W[(R, ln)] = ("Accurate", [f"{IMPL}:{at}"], "envelope field used by example", "C-5")
D[(R, 116, "error")] = ("Accurate", [f"{IMPL}:87"], "", "C-5")
D[(R, 116, "logs")] = ("Accurate", [f"{IMPL}:91"], "", "C-5")
D[(R, 116, "status")] = ("Accurate", [f"{IMPL}:86"], "", "C-5")
D[(R, 116, "body")] = ("Accurate", [f"{IMPL}:88"], "", "C-5")
W[(R, 117)] = (NC, [], "client prompt advice")
D[(R, 141, "/sse/")] = ("Accurate", [SSE, "pypost/core/metrics_server.py:167"], "")
D[(R, 142, "/mcp")] = ("Accurate", [ROUTES], "")
D[(R, 145, "http://127.0.0.1:1080/sse/")] = ("Accurate", [SSE, f"{SET}:139"], "legacy SSE URL", "C-5")
D[(R, 152, "127.0.0.1")] = ("Accurate", [f"{SET}:140"], "")
D[(R, 153, "0.0.0.0")] = ("U-RUNTIME", [], "network exposure needs a running bind; no auth layer found in mcp_streamable_http.py")
D[(R, 159, "http://127.0.0.1:1080/mcp")] = ("Accurate", [ROUTES, f"{SET}:139"], "")
D[(R, 160, "MCP Servers… → Tools…")] = ("Accurate", [f"{DLG}:98", f"{DLG}:148"], "")
D[(R, 162, "TextContent.text")] = ("Accurate", [f"{IMPL}:70"], "", "C-5")
D[(R, 162, "error")] = ("Accurate", [f"{IMPL}:87"], "", "C-5")
D[(R, 162, "status")] = ("Accurate", [f"{IMPL}:86"], "", "C-5")
D[(R, 166, "call_tool")] = ("Accurate", ["tests/test_mcp_server_integration.py:121"], "covered by the named test module", "C-5")
D[(R, 166, "list_tools")] = ("Accurate", [f"{IMPL}:135"], "", "C-5")
ADD += [
    (R, 11, "C-9", "saved requests exposed as tools; agent executes them", "Accurate", [f"{IMPL}:344", f"{IMPL}:135"], ""),
    (R, 25, "C-5", "new endpoint default port 1080", "Accurate", [f"{SET}:139", f"{DLG}:498"],
     "legacy mcp_port prefill; suggest_available_port picks a free port"),
    (R, 26, "C-9", "top bar shows aggregate number of running servers", "Accurate",
     ["pypost/ui/presenters/mcp_controls_presenter.py:307"], "'MCP Servers: N running'"),
    (R, 70, "C-9", "switching top-bar environment does not change a running endpoint", "Accurate",
     [f"{SET}:76"], "each server configuration holds its own environment id (by code reading)"),
    (R, 72, "C-6", "ports unique across endpoints", "Accurate", [f"{SET}:179", "pypost/ui/mcp_port_validation.py:31"], ""),
    (R, 75, "C-7", "MCP Servers… → Convert current legacy MCP setting…", "Accurate", [f"{DLG}:98", f"{DLG}:161"], ""),
    (R, 98, "C-5", "error_message field on execution failure", "Accurate", [f"{IMPL}:95"], ""),
    (R, 105, "C-9", "protocol errors are not JSON envelopes", "Accurate", [f"{IMPL}:70"],
     "envelope only built from ExecutionResult (by code reading)"),
    (R, 151, "C-9", "running-row edit that cannot bind keeps previous endpoint and reports in row", "Accurate",
     ["pypost/core/mcp_server_registry.py:57", "pypost/core/mcp_server_registry.py:529"], ""),
    (R, 141, "C-9", "legacy SSE still mounted", "Accurate", ["pypost/core/metrics_server.py:167", SSE], ""),
]

# ---- doc/prometheus_monitoring.md (200 lines, read in full). Metric rows (:50-:163) are graded
# by s2v2_prom.py (name, type, labelnames, each label value at its emit site, production caller);
# span candidates on those rows are duplicates of the per-row claims. PO overrides prom records.
R = "doc/prometheus_monitoring.md"
PROM_ROWS = True
WSP = "pypost/ui/presenters/websocket_presenter.py"
NOT_EMITTED = "value never emitted: track_websocket_session_* called only with literals at " + \
    f"{WSP}:400 (success), :515 (failure), :417 (clean/peer_close)"
PO = {
    (53, "gui_new_tab_actions_total value shortcut"): ("Accurate", ["pypost/ui/main_window.py:264"], ""),
    (53, "gui_new_tab_actions_total value last_tab"): ("Accurate", ["pypost/ui/presenters/tabs_presenter_close.py:69"], ""),
    (68, "response_body_truncated_total value max_response_bytes"): ("Accurate", [f"{SET}:163", "pypost/core/http_client.py:372"], "setting name, not a label value"),
    (71, "request_errors_total value timeout"): ("Accurate", ["pypost/models/errors.py:10", "pypost/core/request_service.py:399"], "ErrorCategory.TIMEOUT"),
    (71, "request_errors_total value unknown"): ("Accurate", ["pypost/models/errors.py:16"], "ErrorCategory.UNKNOWN"),
    (75, "request_retries_total value timeout"): ("Accurate", ["pypost/models/errors.py:10", "pypost/core/request_service.py:203"], "category.value"),
    (91, "mcp_requests_received_total value list_tools"): ("Inaccurate", ["pypost/core/mcp_server_impl.py:163", "pypost/core/mcp_server_impl.py:168", "pypost/core/mcp_server_impl.py:190"],
                                                           "request-tool server labels the upstream HTTP method (GET/POST/WEBSOCKET); list_tools is not tracked"),
    (91, "mcp_requests_received_total value call_tool"): ("Inaccurate", ["pypost/core/mcp_server_impl.py:168", "pypost/core/mcp_server_impl.py:190"],
                                                          "method label = item.method, not 'call_tool'"),
    (91, "mcp_requests_received_total value read_resource:metrics"): ("Accurate", ["pypost/core/metrics_server.py:133"], ""),
    (93, "mcp_server_up value 1"): ("Accurate", ["pypost/core/metrics_registry.py:577", "pypost/core/metrics_registry.py:584", "pypost/core/mcp_server_registry.py:1714"], ""),
    (93, "mcp_server_up value 0"): ("Accurate", ["pypost/core/metrics_registry.py:577"], ""),
    (135, "websocket_sessions_opened_total value timeout"): ("Inaccurate", [f"{WSP}:400", f"{WSP}:515"], NOT_EMITTED),
    (135, "websocket_sessions_opened_total value tls_rejected"): ("Inaccurate", [f"{WSP}:400", f"{WSP}:515"], NOT_EMITTED),
    (137, "websocket_messages_total value text"): ("Accurate", ["pypost/models/websocket.py:14", f"{WSP}:458"], "WsMessageFormat.TEXT"),
    (137, "websocket_messages_total value binary"): ("Inaccurate", ["pypost/models/websocket.py:13", f"{WSP}:458"],
                                                     "kind = WsMessageFormat value: text/json/hex/base64"),
    (143, "websocket_probe_duration_seconds value timeout"): ("Accurate", ["pypost/core/websocket_probe.py:23", "pypost/core/websocket_mcp_tools.py:285"], "ProbeOutcome.TIMEOUT"),
}
for v in ("heartbeat_timeout", "transport_error", "reconnect_exhausted", "forced"):
    PO[(136, f"websocket_sessions_closed_total value {v}")] = ("Inaccurate", [f"{WSP}:417"], NOT_EMITTED)
for v in ("ping", "pong"):
    PO[(137, f"websocket_messages_total value {v}")] = ("Inaccurate", ["pypost/models/websocket.py:13", f"{WSP}:458"],
                                                       "kind = WsMessageFormat value: text/json/hex/base64")
for ln, m in ((137, "websocket_messages_total"), (138, "websocket_message_bytes_total")):
    PO[(ln, f"{m} value inbound")] = ("Inaccurate", [f"{WSP}:458", f"{WSP}:459"], "only 'outbound' is emitted")
for v in ("runtime", "hover", "curl", "http"):
    loc = {"runtime": "pypost/core/template_service.py:63", "hover": "pypost/ui/widgets/mixins.py:148",
           "curl": "pypost/core/curl_generator.py:26", "http": "pypost/core/template_service.py:233"}[v]
    PO[(77, f"template_expression_render_attempts_total value {v}")] = ("Accurate", [loc], "render_path argument")
    PO[(79, f"template_expression_render_duration_seconds value {v}")] = ("Accurate", [loc], "render_path argument")
DEAD = "track method has no production caller (only adapter pypost/core/qt/metrics_websocket.py:23-29); covered by PYPOST-1667 dead-counter decision"
for v in ("capacity", "memory_budget"):
    PO[(139, f"websocket_stream_entries_dropped_total value {v}")] = ("Inaccurate", ["pypost/core/metrics_registry.py:832"], DEAD)
for v in ("scheduled", "succeeded", "exhausted"):
    PO[(140, f"websocket_reconnect_attempts_total value {v}")] = ("Inaccurate", ["pypost/core/metrics_registry.py:837"], DEAD)
PO[(93, "mcp_server_up has a production caller")] = (
    "Accurate", ["pypost/core/mcp_server_registry.py:1714", "pypost/core/metrics_registry.py:584"],
    "set via set_mcp_server_instance_counts (registry :584), called by the server registry")
PROM_COVER = "PYPOST-1667"
D[(R, 14, "http://127.0.0.1:9080/metrics")] = ("Accurate", [f"{SET}:152", f"{SET}:153", MS], "")
D[(R, 15, "http://127.0.0.1:9080/mcp")] = ("Accurate", [f"{SET}:152", "pypost/core/metrics_server.py:166"], "")
for ln in (15, 99, 180):
    D[(R, ln, "metrics://all")] = ("Accurate", ["pypost/core/metrics_server.py:125", "pypost/core/metrics_server.py:144"], "", "C-5")
D[(R, 17, "0.0.0.0")] = ("Inaccurate", [f"{SET}:153"], "metrics_host default is \"127.0.0.1\"")
D[(R, 17, "9080")] = ("Accurate", [f"{SET}:152"], "", "C-5")
D[(R, 18, "127.0.0.1")] = ("Accurate", [f"{SET}:153"], "")
D[(R, 28, "curl -s http://127.0.0.1:9080/metrics | head")] = ("Accurate", [MS, f"{SET}:152"], "curl/head are OS tools; URL verified")
D[(R, 31, "# HELP")] = ("U-EXT", [], "prometheus_client exposition format", "C-4")
D[(R, 31, "_total")] = ("Accurate", ["pypost/core/metrics_registry.py:123"], "counter names end in _total", "C-4")
D[(R, 35, "44 Prometheus instruments")] = (DUP, [], "graded as the C-8 claim on this span")
D[(R, 36, "pypost/core/metrics_registry.py")] = ("Accurate", ["git ls-files pypost/core/metrics_registry.py"], "", "C-2")
D[(R, 36, "38 counters")] = (DUP, [], "graded as the C-8 claim")
D[(R, 37, ", and")] = (NC, [], "bold fragment between two bold counts")
D[(R, 43, "rg 'Counter\\(|Histogram\\(|Gauge\\(' pypost/core/metrics_registry.py | wc -l")] = (
    "Inaccurate", ["pypost/core/metrics_registry.py:122"], "command prints 67 (55 Counter + 5 Gauge + 7 Histogram), not 44")
D[(R, 77, "{{…}}")] = ("Accurate", ["pypost/core/template_service.py:7"], "Jinja placeholder syntax", "C-9")
W[(R, 82)] = ("Accurate", ["pypost/core/template_service_render.py:115", "pypost/core/template_service.py:233"],
              "http render_path + render_error outcome on strict conversion failure", "C-4")
D[(R, 84, "template_integer_conversion_failed")] = ("Accurate", ["pypost/core/http_client.py:270"], "ERROR event", "C-9")
D[(R, 98, "port 9080")] = ("Accurate", [f"{SET}:152"], "")
W[(R, 114)] = ("Accurate", ["pypost/ui/presenters/mcp_client_presenter.py:533"], "result recorded per settled worker", "C-4")
W[(R, 115)] = ("U-RUNTIME", [], "CallToolResult isError handling needs a live MCP server; searched mcp_client_presenter.py:520-535", "C-9")
for c in ("McpClientPresenter", "metrics=", "TabsPresenter._metrics"):
    D[(R, 117 if c != "TabsPresenter._metrics" else 118, c)] = ("Accurate", ["pypost/ui/presenters/mcp_client_presenter.py:528"], "", "C-9")
D[(R, 120, "user")] = ("Accurate", ["pypost/ui/presenters/mcp_client_presenter.py:190"], "", "C-4")
D[(R, 120, "error")] = ("Inaccurate", ["pypost/ui/presenters/mcp_client_presenter.py:190", "pypost/ui/presenters/mcp_client_presenter.py:199"],
                         "value never emitted: _release_session is called only with reason 'user' (:190) and 'teardown' (:199)", "C-4")
D[(R, 121, "teardown")] = ("Accurate", ["pypost/ui/presenters/mcp_client_presenter.py:199"], "_release_session(reason=\"teardown\")", "C-4")
W[(R, 145)] = ("Inaccurate", [f"{WSP}:458"], "kind='text' emitted; see :146 for binary", "C-4")
D[(R, 145, 'websocket_messages_total{direction="outbound",kind="text"}')] = ("Accurate", [f"{WSP}:458", "pypost/models/websocket.py:14"], "", "C-4")
D[(R, 146, 'kind="binary"')] = ("Inaccurate", [f"{WSP}:458", "pypost/models/websocket.py:13"], "kind values text/json/hex/base64", "C-4")
D[(R, 147, 'websocket_message_bytes_total{direction="outbound"}')] = ("Accurate", [f"{WSP}:459"], "", "C-4")
D[(R, 37, "3 histograms")] = (DUP, [], "graded as the C-8 claim (ADD)")
D[(R, 153, "out")] = ("Accurate", ["pypost/core/websocket_transport_protocol.py:24"], "", "C-9")
D[(R, 153, "outbound")] = ("Accurate", [f"{WSP}:458"], "", "C-4")
D[(R, 167, "prometheus.yml")] = (EXT, [], "Prometheus server file")
for ln in (170, 172, 175):
    W[(R, ln)] = (EXT, [], "Prometheus scrape configuration schema")
D[(R, 174, "metrics_path: /metrics")] = ("Accurate", [MS], "")
D[(R, 181, "http://127.0.0.1:9080/mcp")] = ("Accurate", ["pypost/core/metrics_server.py:166", f"{SET}:152"], "")
ADD += [
    (R, 3, "C-4", "metrics cover HTTP traffic, MCP tool usage and errors", "Accurate",
     ["pypost/core/metrics_registry.py:267", "pypost/core/metrics_registry.py:390", "pypost/core/metrics_registry.py:300"], ""),
    (R, 9, "C-9", "observability server starts when the application launches", "Accurate", ["pypost/main.py:85"], ""),
    (R, 20, "C-7", "Settings via Ctrl+, or F12", "Accurate", ["pypost/ui/main_window.py:247"], ""),
    (R, 21, "C-9", "after saving, metrics server restarts automatically", "Accurate", ["pypost/ui/main_window.py:407"], ""),
    (R, 35, "C-8", "44 Prometheus instruments", "Inaccurate", ["pypost/core/metrics_registry.py:122"],
     "67 constructors (grep -c 'Counter(|Gauge(|Histogram(' metrics_registry.py)"),
    (R, 36, "C-8", "38 counters", "Inaccurate", ["pypost/core/metrics_registry.py:122"], "55 Counter("),
    (R, 37, "C-8", "3 gauges", "Inaccurate", ["pypost/core/metrics_registry.py:134"], "5 Gauge("),
    (R, 37, "C-8", "3 histograms", "Inaccurate", ["pypost/core/metrics_registry.py:128"], "7 Histogram("),
    (R, 38, "C-4", "histograms = MCP tool call, template render, probe durations", "Inaccurate",
     ["pypost/core/metrics_registry.py:128", "pypost/core/metrics_registry.py:402", "pypost/core/metrics_registry.py:408",
      "pypost/core/metrics_registry.py:426"], "also lifecycle teardown and 3 MCP library histograms"),
    (R, 93, "C-9", "mcp_server_up 1 while at least one endpoint running", "Accurate", ["pypost/core/metrics_registry.py:584"], ""),
    (R, 96, "C-9", "mcp_active_env_changes_total does not retarget endpoints", "Accurate", ["pypost/core/metrics_registry.py:433", f"{SET}:76"], "endpoints keep their own environment"),
    (R, 126, "C-9", "same name and reason available through OpenTelemetry", "Inaccurate",
     ["pypost/core/metrics_otel.py:728", "pypost/main.py:84"], "create_otel_metrics_tracker has no production caller; MetricsManager is Prometheus only"),
    (R, 149, "C-9", "empty accepted message adds one message and zero bytes", "Accurate", [f"{WSP}:458", f"{WSP}:459"], ""),
    (R, 188, "C-9", "troubleshooting: check Settings for metrics host/port", "Accurate", [f"{SET}:152", f"{SET}:153"], ""),
    (R, 197, "C-8", "inventory is the complete operator catalog", "Inaccurate", ["pypost/core/metrics_registry.py:122"],
     "20 instruments missing (lifecycle_* x5, mcp_library_* x6, gui_variable_autocomplete_* x4, 5 others; PYPOST-1617)"),
]

# ---- doc/user/README.md (44 lines, read in full)
R = "doc/user/README.md"
D[(R, 11, "ws://")] = ("Accurate", ["pypost/core/websocket_security_policy.py:16"], "ws/wss schemes accepted", "C-9")
D[(R, 11, "wss://")] = ("Accurate", ["pypost/core/websocket_security_policy.py:16"], "", "C-9")
D[(R, 14, "{{ variables }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "Jinja placeholders", "C-9")
D[(R, 31, "{{ var }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "", "C-9")
ADD += [
    (R, 10, "C-9", "HTTP methods GET/POST/PUT/DELETE/PATCH 'and more'", "Accurate",
     ["pypost/ui/widgets/request_editor.py:100"], "combo has exactly the five listed; 'and more' only if typed (editable combo)"),
    (R, 15, "C-9", "post-response Python scripts", "Accurate", ["pypost/core/request_service.py:424"], "script stage"),
    (R, 16, "C-9", "history and copy as cURL", "Accurate", ["pypost/core/curl_generator.py:26", "pypost/core/history_manager.py:67"], ""),
    (R, 17, "C-9", "MCP Client tab lists and invokes remote tools", "Accurate",
     ["pypost/ui/presenters/mcp_client_presenter.py:528", "pypost/ui/presenters/mcp_client_presenter.py:533"], ""),
    (R, 18, "C-9", "requests and WebSocket profiles can be MCP tools", "Accurate",
     ["pypost/ui/widgets/request_editor.py:131", "pypost/ui/widgets/websocket/connection_editor.py:145"], ""),
    (R, 19, "C-9", "Settings: timeouts, retries, themes, encryption, metrics ports", "Accurate",
     [f"{SET}:132", f"{SET}:10", f"{SET}:152"], ""),
]

# ---- doc/user/getting-started.md (110 lines, read in full)
R = "doc/user/getting-started.md"
D[(R, 16, ".venv")] = ("Accurate", ["Makefile:16", "Makefile:35"], "", "C-2")
D[(R, 21, "python3 -m venv .venv")] = ("Accurate", ["Makefile:35"], "")
D[(R, 22, "source .venv/bin/activate          # Windows: .venv\\Scripts\\activate")] = ("U-EXT", [], "CPython venv layout")
D[(R, 23, 'pip install -e ".[dev,otel]"')] = ("Accurate", ["pyproject.toml:30", "pyproject.toml:42", "Makefile:53"], "")
D[(R, 34, "pip install -e .")] = ("Accurate", ["pyproject.toml:48"], "installs console scripts")
D[(R, 44, "python -m pypost")] = ("Accurate", ["git ls-files pypost/__main__.py"], "")
D[(R, 47, "PYTHONPATH")] = ("Accurate", ["Makefile:156"], "", "C-1")
D[(R, 50, "PYTHONPATH=. python pypost/main.py")] = ("Accurate", ["pypost/main.py:201", "Makefile:156"], "")
D[(R, 54, "port 1080")] = ("Accurate", [f"{SET}:139"], "legacy prefill default")
D[(R, 55, "port 9080")] = ("Accurate", [f"{SET}:152"], "")
D[(R, 57, "python -m pypost.daemon")] = ("Accurate", ["pypost/daemon.py:79", "Makefile:159"], "")
D[(R, 62, "Local")] = (PH, [], "")
D[(R, 63, "host")] = (PH, [], "example variable name, not a settings key")
D[(R, 63, "https://httpbin.org")] = (PH, [], "")
D[(R, 65, "{{ host }}/get")] = (PH, [], "")
D[(R, 65, "GET")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:100"], "")
D[(R, 68, "Ctrl+S")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:454"], "")
D[(R, 68, "Actions → Save")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:113", "pypost/ui/widgets/request_editor.py:454"], "")
for ln in range(73, 85):
    W[(R, ln)] = (NC, [], "ASCII diagram (each step is graded where the prose states it)")
D[(R, 91, "platformdirs")] = ("Accurate", ["pypost/core/config_manager.py:9", "pypost/core/storage.py:10"], "", "C-2")
D[(R, 95, "settings.json")] = ("Accurate", ["pypost/core/config_manager.py:35", "pypost/core/config_manager.py:36"], "user_config_dir")
D[(R, 96, "collections/")] = ("Accurate", ["pypost/core/storage.py:59", "pypost/core/storage.py:60"], "user_data_dir")
D[(R, 96, "environments.json")] = ("Accurate", ["pypost/core/storage.py:62"], "")
D[(R, 96, "history.json")] = ("Accurate", ["pypost/core/history_manager.py:67"], "")
D[(R, 98, "pypost")] = ("Accurate", ["pypost/core/storage.py:59", "pypost/core/config_manager.py:27"], "app_name 'pypost'", "C-2")
D[(R, 108, "http://<host>:<port>/mcp")] = ("Accurate", ["pypost/core/mcp_transport_routes.py:8"], "")
ADD += [
    (R, 5, "C-1", "Python 3.11 or newer", "Accurate", ["pyproject.toml:11"], ""),
    (R, 16, "C-9", "make install creates .venv and installs dependencies", "Accurate", ["Makefile:35", "Makefile:53"], ""),
    (R, 53, "C-9", "no end-user CLI for sending requests", "Accurate", ["pyproject.toml:48", "pyproject.toml:50"],
     "console scripts are GUI, daemon and agent-UI MCP only"),
    (R, 66, "C-9", "Send button / F5 / Ctrl+Enter send the request", "Accurate", ["pypost/ui/main_window.py:306", "pypost/ui/main_window.py:307"], ""),
    (R, 67, "C-9", "response pane shows status, timing and body", "Accurate", ["pypost/ui/widgets/response_view.py:70"], ""),
    (R, 96, "C-2", "alert log in data dir", "Accurate", ["pypost/ui/widgets/settings/security_alert_section.py:15",
                                                        "pypost/ui/widgets/settings/security_alert_section.py:21"], "pypost-alerts.log"),
    (R, 98, "C-2", "macOS Application Support location", "U-EXT", [], "platformdirs behaviour"),
]

# ---- doc/user/interface.md (112 lines, read in full)
R = "doc/user/interface.md"
for ln in range(8, 24):
    W[(R, ln)] = (NC, [], "ASCII layout diagram; each region is graded where the prose states it")
D[(R, 30, "Help → About")] = ("Accurate", ["pypost/ui/main_window.py:238", "pypost/ui/main_window.py:240"], "")
D[(R, 29, "Help → Hotkeys")] = ("Accurate", ["pypost/ui/main_window.py:238", "pypost/ui/main_window.py:239"], "")
D[(R, 34, "Environment dropdown")] = ("Accurate", ["pypost/ui/presenters/env_presenter.py:111"], "'Environment:' combo", "C-9")
D[(R, 39, "MCP status")] = ("Accurate", ["pypost/ui/presenters/mcp_controls_presenter.py:307"], "running/failed summary", "C-9")
D[(R, 57, "or press          to open the")] = (NC, [], "scanner artefact between bold spans")
D[(R, 57, "and choose")] = (NC, [], "scanner artefact between bold spans")
for ln in (77,):
    D[(R, ln, "ws://")] = ("Accurate", ["pypost/core/websocket_security_policy.py:16"], "", "C-9")
    D[(R, ln, "wss://")] = ("Accurate", ["pypost/core/websocket_security_policy.py:16"], "", "C-9")
for c in ("DISCONNECTED", "CONNECTING", "CONNECTED"):
    D[(R, 78, c)] = ("Inaccurate", ["pypost/ui/widgets/websocket/state_badge.py:32"],
                     "WebSocket badge labels are Idle, Connecting..., Open, Closing..., Reconnecting, Failed, Closed", "C-7")
D[(R, 82, "Stream Inspector")] = ("Accurate", ["pypost/ui/widgets/websocket/websocket_tab.py:116"], "stream view in vertical splitter", "C-9")
D[(R, 84, "Composer & Messages")] = ("Accurate", ["pypost/ui/widgets/websocket/websocket_tab.py:122", "pypost/ui/widgets/websocket/websocket_tab.py:130"], "", "C-9")
D[(R, 94, "http://127.0.0.1:1080/mcp")] = (PH, [], "example target URL")
D[(R, 95, "Connect")] = ("Accurate", ["pypost/ui/widgets/mcp_client/connection_bar.py:47"], "")
D[(R, 95, "Disconnect")] = ("Accurate", ["pypost/ui/widgets/mcp_client/connection_bar.py:51"], "")
D[(R, 95, "Refresh")] = ("Accurate", ["pypost/ui/widgets/mcp_client/connection_bar.py:55"], "")
D[(R, 96, "{{ variable }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "", "C-9")
D[(R, 97, "Authorization")] = (PH, [], "example header")
D[(R, 99, "Tool browser")] = ("Accurate", ["pypost/ui/widgets/mcp_client/mcp_client_tab.py:105"], "", "C-9")
D[(R, 99, "list_tools")] = ("Accurate", ["pypost/ui/presenters/mcp_client_presenter.py:528"], "", "C-5")
D[(R, 100, "Invoke column")] = ("Accurate", ["pypost/ui/widgets/mcp_client/mcp_client_tab.py:107"], "", "C-9")
D[(R, 105, "inbound")] = (NC, [], "emphasis")
ADD += [
    (R, 9, "C-7", "menu bar File | Help", "Accurate", ["pypost/ui/main_window.py:225", "pypost/ui/main_window.py:238"], ""),
    (R, 35, "C-9", "top-bar environment does not retarget MCP endpoints", "Accurate", [f"{SET}:76"], ""),
    (R, 48, "C-7", "collection tree context menu: open in new tab, rename, delete", "Accurate",
     ["pypost/ui/presenters/collection_tree_actions.py:123", "pypost/ui/presenters/collection_tree_actions.py:124"], ""),
    (R, 57, "C-7", "protocol picker: HTTP Request, WebSocket, MCP Client", "Accurate", ["pypost/ui/widgets/new_tab_protocol_picker.py:36"], ""),
    (R, 59, "C-9", "closing last tab shows the picker", "Accurate", ["pypost/ui/presenters/tabs_presenter_close.py:69"], ""),
    (R, 83, "C-9", "stream inspector: direction/kind filter, search, tail", "Accurate",
     ["pypost/ui/widgets/websocket/stream_view.py:146", "pypost/ui/widgets/websocket/stream_view.py:3"], ""),
    (R, 83, "C-7", "stream export formats JSON, NDJSON, CSV", "Inaccurate",
     ["pypost/ui/widgets/websocket/stream_view.py:955", "pypost/ui/widgets/websocket/stream_view.py:956"], "JSON and plain-text transcripts only"),
    (R, 84, "C-7", "composer formats Text, JSON, Binary", "Inaccurate", ["pypost/ui/widgets/websocket/composer.py:98",
                                                                           "pypost/ui/widgets/websocket/composer.py:101"], "Text, JSON, Hex, Base64"),
    (R, 101, "C-9", "result pane shows elapsed time", "Accurate", ["pypost/ui/widgets/mcp_client/mcp_result_view.py:49"], ""),
]

# ---- doc/user/requests.md (130 lines, read in full)
R = "doc/user/requests.md"
RE = "pypost/ui/widgets/request_editor.py"
RV = "pypost/ui/widgets/response_view.py"
RM = "pypost/ui/widgets/response_mask_controller.py"
D[(R, 5, "on the tab bar, then choose")] = (NC, [], "scanner artefact between bold spans")
for c, ln in [("GET", 7), ("POST", 7), ("PUT", 7), ("DELETE", 7), ("PATCH", 7)]:
    D[(R, ln, c)] = ("Accurate", [f"{RE}:100"], "method combo item")
D[(R, 8, "{{ host }}/users")] = (PH, [], "")
D[(R, 15, "Outbound MCP:")] = (NC, [], "callout lead-in")
D[(R, 25, "{{ variable }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "", "C-9")
D[(R, 41, "{{ ... }}")] = ("Accurate", ["pypost/ui/widgets/mixins.py:148"], "hover preview render_path='hover'", "C-9")
D[(R, 62, "token")] = (PH, [], "example selector")
D[(R, 62, "password")] = (PH, [], "example selector")
W[(R, 63)] = ("Accurate", ["pypost/core/field_selector_syntax.py:22"], "dot-notation selector syntax", "C-9")
W[(R, 64)] = ("Accurate", ["pypost/core/field_selector_syntax.py:22", "pypost/core/field_selector_syntax.py:73"], "[*] wildcard", "C-9")
D[(R, 78, "50 MB")] = ("Accurate", [f"{SET}:163"], "max_response_bytes=52_428_800")
for ln in (84, 88, 92):
    D[(R, ln, '"***"')] = ("Accurate", [f"{RM}:79", f"{RM}:184"], "", "C-9")
for c, ln in [("Hover tooltips and cursor", 86), ("Copying or setting variables", 93), ("Search synchronization", 98),
              ("Large responses", 100), ("inbound", 125)]:
    D[(R, ln, c)] = (NC, [], "bullet lead-in / emphasis")
D[(R, 87, "Click to reveal")] = ("Accurate", [f"{RM}:472"], "", "C-7")
D[(R, 90, "Click to re-mask")] = ("Accurate", [f"{RM}:472"], "", "C-7")
D[(R, 97, "Set Variable → <key>")] = ("Accurate", [f"{RV}:271"], "", "C-7")
D[(R, 97, "New Variable...")] = ("Accurate", [f"{RV}:281"], "", "C-7")
D[(R, 100, "100 KB")] = ("Accurate", [f"{RV}:43"], "LARGE_DOC_CHAR_THRESHOLD = 100 * 1024 (characters)")
D[(R, 108, "2 of 5")] = ("Accurate", [f"{RV}:231"], "'{current} of {total}'", "C-9")
D[(R, 119, "curl")] = ("Accurate", ["pypost/core/curl_generator.py:26"], "", "C-9")
D[(R, 129, "outbound")] = (NC, [], "emphasis")
ADD += [
    (R, 5, "C-7", "+ button then HTTP Request in protocol picker", "Accurate",
     ["pypost/ui/presenters/tabs_presenter.py:229", "pypost/ui/widgets/new_tab_protocol_picker.py:36"], ""),
    (R, 24, "C-9", "new empty row appears when last row filled", "Accurate", ["pypost/ui/widgets/empty_row_key_value_table.py:38"], ""),
    (R, 27, "C-9", "query params applied to URL on send", "Accurate", ["pypost/core/http_client.py:196"], "by code reading of send path"),
    (R, 31, "C-9", "body formats JSON, YAML, XML, plain text", "Accurate", ["pypost/ui/widgets/fold/fold_region.py:10"], ""),
    (R, 37, "C-9", "YAML as JSON converts on send", "Accurate", ["pypost/core/http_client.py:196", f"{RE}:164"], ""),
    (R, 39, "C-9", "body-oriented method may auto-focus Body tab", "Accurate", [f"{RE}:288"], ""),
    (R, 52, "C-9", "new selector row appears when typing", "Accurate", ["pypost/ui/widgets/hidden_fields_table.py:117"], "by code reading"),
    (R, 56, "C-9", "selectors saved with the request", "Accurate", ["pypost/models/models.py:105"], "hidden_response_fields on RequestData (by code reading)"),
    (R, 73, "C-9", "response pane shows status, time, size, body", "Accurate", [f"{RV}:70"], ""),
    (R, 79, "C-9", "no Settings control for the response size limit", "Accurate", ["pypost/ui/presenters/tabs_presenter.py:863"],
     "max_response_bytes not referenced in pypost/ui/widgets/settings/"),
    (R, 89, "C-9", "revealed value styling (green background, dotted underline)", "U-RUNTIME", [], "visual styling needs a display"),
    (R, 94, "C-9", "drag selection does not toggle re-mask", "U-RUNTIME", [], "searched response_mask_controller.py mouse handlers"),
    (R, 99, "C-9", "reveal makes value searchable; re-mask updates matches", "U-RUNTIME", [], ""),
    (R, 106, "C-9", "Enter moves to next match", "Accurate", [f"{RV}:91"], ""),
    (R, 112, "C-9", "Save creates or overwrites; Save As always creates", "Accurate",
     ["pypost/ui/request_save_orchestrator.py:161", "pypost/ui/request_save_orchestrator.py:192"], ""),
]

# ---- doc/user/websocket.md (139 lines, read in full)
R = "doc/user/websocket.md"
SV = "pypost/ui/widgets/websocket/stream_view.py"
WS = "pypost/models/websocket.py"
BADGE = ("Inaccurate", ["pypost/ui/widgets/websocket/state_badge.py:32"],
         "badge labels Idle, Connecting..., Open, Closing..., Reconnecting, Failed, Closed", "C-7")
for ln in (4, 20):
    D[(R, ln, "ws://")] = ("Accurate", ["pypost/core/websocket_security_policy.py:16"], "", "C-9")
    D[(R, ln, "wss://")] = ("Accurate", ["pypost/core/websocket_security_policy.py:16"], "", "C-9")
for c, ln in [("New blank tab:", 14), (", then choose", 14), ("Saved profile:", 17), ("Presets", 51), ("Sequences", 53),
              ("Direction Filter", 63), ("Frame Kind Filter", 64), ("Text Search", 65), ("Ring Buffer", 90),
              ("Session Ceiling", 93), ("Automatic Reconnection", 99), ("Heartbeat Monitoring", 102),
              ("No                      Compression", 127), ("Handshake Response Introspection", 129)]:
    D[(R, ln, c)] = (NC, [], "bullet lead-in / scanner artefact")
D[(R, 17, "ws <name>")] = ("Accurate", ["pypost/ui/presenters/collection_tree_actions.py:136"], "ws profile item in tree (by code reading)", "C-7")
W[(R, 23)] = (PH, [], "example headers")
W[(R, 24)] = (PH, [], "example subprotocols")
D[(R, 25, "Connect")] = ("Accurate", ["pypost/ui/presenters/websocket_presenter.py:436"], "")
for c in ("DISCONNECTED", "CONNECTING"):
    D[(R, 27, c)] = BADGE
for c in ("CONNECTED", "CLOSING", "RECONNECTING"):
    D[(R, 28, c)] = BADGE
D[(R, 37, "Text (UTF-8)")] = ("Accurate", ["pypost/ui/widgets/websocket/composer.py:99"], "label 'Text'")
D[(R, 40, "Binary")] = ("Inaccurate", ["pypost/ui/widgets/websocket/composer.py:101", "pypost/ui/widgets/websocket/composer.py:102"],
                        "no 'Binary' format; formats Hex and Base64")
D[(R, 40, "0xDE 0xAD 0xBE 0xEF")] = (PH, [], "")
D[(R, 44, "Send")] = ("Accurate", ["pypost/ui/widgets/websocket/composer.py:161"], "button 'Send Message'")
D[(R, 45, "OUT")] = ("Inaccurate", [f"{SV}:251"], "outbound glyph is '->'", "C-7")
D[(R, 55, "Stop")] = ("Accurate", ["pypost/ui/widgets/websocket/composer.py:138"], "")
D[(R, 63, "All")] = ("Accurate", [f"{SV}:661"], "'Dir: All'", "C-7")
D[(R, 63, "Inbound (IN)")] = ("Inaccurate", [f"{SV}:662"], "label 'Inbound (<-)'", "C-7")
D[(R, 63, "Outbound (OUT)")] = ("Inaccurate", [f"{SV}:663"], "label 'Outbound (->)'", "C-7")
for c in ("Text", "Binary", "Ping", "Pong", "Close", "Error"):
    D[(R, 64, c)] = ("Inaccurate", [f"{SV}:668", f"{SV}:669", f"{SV}:670"], "kind filter: Kind: All, Messages, Lifecycle (+ Heartbeats checkbox)", "C-7")
D[(R, 74, "Set Variable")] = ("Inaccurate", [f"{SV}:405"], "button 'Set as variable...'")
D[(R, 73, "Copy")] = ("Accurate", [f"{SV}:400"], "")
D[(R, 75, "Follow Tail")] = ("Inaccurate", [f"{SV}:678", f"{SV}:746"], "no toggle; Pause/Resume button and '↓ New messages' badge")
D[(R, 80, "Export Stream")] = ("Inaccurate", [f"{SV}:690"], "button 'Export'")
D[(R, 82, "JSON")] = ("Accurate", [f"{SV}:692", f"{SV}:955"], "JSON transcript")
D[(R, 83, "NDJSON")] = ("Inaccurate", [f"{SV}:955", f"{SV}:956"], "JSON and plain text only")
D[(R, 84, "CSV")] = ("Inaccurate", [f"{SV}:955", f"{SV}:956"], "JSON and plain text only")
D[(R, 91, "ws_max_stream_buffer_bytes")] = ("Inaccurate", [f"{SET}:164", f"{SET}:165"], "no such field; ws_max_stream_entries / ws_session_memory_budget_bytes", "C-3")
D[(R, 91, "10 MB")] = ("Inaccurate", [f"{SET}:165"], "budget 67_108_864 bytes (64 MiB)")
for c, true in [("ws_reconnect_max_attempts", "ws_default_reconnect.max_attempts"), ("ws_reconnect_backoff_base_sec", "initial_delay_seconds"),
                ("ws_reconnect_backoff_max_sec", "max_delay_seconds"), ("ws_heartbeat_interval_sec", "ws_default_heartbeat.interval_seconds"),
                ("ws_heartbeat_timeout_sec", "ws_default_heartbeat.timeout_seconds")]:
    ln = {"ws_reconnect_max_attempts": 100, "ws_reconnect_backoff_base_sec": 101, "ws_reconnect_backoff_max_sec": 101,
          "ws_heartbeat_interval_sec": 102, "ws_heartbeat_timeout_sec": 103}[c]
    D[(R, ln, c)] = ("Inaccurate", [f"{SET}:166", f"{SET}:167", f"{WS}:20"], f"no such key; {true}")
D[(R, 109, "{{ variable_name }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "", "C-9")
D[(R, 120, "max_duration_sec")] = ("Inaccurate", [f"{WS}:75"], "field mcp_probe_max_duration_ms")
D[(R, 120, "30s")] = ("Inaccurate", [f"{SET}:171"], "default ws_mcp_probe_max_duration_ms=10_000 (10 s)")
D[(R, 121, "max_messages")] = ("Inaccurate", [f"{WS}:74"], "field mcp_probe_max_messages")
D[(R, 122, "stop_when")] = ("Accurate", ["pypost/core/websocket_probe.py:48"], "", "C-3")
D[(R, 127, "permessage-deflate")] = ("U-EXT", [], "Qt WebSocket engine capability", "C-9")
D[(R, 138, "ws_*")] = ("Accurate", [f"{SET}:164"], "ws_* settings exist", "C-3")
ADD += [
    (R, 15, "C-9", "draft tab titled New WebSocket with empty URL", "Accurate", ["pypost/ui/presenters/tabs_presenter_draft.py:153"], ""),
    (R, 29, "C-9", "handshake fields locked while connected", "Accurate", ["pypost/ui/widgets/websocket/connection_editor.py:62"], "set_read_only"),
    (R, 39, "C-9", "JSON auto-format Ctrl+Shift+F", "Accurate", ["pypost/ui/main_window_protocol_hotkeys.py:50"], ""),
    (R, 51, "C-7", "presets: create, duplicate, load, send", "Accurate",
     ["pypost/ui/widgets/websocket/presets_panel.py:129", "pypost/ui/widgets/websocket/presets_panel.py:134",
      "pypost/ui/widgets/websocket/presets_panel.py:180", "pypost/ui/widgets/websocket/presets_panel.py:185"], ""),
    (R, 54, "C-9", "per-step delay in milliseconds", "Accurate", [f"{WS}:45"], ""),
    (R, 54, "C-9", "optional sequence stop conditions", "Inaccurate", [f"{WS}:41", f"{WS}:48"], "steps hold preset/payload/format/delay only"),
    (R, 71, "C-7", "word wrap toggle and hex dump", "Accurate", [f"{SV}:410", f"{SV}:415"], ""),
    (R, 76, "C-7", "Clear button", "Accurate", [f"{SV}:685"], ""),
    (R, 92, "C-9", "drop counter notice shown", "Accurate", [f"{SV}:639"], ""),
    (R, 94, "C-6", "ws_max_concurrent_sessions default 10", "Inaccurate", [f"{SET}:172"], "default 8"),
    (R, 94, "C-9", "connecting beyond limit shows a disconnect advice", "Accurate", ["pypost/ui/presenters/websocket_presenter.py:212"], ""),
    (R, 104, "C-9", "heartbeat timeout drops the connection", "Accurate", ["pypost/core/qt/websocket_session.py:492"], "heartbeat_timeout close"),
    (R, 112, "C-9", "hidden variables masked in inspector and export", "Accurate", [f"{SV}:692"], "'Export masked stream transcript'"),
    (R, 121, "C-6", "max_messages default 100", "Inaccurate", [f"{SET}:170"], "default 10"),
    (R, 122, "C-9", "stop_when is a regex pattern", "Inaccurate", ["pypost/core/websocket_probe.py:95"], "substring match"),
    (R, 123, "C-9", "agents receive bounded JSON transcript", "Accurate", ["pypost/core/websocket_mcp_tools.py:285"], "by code reading"),
    (R, 130, "C-9", "rejected handshake reports status and socket error only", "U-EXT", [], "Qt QWebSocket behaviour"),
]

# ---- doc/user/mcp-client.md (73 lines, read in full)
R = "doc/user/mcp-client.md"
CB = "pypost/ui/widgets/mcp_client/connection_bar.py"
MCP_P = "pypost/ui/presenters/mcp_client_presenter.py"
for c, ln in [("exposes", 6), ("Outbound", 13), ("Inbound", 14), ("New blank tab:", 21), (", then choose", 21)]:
    D[(R, ln, c)] = (NC, [], "emphasis / scanner artefact")
D[(R, 32, "http://127.0.0.1:1080/mcp")] = (PH, [], "example remote URL")
D[(R, 33, "{{ variable }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "", "C-9")
D[(R, 34, "Authorization: Bearer {{ token }}")] = (PH, [], "example header")
for ln in (36, 39):
    D[(R, ln, "list_tools")] = ("Accurate", [f"{MCP_P}:161", f"{MCP_P}:307"], "", "C-5")
D[(R, 36, "Connect")] = ("Accurate", [f"{CB}:47"], "")
D[(R, 39, "Refresh")] = ("Accurate", [f"{CB}:55"], "")
D[(R, 39, "Disconnect")] = ("Accurate", [f"{CB}:51"], "")
for c, ln in [("DISCONNECTED", 42), ("CONNECTING", 42), ("CONNECTED", 43)]:
    D[(R, ln, c)] = ("Accurate", [f"{CB}:26", f"{CB}:28"], "state shown in title case", "C-7")
W[(R, 58)] = (PH, [], "example placeholders")
D[(R, 63, 'method: "MCP"')] = ("Accurate", ["pypost/models/models.py:175"], "legacy method value", "C-3")
ADD += [
    (R, 22, "C-9", "draft tab titled New MCP Client", "Accurate", ["pypost/ui/presenters/tabs_presenter.py:353"], ""),
    (R, 24, "C-9", "closing last tab shows picker", "Accurate", ["pypost/ui/presenters/tabs_presenter_close.py:69"], ""),
    (R, 26, "C-9", "saved MCP Client profiles not yet persisted in Collections", "Inaccurate",
     ["pypost/ui/mcp_client_save_orchestrator.py:154", "pypost/ui/presenters/collection_tree_actions.py:149"],
     "save/open shipped in 01a84600 (PYPOST-1172, 2026-08-27)"),
    (R, 37, "C-9", "tool browser shows name and description", "Accurate", ["pypost/ui/widgets/mcp_client/mcp_client_tab.py:105"], ""),
    (R, 48, "C-7", "raw JSON mode for arguments", "Accurate", ["pypost/ui/widgets/mcp_client/tool_invoke_form.py:64"], "'Use JSON'"),
    (R, 50, "C-9", "result pane shows output, errors and elapsed time", "Accurate", ["pypost/ui/widgets/mcp_client/mcp_result_view.py:37"], ""),
    (R, 53, "C-9", "failed invoke keeps session and tool list", "U-RUNTIME", [], "needs a live remote server; searched mcp_client_presenter.py"),
]

# ---- doc/user/collections.md (180 lines, read in full)
R = "doc/user/collections.md"
CTA = "pypost/ui/presenters/collection_tree_actions.py"
CI = "pypost/core/collection_import.py"
CE = "pypost/core/collection_export.py"
for c, ln in [("Collection Downgrade Caveat:", 18), ("HTTP requests", 30), ("WebSocket profiles", 31),
              ("Overwrite replaces a collection's requests wholesale", 94), ("Import a collection", 124)]:
    D[(R, ln, c)] = (NC, [], "bold lead-in / cross-reference")
for ln in (9, 32):
    D[(R, ln, "Save")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:120"], "")
D[(R, 9, "Connect")] = ("Accurate", ["pypost/ui/presenters/websocket_presenter.py:436"], "")
for ln in (47, 125):
    D[(R, ln, "collections/<id>.json")] = ("Accurate", ["pypost/core/storage.py:60"], "per-collection file under collections/ (by code reading)")
for ln in range(52, 69):
    W[(R, ln)] = ("Accurate", ["pypost/models/models.py:101", "pypost/models/models.py:148", "pypost/models/websocket.py:54"],
                  "example element maps to a RequestData / Collection / WebSocketConnection field", "C-3")
D[(R, 74, "name")] = ("Accurate", ["pypost/models/models.py:147"], "Collection.name required (by code reading)")
D[(R, 75, "url")] = ("Accurate", ["pypost/models/models.py:102"], "RequestData.url")
D[(R, 75, "headers")] = ("Accurate", ["pypost/models/models.py:103"], "RequestData.headers")
D[(R, 77, "id")] = ("Accurate", [f"{CI}:223", f"{CI}:258"], "id reassigned when missing/taken")
D[(R, 100, "name")] = ("Accurate", ["pypost/models/models.py:147"], "")
D[(R, 131, "url")] = ("Accurate", ["pypost/models/models.py:102"], "")
D[(R, 131, "headers")] = ("Accurate", ["pypost/models/models.py:103"], "")
for c in ("Overwrite", "Keep Both", "Skip", "Apply to all remaining conflicts"):
    for ln in (80, 81, 82, 96):
        if (R, ln, c) in D:
            continue
        D[(R, ln, c)] = ("Accurate", ["pypost/core/environment_messages.py:28", "pypost/ui/collection_item_dialogs.py:45"],
                         "shared conflict prompt labels")
D[(R, 81, "Copy of <name>")] = ("Accurate", ["pypost/core/import_conflicts.py:22", "pypost/core/environment_messages.py:60"], "", "C-9")
D[(R, 102, "Expose as MCP tool")] = ("Accurate", ["pypost/ui/widgets/request_editor.py:132", "pypost/ui/widgets/websocket/connection_editor.py:145"],
                                     "label/tooltip 'Expose as MCP Tool' (case differs)")
D[(R, 105, "{{host}}")] = ("Accurate", ["pypost/core/template_service.py:7"], "imported verbatim", "C-9")
D[(R, 109, "collections/*.json")] = ("Accurate", ["pypost/core/storage.py:60"], "")
D[(R, 143, "collections.json")] = ("Accurate", ["pypost/core/collection_messages.py:19"], "")
D[(R, 148, "[]")] = ("Accurate", [f"{CE}:97"], "build_all_export_payload returns a list", "C-9")
D[(R, 159, "Rename")] = ("Accurate", [f"{CTA}:123"], "")
D[(R, 160, "Delete")] = ("Accurate", [f"{CTA}:124"], "")
D[(R, 169, "Jira Cloud MCP")] = ("Accurate", ["examples/collections/jira_mcp.json:3"], "collection name", "C-3")
D[(R, 171, "examples/collections/mcp.json")] = ("Accurate", ["git ls-files examples/collections/mcp.json"], "", "C-2")
D[(R, 179, "list_tools")] = ("Accurate", ["pypost/core/mcp_server_impl.py:135", "pypost/core/mcp_tool_contract.py:124"], "tool names from request names")
ADD += [
    (R, 10, "C-9", "save dialog picks existing or new collection", "Accurate", ["pypost/ui/request_save_orchestrator.py:192"], ""),
    (R, 15, "C-3", "optional overwrite confirmation setting", "Accurate", [f"{SET}:138"], "confirm_overwrite_request"),
    (R, 27, "C-9", "left-click on WebSocket profile reuses one tab per id", "Accurate", [f"{CTA}:136"], "by code reading"),
    (R, 35, "C-3", "expand/collapse state remembered", "Accurate", [f"{SET}:137", "pypost/ui/presenters/collections_presenter.py:108"], ""),
    (R, 44, "C-9", "import accepts one object or a list", "Accurate", [f"{CI}:258"], "by code reading"),
    (R, 84, "C-9", "summary dialog with counts", "Accurate", ["pypost/core/collection_messages.py:70"], "by code reading"),
    (R, 90, "C-9", "import prepare runs off the GUI thread; button disabled", "Accurate", ["pypost/core/collection_messages.py:36"], ""),
    (R, 102, "C-9", "imported MCP tools available without restart", "Accurate", ["pypost/core/mcp_server_registry.py:582"], "refresh_collection"),
    (R, 110, "C-9", "no Postman/Insomnia/OpenAPI import", "Accurate", [f"{CI}:258"], "only PyPost JSON shape parsed"),
    (R, 120, "C-9", "default export filename from collection name", "Accurate", [f"{CE}:73"], ""),
    (R, 130, "C-9", "export with nothing selected asks to select", "Accurate", ["pypost/core/collection_messages.py:22"], ""),
    (R, 162, "C-9", "deleting a collection removes its requests", "Accurate", [f"{CTA}:344"], "by code reading"),
]

# ---- doc/user/environments.md (159 lines, read in full)
R = "doc/user/environments.md"
EM = "pypost/core/environment_messages.py"
W[(R, 4)] = (PH, [], "example environment names")
D[(R, 12, "Enable MCP Server")] = ("Inaccurate", [f"{EM}:51"], "label is 'Enable MCP (Model Context Protocol)'")
for ln in (30, 82, 95, 123):
    D[(R, ln, "environments.json")] = ("Accurate", ["pypost/core/storage.py:62"], "")
for ln in range(36, 40):
    W[(R, ln)] = ("Accurate", ["pypost/models/models.py:160", "pypost/models/models.py:161", "pypost/models/models.py:162",
                               "pypost/models/models.py:164"], "Environment field", "C-3")
D[(R, 44, "name")] = ("Inaccurate", ["pypost/models/models.py:160", "pypost/core/environment_variables_adapter.py:153"],
                      "not required: Environment.name defaults to 'New Environment'")
D[(R, 44, "variables")] = ("Inaccurate", ["pypost/models/models.py:161", "pypost/core/environment_variables_adapter.py:153"],
                           "not required: raw_env.get('variables', {})")
D[(R, 45, "id")] = ("Accurate", ["pypost/models/models.py:159"], "default_factory uuid4")
D[(R, 49, "Copy of <name>")] = ("Accurate", ["pypost/core/import_conflicts.py:22", f"{EM}:60"], "", "C-9")
for c, ln in [("export", 66), ("includes Hidden variable values in the export file", 88), ("off", 92), ("this", 96),
              ("currently selected", 104), ("Cross-variable references", 150), ("Built-in functions", 152),
              ("Automatic evaluation", 154), ("Cycle safety", 156)]:
    D[(R, ln, c)] = (NC, [], "emphasis / bullet lead-in")
D[(R, 94, "on")] = (NC, [], "emphasis")
D[(R, 103, "{{ variable }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "", "C-9")
D[(R, 114, "********")] = ("Accurate", ["pypost/core/constants.py:4"], "HIDDEN_MASK", "C-9")
D[(R, 136, "email:api_token")] = (PH, [], "")
D[(R, 142, "host")] = (PH, [], "example variable")
W[(R, 142)] = (PH, [], "")
W[(R, 143)] = (PH, [], "")
D[(R, 148, "{{ env(API_KEY) }}")] = ("Accurate", ["pypost/core/function_registry.py:61"], "env in default catalog", "C-9")
D[(R, 148, "{{ host }}:{{ port }}")] = (PH, [], "")
D[(R, 151, "base_url")] = (PH, [], "")
D[(R, 151, "http://{{ host }}:{{ port }}")] = (PH, [], "")
for c, at in [("env(...)", 62), ("urlencode(...)", 58), ("md5(...)", 59), ("base64(...)", 60)]:
    D[(R, 152 if c != "base64(...)" else 153, c)] = ("Accurate", [f"pypost/core/function_registry.py:{at}"], "", "C-9")
W[(R, 156)] = ("Accurate", ["pypost/core/environment_variable_resolver.py:81", "pypost/core/environment_variable_resolver.py:36"],
               "cycle detection and max depth", "C-9")
ADD += [
    (R, 9, "C-7", "add environment with +", "Accurate", [f"{EM}:16"], "button 'Add…' (label not '+')"),
    (R, 17, "C-7", "rename via F2/context menu, copy, delete", "Accurate",
     ["pypost/ui/widgets/environments/environment_list_widget.py:115", "pypost/ui/widgets/environments/environment_list_widget.py:197", f"{EM}:35"], ""),
    (R, 45, "C-3", "hidden_keys and enable_mcp default none/off", "Accurate", ["pypost/models/models.py:162", "pypost/models/models.py:164"], ""),
    (R, 52, "C-9", "import summary dialog", "Accurate", ["pypost/core/environment_import.py:46"], "by code reading"),
    (R, 60, "C-9", "foreign-key encrypted entry fails per record, rest imports", "Accurate", ["pypost/core/storage.py:290", "pypost/core/environment_import.py:62"], ""),
    (R, 73, "C-7", "export Selected Environment / All Environments", "Accurate", [f"{EM}:25", f"{EM}:26"], ""),
    (R, 75, "C-9", "confirm when export includes Hidden", "Accurate", ["pypost/core/environment_export.py:72"], ""),
    (R, 107, "C-9", "top-bar selection does not retarget endpoints", "Accurate", [f"{SET}:76"], ""),
    (R, 115, "C-9", "real hidden values used on send and MCP", "Accurate", ["pypost/core/mcp_secrets_policy.py:142"], "execution_environment_variables"),
    (R, 116, "C-9", "hidden-derived values masked in history", "Accurate", ["pypost/core/request_service.py:257"], ""),
    (R, 118, "C-7", "variable row context menu delete", "Accurate", ["pypost/ui/widgets/environments/environment_variables_widget.py:23"], ""),
    (R, 123, "C-9", "only Hidden variables encrypted at rest", "Accurate", ["pypost/core/environment_variables_adapter.py:125"], "by code reading"),
    (R, 126, "C-3", "key sources env var, OS keyring, secret store", "Accurate",
     ["pypost/ui/widgets/settings/encryption_config_section.py:72", "pypost/ui/widgets/settings/encryption_config_section.py:76",
      "pypost/ui/widgets/settings/encryption_config_section.py:80"], ""),
    (R, 154, "C-9", "expressions evaluated before send, cURL and hover", "Accurate",
     ["pypost/core/template_service.py:63", "pypost/core/curl_generator.py:26", "pypost/ui/widgets/mixins.py:148"], ""),
]

# ---- doc/user/templating.md (50 lines, read in full)
R = "doc/user/templating.md"
FR = "pypost/core/function_registry.py"
D[(R, 4, "{{ name }}")] = ("Accurate", ["pypost/core/template_service.py:7"], "jinja2 Environment", "C-9")
for ln in (8, 14):
    W[(R, ln)] = (PH, [], "example variable/value")
D[(R, 11, "{{ host }}/users")] = (PH, [], "")
D[(R, 17, "{{ ... }}")] = ("Accurate", ["pypost/ui/widgets/mixins.py:148"], "hover preview", "C-9")
D[(R, 18, "********")] = ("Accurate", ["pypost/core/constants.py:4"], "", "C-9")
for c, at in [("urlencode", 58), ("md5", 59), ("base64", 60)]:
    ln = {"urlencode": 27, "md5": 28, "base64": 29}[c]
    D[(R, ln, c)] = ("Accurate", [f"{FR}:{at}"], "", "C-3")
    W[(R, ln)] = ("Accurate", [f"{FR}:{at}"], "example call of a catalog function", "C-9")
D[(R, 34, "{{ md5(urlencode(db)) }}")] = ("Accurate", [f"{FR}:58", f"{FR}:59"], "nested calls", "C-9")
D[(R, 43, "original")] = (NC, [], "emphasis")
D[(R, 48, "{{ mcp.request.param_name }}")] = ("Accurate", ["pypost/core/mcp_secrets_policy.py:16"], "_MCP_REQUEST_VAR_PATTERN", "C-9")
D[(R, 48, "not")] = (NC, [], "emphasis")
ADD += [
    (R, 3, "C-9", "substitution in URL, headers, params, body", "Accurate", ["pypost/core/mcp_secrets_policy.py:19"], "_iter_request_template_fields (url, body, headers, params)"),
    (R, 14, "C-9", "cURL copy resolves placeholders", "Accurate", ["pypost/core/curl_generator.py:26"], ""),
    (R, 22, "C-3", "only urlencode, md5, base64 are permitted", "Inaccurate", [f"{FR}:57", f"{FR}:66"],
     "catalog also has to_int, env, to_adf, to_json_string, to_json"),
    (R, 38, "C-9", "unknown function names rejected", "Accurate", [f"{FR}:85"], "is_allowed"),
    (R, 42, "C-9", "invalid/unresolved expression falls back to original text", "Accurate",
     ["pypost/core/template_service_render.py:107", "pypost/core/template_service_render.py:120"],
     "fallback_content_after_render_exception; strict to_int failures on the http path block instead (template_service_render.py:115)"),
    (R, 49, "C-9", "mcp.request params become agent inputs", "Accurate", ["pypost/core/mcp_secrets_policy.py:30"], ""),
]

# ---- doc/user/scripts.md (61 lines, read in full)
R = "doc/user/scripts.md"
SE = "pypost/core/script_executor.py"
RD = "pypost/models/response.py"
D[(R, 3, "after")] = (NC, [], "emphasis")
for c, at in [("response", 85), ("request", 85)]:
    for ln in (10, 11, 14):
        D[(R, ln, c)] = ("Accurate", [f"{SE}:85"], "script global", "C-9")
for ln, c, at in [(10, "json", 15), (10, "text", 20), (10, "body", 12), (10, "status_code", 10), (14, ".json()", 15),
                  (14, ".text", 20), (14, ".body", 12), (14, ".status_code", 10), (14, ".headers", 11),
                  (15, ".elapsed_time", 13), (15, ".size", 14)]:
    D[(R, ln, c)] = ("Accurate", [f"{RD}:{at}"], "ResponseData member", "C-9")
for ln in (12, 17):
    D[(R, ln, "pypost")] = ("Accurate", [f"{SE}:85"], "script global 'pypost'", "C-9")
D[(R, 19, "pypost.env.set(key, value)")] = ("Accurate", [f"{SE}:23", f"{SE}:27"], "", "C-9")
D[(R, 21, "pypost.env.get(key, default=None)")] = ("Accurate", [f"{SE}:32"], "", "C-9")
D[(R, 22, "pypost.log(message)")] = ("Accurate", [f"{SE}:36"], "", "C-9")
D[(R, 24, "print(...)")] = ("Accurate", [f"{SE}:99"], "stdout captured", "C-9")
D[(R, 24, "[STDOUT] …")] = ("Accurate", [f"{SE}:99"], "", "C-9")
W[(R, 29)] = ("Accurate", [f"{RD}:15"], "example uses response.json()", "C-9")
W[(R, 30)] = ("Accurate", [f"{SE}:27"], "example uses pypost.env.set", "C-9")
W[(R, 36)] = (PH, [], "example header")
D[(R, 39, "auth_token")] = (PH, [], "")
D[(R, 40, "********")] = ("Accurate", ["pypost/core/constants.py:4"], "", "C-9")
W[(R, 45)] = ("Accurate", [f"{RD}:10"], "", "C-9")
W[(R, 46)] = ("Accurate", [f"{SE}:36"], "", "C-9")
D[(R, 49, "logs")] = ("Accurate", ["pypost/core/mcp_server_impl.py:91"], "", "C-5")
ADD += [
    (R, 20, "C-9", "pypost.env.set persists to the active environment", "Accurate", [f"{SE}:42", "pypost/core/request_service.py:424"],
     "updated variables returned when modified (by code reading)"),
    (R, 40, "C-9", "script-created keys are not Hidden", "Accurate", ["pypost/models/models.py:162"], "hidden_keys unchanged by set()"),
    (R, 54, "C-9", "script exception recorded as script error", "Accurate", ["pypost/core/request_service.py:424", "pypost/models/errors.py:13"], ""),
]

# ---- doc/user/history-and-curl.md (49 lines, read in full)
R = "doc/user/history-and-curl.md"
HP = "pypost/ui/widgets/history_panel.py"
HM = "pypost/core/history_manager.py"
D[(R, 15, "Delete")] = ("Accurate", [f"{HP}:287"], "")
D[(R, 17, "Cmd/Ctrl+C")] = ("Accurate", [f"{HP}:144"], "QKeySequence.Copy", "C-7")
D[(R, 19, "resolved")] = (NC, [], "emphasis")
D[(R, 19, "hidden")] = (NC, [], "emphasis")
D[(R, 22, "history.json")] = ("Accurate", [f"{HM}:67"], "")
D[(R, 33, "active")] = (NC, [], "emphasis")
D[(R, 11, "Method")] = ("Accurate", [f"{HP}:170"], "")
D[(R, 11, "Status")] = ("Accurate", [f"{HP}:172"], "")
D[(R, 11, "Time")] = ("Accurate", [f"{HP}:173"], "")
ADD += [
    (R, 5, "C-9", "history newest first", "Accurate", [f"{HM}:100", f"{HM}:116"], ""),
    (R, 16, "C-9", "Clear All requires confirmation", "Accurate", [f"{HP}:267"], ""),
    (R, 20, "C-9", "hidden-derived values redacted before storage", "Accurate", ["pypost/core/request_service.py:257"], ""),
    (R, 24, "C-6", "history capped at hundreds of entries", "Accurate", [f"{HM}:26"], "DEFAULT_MAX_ENTRIES = 500"),
    (R, 33, "C-9", "cURL merges Params into URL query", "Accurate", ["pypost/core/curl_generator.py:34"], ""),
    (R, 34, "C-9", "cURL uses JSON wire form for YAML-as-JSON", "Accurate", ["pypost/core/curl_generator.py:88"], ""),
]

# ---- doc/user/mcp-tools.md (136 lines, read in full)
R = "doc/user/mcp-tools.md"
IMPL = "pypost/core/mcp_server_impl.py"
for c, ln in [("inbound", 3), ("local AI agent", 4), ("Inbound", 12), ("Outbound", 13), ("inbound", 17), ("MCP tools", 23),
              ("not", 49), ("JSON envelope", 98)]:
    D[(R, ln, c)] = (NC, [], "emphasis / table lead-in")
D[(R, 44, "{{ mcp.request.user_id }}")] = ("Accurate", ["pypost/core/mcp_secrets_policy.py:16"], "", "C-9")
D[(R, 48, "{{ host }}")] = (PH, [], "")
D[(R, 48, "{{ token }}")] = (PH, [], "")
D[(R, 68, "http://127.0.0.1:1080/mcp")] = ("Accurate", [f"{SET}:139", f"{SET}:140", "pypost/core/mcp_transport_routes.py:8"], "", "C-5")
D[(R, 71, "127.0.0.1")] = ("Accurate", [f"{SET}:140"], "")
D[(R, 71, "0.0.0.0")] = ("U-RUNTIME", [], "network exposure needs a running bind")
D[(R, 76, ".cursor/mcp.json")] = (EXT, [], "Cursor configuration")
for ln in (80, 81):
    W[(R, ln)] = (EXT, [], "client configuration schema")
W[(R, 82)] = ("Accurate", [f"{SET}:139", "pypost/core/mcp_transport_routes.py:8"], "url element")
D[(R, 88, "/mcp")] = ("Accurate", ["pypost/core/mcp_transport_routes.py:8"], "")
D[(R, 88, "/sse/")] = ("Accurate", ["pypost/core/mcp_transport_routes.py:9"], "")
D[(R, 98, "call_tool")] = ("Accurate", [f"{IMPL}:150"], "", "C-5")
D[(R, 98, "status")] = ("Accurate", [f"{IMPL}:86"], "", "C-5")
D[(R, 99, "error")] = ("Accurate", [f"{IMPL}:87"], "", "C-5")
D[(R, 99, "body")] = ("Accurate", [f"{IMPL}:88"], "", "C-5")
D[(R, 99, "logs")] = ("Accurate", [f"{IMPL}:91"], "", "C-5")
D[(R, 109, "max_duration_sec")] = ("Inaccurate", ["pypost/models/websocket.py:75"], "field mcp_probe_max_duration_ms")
D[(R, 109, "30s")] = ("Inaccurate", [f"{SET}:171"], "default 10_000 ms")
D[(R, 110, "max_messages")] = ("Inaccurate", ["pypost/models/websocket.py:74"], "field mcp_probe_max_messages")
D[(R, 111, "stop_when")] = ("Accurate", ["pypost/core/websocket_probe.py:48"], "")
D[(R, 132, "Enable MCP")] = ("Accurate", ["pypost/core/environment_messages.py:51"], "prefix of 'Enable MCP (Model Context Protocol)'")
ADD += [
    (R, 47, "C-9", "parameters table syncs from mcp.request placeholders", "Accurate", ["pypost/core/mcp_secrets_policy.py:30"], ""),
    (R, 49, "C-9", "env variables not agent-visible", "Accurate", ["pypost/core/mcp_secrets_policy.py:62", "pypost/core/mcp_secrets_policy.py:70"], ""),
    (R, 110, "C-6", "max_messages default 100", "Inaccurate", [f"{SET}:170"], "default 10"),
    (R, 111, "C-9", "stop_when is a regex", "Inaccurate", ["pypost/core/websocket_probe.py:95"], "substring match"),
    (R, 113, "C-9", "probe runs initial message sequences if configured", "Inaccurate", ["pypost/core/websocket_mcp_tools.py:207",
     "pypost/core/websocket_mcp_tools.py:211"], "single initial preset payload, not sequences"),
    (R, 115, "C-9", "hidden secrets masked in transcript", "Accurate", ["pypost/core/websocket_mcp_tools.py:179"], ""),
    (R, 121, "C-7", "MCP Servers dialog: add, edit, start, stop, tools, activity", "Accurate",
     ["pypost/ui/dialogs/mcp_servers_dialog.py:138", "pypost/ui/dialogs/mcp_servers_dialog.py:142", "pypost/ui/dialogs/mcp_servers_dialog.py:148"], ""),
    (R, 129, "C-9", "hidden env vars used at execution, not in schemas", "Accurate", ["pypost/core/mcp_secrets_policy.py:62", "pypost/core/mcp_secrets_policy.py:142"], ""),
]

# ---- doc/user/settings.md (99 lines, read in full)
R = "doc/user/settings.md"
ST = "pypost/ui/widgets/settings"
WSM = f"{SET}:164"
D[(R, 7, "12")] = ("Accurate", [f"{SET}:129"], "font size default")
D[(R, 8, "2")] = ("Accurate", [f"{SET}:130"], "indent default")
D[(R, 13, "60")] = ("Accurate", [f"{SET}:132"], "timeout default")
D[(R, 13, "Timeout")] = ("Accurate", [f"{ST}/request_section.py:23"], "label 'Request Timeout (seconds):'")
D[(R, 14, "Confirm before overwrite")] = ("Accurate", [f"{ST}/request_section.py:26"], "label 'Confirm before overwriting requests:'")
D[(R, 32, "10")] = ("Inaccurate", [f"{SET}:172"], "ws_max_concurrent_sessions default 8")
D[(R, 33, "ws_max_stream_buffer_bytes")] = ("Inaccurate", [f"{SET}:164", f"{SET}:165"], "no such field; ws_max_stream_entries / ws_session_memory_budget_bytes", "C-3")
D[(R, 33, "10485760")] = ("Inaccurate", [f"{SET}:165"], "budget 67_108_864")
D[(R, 33, "10 MB")] = (DUP, [], "same value as 10485760 on this row")
for ln, key, true, dv, dverdict, dnote in [
        (34, "ws_heartbeat_interval_sec", "ws_default_heartbeat.interval_seconds", "30.0", "Accurate", "interval_seconds=30 (websocket.py:22)"),
        (35, "ws_heartbeat_timeout_sec", "ws_default_heartbeat.timeout_seconds", "10.0", "Accurate", "timeout_seconds=10 (websocket.py:23)"),
        (36, "ws_reconnect_max_attempts", "ws_default_reconnect.max_attempts", "5", "Accurate", "max_attempts=5 (websocket.py:28)"),
        (37, "ws_reconnect_backoff_base_sec", "ws_default_reconnect.initial_delay_seconds", "1.0", "Accurate", "initial_delay_seconds=1.0 (websocket.py:29)"),
        (38, "ws_reconnect_backoff_max_sec", "ws_default_reconnect.max_delay_seconds", "60.0", "Inaccurate", "max_delay_seconds=30.0 (websocket.py:31)"),
        (39, "ws_mcp_probe_max_duration_sec", "ws_mcp_probe_max_duration_ms", "30.0", "Inaccurate", "10_000 ms (settings.py:171)")]:
    D[(R, ln, key)] = ("Inaccurate", [f"{SET}:166", f"{SET}:167", f"{SET}:171"], f"no such key; {true}")
    loc = dnote.split("(")[1].rstrip(")")
    loc = loc if loc.startswith("settings") else "websocket.py:" + loc.split(":")[1]
    D[(R, ln, dv)] = (dverdict, [("pypost/models/" + loc)], dnote)
D[(R, 40, "100")] = ("Inaccurate", [f"{SET}:170"], "ws_mcp_probe_max_messages default 10")
D[(R, 46, "127.0.0.1")] = ("Accurate", [f"{SET}:140"], "")
D[(R, 46, "1080")] = ("Accurate", [f"{SET}:139"], "", "C-5")
D[(R, 47, "127.0.0.1")] = ("Accurate", [f"{SET}:153"], "")
D[(R, 47, "9080")] = ("Accurate", [f"{SET}:152"], "", "C-5")
D[(R, 54, "127.0.0.1")] = ("Accurate", [f"{SET}:140"], "")
D[(R, 54, "0.0.0.0")] = ("U-RUNTIME", [], "network exposure needs a running bind")
D[(R, 57, "http://<endpoint-host>:<endpoint-port>/mcp")] = ("Accurate", ["pypost/core/mcp_transport_routes.py:8"], "")
D[(R, 59, "http://127.0.0.1:9080/metrics")] = ("Accurate", [f"{SET}:152", f"{SET}:153", MS], "")
D[(R, 65, "environments.json")] = ("Accurate", ["pypost/core/storage.py:62"], "")
for c, ln in [("Encryption Mode:", 69), ("Key Source:", 71), ("Verify Key:", 81), ("Encrypt Plaintext:", 83),
              ("Re-encrypt (Key Rotation):", 85), ("Export Warning:", 87), ("Key Identifier (KID):", 75)]:
    D[(R, ln, c)] = (DUP, [], "bold lead-in graded as the UI-label claim (ADD)")
D[(R, 72, "Environment Variable")] = ("Accurate", [f"{ST}/encryption_config_section.py:72"], "", "C-7")
D[(R, 72, "PYPOST_ENCRYPTION_KEY")] = ("Inaccurate", ["pypost/core/key_sources/env.py:26", f"{ST}/encryption_config_section.py:72"],
                                       "variable is PYPOST_ENV_ENCRYPTION_KEY", "C-3")
D[(R, 73, "OS Keyring")] = ("Accurate", [f"{ST}/encryption_config_section.py:76"], "", "C-7")
D[(R, 74, "Secret Store File")] = ("Inaccurate", [f"{ST}/encryption_config_section.py:80"],
                                   "secret store spec via PYPOST_ENV_ENCRYPTION_SECRETS_FILE, not an explicit key file path", "C-7")
D[(R, 79, "Settings → Encryption")] = ("Accurate", ["pypost/ui/dialogs/settings_dialog.py:63"], "Encryption tab")
D[(R, 95, "Sensitive data masking")] = (NC, [], "bullet lead-in; behaviour graded as C-9 (ADD)")
ADD += [
    (R, 3, "C-9", "changes apply after saving the dialog", "Accurate", ["pypost/ui/main_window.py:407"], "applied in settings-changed handler"),
    (R, 9, "C-3", "theme system/light/dark", "Accurate", [f"{SET}:10"], "ThemeSetting"),
    (R, 18, "C-7", "retry delay, backoff, retryable status codes", "Accurate",
     [f"{ST}/retry_policy_section.py:50", f"{ST}/retry_policy_section.py:51", f"{ST}/retry_policy_section.py:52"], ""),
    (R, 22, "C-9", "alert log default under data directory", "Accurate", [f"{ST}/security_alert_section.py:21"], ""),
    (R, 24, "C-9", "webhook auth header uses password echo, not re-displayed", "Accurate", [f"{ST}/security_alert_section.py:65"], ""),
    (R, 32, "C-3", "ws_max_concurrent_sessions key", "Accurate", [f"{SET}:172"], ""),
    (R, 50, "C-9", "saving Settings does not rebind MCP rows", "Accurate", [f"{SET}:76"], "rows keep their own host/port"),
    (R, 52, "C-9", "changing metrics host/port restarts metrics server", "Accurate", ["pypost/ui/main_window.py:407"], ""),
    # Coordinator settings ruling (review 3): the doc names a label the form does not show.
    (R, 69, "C-7", "Encryption Mode", "Inaccurate", [f"{ST}/encryption_config_section.py:115"],
     "visible label 'Environment encryption at rest:'"),
    (R, 71, "C-7", "Key Source", "Accurate", [f"{ST}/encryption_config_section.py:119"], "visible label 'Encryption key source:'"),
    (R, 75, "C-7", "Key Identifier (KID) setting", "Inaccurate", [f"{ST}/encryption_config_section.py:114", "pypost/core/environment_secrets_codec.py:31"],
     "no KID field in Settings; kid exists only inside the encrypted envelope"),
    (R, 81, "C-7", "Verify Key", "Inaccurate", [f"{ST}/encryption_migration_section.py:72"], "button 'Verify encryption'"),
    (R, 83, "C-7", "Encrypt Plaintext", "Accurate", [f"{ST}/encryption_migration_section.py:80"], "'Encrypt plaintext hidden values'"),
    (R, 85, "C-7", "Re-encrypt (Key Rotation)", "Accurate", [f"{ST}/encryption_migration_section.py:75"], "'Re-encrypt all environments'"),
    (R, 88, "C-9", "export files contain decrypted secret values", "Inaccurate", ["pypost/core/environment_export.py:96"],
     "export serializes stored records: encrypted envelopes when encryption is on (environments.md:94 states this correctly)"),
    (R, 93, "C-7", "Log variable key names when hidden flag is toggled", "Accurate", [f"{ST}/security_alert_section.py:47"], ""),
    (R, 96, "C-9", "hidden values masked in logs", "Accurate", ["pypost/core/http_client.py:117", "pypost/core/sensitive_text_sanitizer.py:15"], ""),
]

# ---- doc/user/hotkeys.md (97 lines, read in full)
R = "doc/user/hotkeys.md"
PH_K = "pypost/ui/main_window_protocol_hotkeys.py"
for ln, c, loc in [(46, "F5", f"{PH_K}:29"), (47, "Ctrl+Enter", f"{PH_K}:36"), (48, "Ctrl+S", "pypost/ui/widgets/websocket/websocket_tab.py:161"),
                   (49, "Ctrl+Shift+S", "pypost/ui/widgets/websocket/websocket_tab.py:162"), (50, "Ctrl+L", f"{PH_K}:43"),
                   (50, "Alt+D", f"{PH_K}:43"), (64, "F5", f"{PH_K}:58"), (65, "Ctrl+Enter", f"{PH_K}:65"),
                   (66, "Ctrl+S", "pypost/ui/widgets/mcp_client/mcp_client_tab.py:139"),
                   (67, "Ctrl+Shift+S", "pypost/ui/widgets/mcp_client/mcp_client_tab.py:140"), (68, "Ctrl+L", f"{PH_K}:72"),
                   (68, "Alt+D", f"{PH_K}:72")]:
    D[(R, ln, c)] = ("Accurate", [loc], "")
D[(R, 59, "and")] = (NC, [], "scanner artefact between bold spans")
for c in ("Ctrl+Z", "Ctrl+Y"):
    D[(R, 79, c)] = ("U-EXT", [], "Qt QPlainTextEdit default binding")
D[(R, 81, "Ctrl+A")] = ("U-EXT", [], "Qt default binding")
D[(R, 80, "Tab")] = ("Inaccurate", ["pypost/ui/widgets/code_editor.py:247", "pypost/ui/widgets/foldable_plain_text_edit.py:85"],
                     "no block-indent handler: Tab falls through to QPlainTextEdit (inserts a tab, replacing a selection)")
D[(R, 80, "Shift+Tab")] = ("Inaccurate", ["pypost/ui/widgets/code_editor.py:247"], "no Key_Backtab handler in pypost/ui (no unindent)")
D[(R, 86, "F3")] = ("Inaccurate", ["pypost/ui/widgets/response_view.py:91", "pypost/ui/widgets/response_view.py:116"],
                    "no F3 binding; Enter = next, Next/Previous buttons")
D[(R, 86, "Shift+F3")] = ("Inaccurate", ["pypost/ui/widgets/response_view.py:91", "pypost/ui/widgets/response_view.py:116"], "no binding")
D[(R, 87, "Esc")] = ("Inaccurate", ["pypost/ui/widgets/response_view.py:116"],
                     "response search has no Escape handler; Key_Escape is handled only in code_editor.py:163, "
                     "variable_autocomplete_line_edit.py:237, mcp_server_headers_table.py:303 (autocomplete popups)")
D[(R, 91, "Ctrl+C")] = ("Accurate", ["pypost/ui/widgets/history_panel.py:144"], "QKeySequence.Copy")
D[(R, 91, "Cmd+C")] = ("U-EXT", [], "QKeySequence.Copy maps to Cmd on macOS (Qt)")
D[(R, 91, "curl")] = ("Accurate", ["pypost/ui/widgets/history_panel.py:286"], "", "C-9")
W[(R, 95)] = ("U-EXT", [], "Qt maps Ctrl to Command on macOS", "C-7")
for c in ("Cmd+Q", "Cmd+,", "Cmd+N", "Cmd+W"):
    D[(R, 96, c)] = ("U-EXT", [], "Qt macOS modifier mapping")
D[(R, 97, "Cmd+Enter")] = ("U-EXT", [], "Qt macOS modifier mapping")
ADD += [
    (R, 3, "C-9", "Help → Hotkeys lists live bindings", "Accurate", ["pypost/ui/hotkeys.py:53"], "collect_hotkey_rows"),
    (R, 20, "C-9", "Ctrl+N opens the protocol picker", "Accurate", ["pypost/ui/main_window.py:264", "pypost/ui/widgets/new_tab_protocol_picker.py:36"], ""),
    (R, 41, "C-9", "WS save rows listed only while a WS tab exists", "Accurate", ["pypost/ui/widgets/websocket/websocket_tab.py:170"], "registered per tab (by code reading)"),
    (R, 53, "C-9", "request-editor shortcuts do nothing on WS/MCP tabs", "Accurate", ["pypost/ui/presenters/tabs_presenter_hotkeys.py:138-141"], "current_request_tab() is None on WS/MCP tabs"),
]

# ---- doc/user/builtin-mcp.md (83 lines, read in full)
R = "doc/user/builtin-mcp.md"
DLG = "pypost/ui/dialogs/mcp_servers_dialog.py"
D[(R, 16, "read-only")] = ("Accurate", [f"{DLG}:230", f"{DLG}:526"], "'(read-only)' marker", "C-7")
D[(R, 18, "127.0.0.1")] = ("Accurate", [f"{SET}:140"], "")
for ln in (13, 33, 55):
    D[(R, ln, "Save")] = ("Accurate", [f"{DLG}:138"], "server editor Save (dialog button box, by code reading)")
for ln in (31, 55):
    D[(R, ln, "Cancel")] = ("Accurate", [f"{DLG}:138"], "server editor Cancel (dialog button box, by code reading)")
D[(R, 47, "Workspace")] = ("Accurate", [f"{DLG}:512"], "source item 'Workspace collection'")
D[(R, 49, "Collection (copy)")] = ("Accurate", ["pypost/core/collection_creation.py:22"], "'{name} (copy)'", "C-9")
D[(R, 51, "no longer receives shipped updates")] = ("Accurate", ["pypost/ui/mcp_builtin_collection_copy.py:33"], "")
for c, ln in [("provides the broader library workflow, including", 62), ("examples library", 65),
              ("to the Built-in source. Existing workspace copies are also", 66)]:
    D[(R, ln, c)] = (NC, [], "scanner artefact / emphasis")
ADD += [
    (R, 24, "C-9", "paired environment copy keeps defaults, hidden values start empty", "Accurate",
     [f"{DLG}:655"], "by code reading of the copy handler"),
    (R, 38, "C-9", "built-in source resolves shipped collection at next start", "Accurate",
     ["pypost/core/builtin_collections.py:232"], "by code reading"),
    (R, 61, "C-7", "Library Manager offers whole-library copying", "Accurate", ["pypost/ui/main_window.py:226"], "by code reading"),
]

# ---- doc/user/workflows.md (69 lines, read in full)
R = "doc/user/workflows.md"
D[(R, 6, "{{ host }}")] = (PH, [], "")
D[(R, 14, "host")] = (PH, [], "example variable")
D[(R, 14, "token")] = (PH, [], "example variable")
W[(R, 26)] = ("Accurate", ["pypost/core/script_executor.py:27", "pypost/models/response.py:15"], "", "C-9")
D[(R, 29, "auth_token")] = (PH, [], "")
W[(R, 30)] = (PH, [], "example header")
D[(R, 38, "{{ mcp.request.* }}")] = ("Accurate", ["pypost/core/mcp_secrets_policy.py:16"], "", "C-9")
D[(R, 40, "MCP Servers… → Add…")] = ("Accurate", [f"{DLG}:98", f"{DLG}:138"], "")
D[(R, 43, "http://<host>:<port>/mcp")] = ("Accurate", ["pypost/core/mcp_transport_routes.py:8"], "")
D[(R, 52, "call_tool")] = ("Accurate", ["pypost/core/mcp_activity_log.py:26"], "activity entry operation", "C-5")
D[(R, 52, "list_tools")] = ("Accurate", ["pypost/core/mcp_activity_log.py:26"], "", "C-5")
D[(R, 66, "curl -s http://127.0.0.1:9080/metrics | head")] = ("Accurate", [MS, f"{SET}:152"], "")
ADD += [
    (R, 58, "C-7", "History → copy entry as cURL", "Accurate", ["pypost/ui/widgets/history_panel.py:286"], ""),
]
D[("doc/prometheus_monitoring.md", 115, "call")] = (NC, [], "emphasis")
D[("examples/README.md", 333, "number")] = (NC, [], "emphasis")
D[("doc/prometheus_monitoring.md", 103, "outbound")] = (NC, [], "emphasis")
D[("doc/user/mcp-client.md", 3, "outbound")] = (NC, [], "emphasis")
D[("doc/user/mcp-tools.md", 5, "outbound")] = (NC, [], "emphasis")
D[("doc/user/mcp-tools.md", 19, "outbound")] = (NC, [], "emphasis")
D[("doc/user/requests.md", 129, "outbound")] = (NC, [], "emphasis")


# Round 3 (M-5 recount): placeholders that are not claims
REJECT = {
    ("doc/user/environments.md", 156, "a"): "example placeholder",
    ("doc/user/environments.md", 156, "b"): "example placeholder",
    ("doc/user/templating.md", 8, "host"): "example placeholder",
}

# Round 3 (coordinator re-review B4): claims added in the second systematic pass over every FR-2
# file (descriptive prose: feature lists, field lists, counts, behaviors, absence claims) and the
# re-audit of rejected candidates. Each row: (doc, line, type, claim, verdict, oracle, note).
_U, _E, _P = "doc/user/", "examples/README.md", "doc/prometheus_monitoring.md"
_GH, _GL, _JI = "examples/collections/github_mcp.json", "examples/collections/gitlab_mcp.json", "examples/collections/jira_mcp.json"
ADD += [
    ("README.md", 3, "C-9", "desktop client written in Python using PySide6", "Accurate", ["pyproject.toml:16"], "PySide6==6.11.1 dependency"),
    ("README.md", 21, "C-9", "secrets stay hidden and are never shared with agents (inbound endpoint)", "Accurate",
     ["pypost/core/mcp_server_impl.py:79"], "tool results pass McpResponseSanitizer.sanitize_body; the proxy surface gap is graded in F-P2-020/F-P2-021"),
    ("README.md", 35, "C-9", "collections organize requests for reuse", "Accurate", ["pypost/models/models.py:148"], "Collection.requests"),
    ("README.md", 36, "C-7", "Request Editor configures headers, parameters and body", "Accurate",
     ["pypost/ui/widgets/request_editor.py:144", "pypost/ui/widgets/request_editor.py:147", "pypost/ui/widgets/request_editor.py:175"], "Params, Headers, Body tabs"),
    ("README.md", 38, "C-9", "environment variables switch between configurations", "Accurate",
     ["pypost/ui/presenters/env_presenter.py:112"], "environment selector QComboBox"),
    ("README.md", 48, "C-2", "importable example collections and environments incl. a Jira Cloud + MCP pair", "Accurate",
     ["git ls-files examples/collections/jira_mcp.json", "git ls-files examples/environments/jira_cloud.json"], ""),
    ("doc/mcp_integration.md", 23, "C-3", "each endpoint selects one collection and one environment", "Accurate",
     ["pypost/models/settings.py:77", "pypost/models/settings.py:82"], "collection_id, environment_id"),
    ("doc/mcp_integration.md", 26, "C-7", "Start", "Accurate", ["pypost/ui/dialogs/mcp_servers_dialog.py:142"], "QPushButton(\"Start\")"),
    ("doc/mcp_integration.md", 27, "C-9", "dialog shows each endpoint's exact state", "Accurate",
     ["pypost/ui/dialogs/mcp_servers_dialog.py:68", "pypost/ui/dialogs/mcp_servers_dialog.py:204"], "State column filled from status.state"),
    ("doc/mcp_integration.md", 75, "C-9", "conversion preselects the legacy environment; a collection must be chosen", "Accurate",
     ["pypost/ui/dialogs/mcp_servers_dialog.py:163"], "tooltip: Preselects the current legacy environment. Select a collection"),
    ("doc/mcp_integration.md", 76, "C-9", "conversion does not alter the legacy setting", "Accurate",
     ["pypost/ui/dialogs/mcp_servers_dialog.py:164"], "tooltip: it does not alter the legacy setting"),
    ("doc/mcp_integration.md", 114, "C-5", "tool names match requests marked MCP Tool", "Accurate",
     ["pypost/core/mcp_server_impl.py:356"], "names are derived from request names by normalize_mcp_tool_name; correspondence, not verbatim equality"),
    ("doc/mcp_integration.md", 164, "C-9", "each MCP Servers row shows its row-specific error", "Accurate",
     ["pypost/ui/dialogs/mcp_servers_dialog.py:208"], "status.message per row"),
    (_P, 4, "C-9", "metrics stay local: Prometheus pulls /metrics, nothing is pushed", "Accurate",
     ["pypost/core/metrics_server.py:165"], "pull endpoint only; no push client in pypost/"),
    (_P, 83, "C-9", "ERROR event template_integer_conversion_failed carries method and sanitized origin only", "Accurate",
     ["pypost/core/http_client.py:270"], "logger.error with method and _template_error_log_url"),
    (_P, 122, "C-9", "failed connect and repeated cleanup add no disconnect count", "Accurate",
     ["pypost/ui/presenters/mcp_client_presenter.py:640"], "metric only when had_session (CONNECTED with a session)"),
    (_P, 124, "C-9", "disconnect emission is best effort and may be lost on tracker failure", "Accurate",
     ["pypost/ui/presenters/mcp_client_presenter.py:654"], "exception logged as mcp_client_disconnect_metric_failed"),
    (_P, 148, "C-9", "text message size is the UTF-8 encoded byte length", "Accurate",
     ["pypost/core/qt/websocket_session.py:162"], "len(message.encode(\"utf-8\"))"),
    (_U + "README.md", 13, "C-9", "switch environments with one dropdown", "Accurate", ["pypost/ui/presenters/env_presenter.py:112"], ""),
    (_U + "collections.md", 45, "C-9", "import accepts several collections as a JSON list", "Accurate", ["pypost/core/collection_import.py:98"], "isinstance(data, list)"),
    (_U + "collections.md", 94, "C-9", "Overwrite replaces requests wholesale and keeps the collection identity", "Accurate",
     ["pypost/core/collection_import.py:343"], "OVERWRITE branch rebuilds Collection(id=replaced.id, ...) from source requests"),
    (_U + "environments.md", 27, "C-9", "import accepts one environment object or a list", "Accurate", ["pypost/core/environment_import.py:78"], "isinstance(data, list)"),
    (_U + "environments.md", 88, "C-9", "export includes Hidden values (not redacted)", "Accurate",
     ["pypost/core/environment_export.py:74"], "export_includes_hidden drives the confirmation; values are serialized as stored"),
    (_U + "environments.md", 151, "C-9", "variable values can reference other variables", "Accurate",
     ["pypost/core/environment_variable_resolver.py:41"], "resolve() renders nested references"),
    (_U + "environments.md", 156, "C-9", "circular references and deep chains are detected and kept unrendered", "Accurate",
     ["pypost/core/environment_variable_resolver.py:80", "pypost/core/environment_variable_resolver.py:16"], "cycle check and MAX_VARIABLE_RESOLUTION_DEPTH = 32"),
    (_U + "history-and-curl.md", 6, "C-9", "history entry shows method, timestamp, status code and resolved URL", "Accurate",
     ["pypost/ui/widgets/history_panel.py:202", "pypost/ui/widgets/history_panel.py:203"], "label built from entry.method, timestamp, status_code, url"),
    (_U + "history-and-curl.md", 13, "C-7", "Load into Editor", "Accurate", ["pypost/ui/widgets/history_panel.py:183"], ""),
    (_U + "history-and-curl.md", 20, "C-9", "hidden-derived values are redacted before history storage", "Accurate",
     ["pypost/core/request_service.py:257"], "build_history_safe_fields"),
    (_U + "history-and-curl.md", 32, "C-9", "cURL includes method, URL, headers and body", "Accurate",
     ["pypost/core/curl_generator.py:70", "pypost/core/curl_generator.py:82"], "headers loop and body"),
    (_U + "mcp-tools.md", 3, "C-8", "MCP is supported in two directions", "Accurate",
     ["pypost/core/mcp_server_impl.py:135", "pypost/ui/presenters/mcp_client_presenter.py:528"],
     "inbound server (list_tools) and outbound MCP Client; count: 2"),
    (_U + "requests.md", 23, "C-9", "params and headers are entered as key/value rows", "Accurate",
     ["pypost/ui/widgets/request_editor.py:144", "pypost/ui/widgets/request_editor.py:147"], "params_table, headers_table"),
    (_U + "scripts.md", 3, "C-7", "Script tab", "Accurate", ["pypost/ui/widgets/request_editor.py:185"], "addTab(self.script_edit, \"Script\")"),
    (_U + "scripts.md", 3, "C-9", "script runs after the HTTP response arrives", "Accurate", ["pypost/core/request_service.py:413"], "ScriptExecutor.execute after the response"),
    (_U + "websocket.md", 80, "C-8", "three structured export formats", "Inaccurate",
     ["pypost/ui/widgets/websocket/stream_view.py:955", "pypost/ui/widgets/websocket/stream_view.py:956"], "two formats: 'Export as JSON Transcript' and 'Export as Plain Text Transcript'"),
    (_E, 64, "C-8", "two-stage resumable upload", "Accurate",
     ["examples/collections/google_drive.json:226", "examples/collections/google_drive.json:248"], "stage 1 uploadType=resumable POST, stage 2 PUT to the session URL; count: 2"),
    (_E, 157, "C-9", "Jira collection has no watchers, attachments or delete-issue requests", "Accurate",
     [f"json.load({_JI}) URL scan: 0 watchers, 0 attachments; the only DELETE is the sprint (jira_mcp.json:435)"], "absence claim"),
    (_E, 259, "C-9", "GitLab collection has no delete operations", "Accurate", [f"json.load({_GL}): 0 of 25 requests use DELETE"], "absence claim"),
    (_E, 260, "C-9", "GitLab collection does not merge or approve merge requests", "Accurate",
     [f"json.load({_GL}): no /merge or /approve path; MR requests are list/get/create/update/notes"], "absence claim"),
    (_E, 261, "C-9", "GitLab collection does not write files, commits, branches or tags", "Accurate",
     [f"json.load({_GL}): repository/files and commits requests are GET only"], "absence claim"),
    (_E, 262, "C-9", "GitLab collection does not trigger, retry or cancel pipelines or jobs", "Accurate",
     [f"json.load({_GL}): no pipeline or job POST"], "absence claim"),
    (_E, 380, "C-9", "GitHub collection has no delete operations", "Accurate", [f"json.load({_GH}): 0 of 30 requests use DELETE"], "absence claim"),
    (_E, 381, "C-9", "GitHub collection does not merge pull requests", "Accurate", [f"json.load({_GH}): no /merge path"], "absence claim"),
    (_E, 383, "C-9", "GitHub collection has no pending-review submission", "Accurate", [f"json.load({_GH}): no /reviews/{{id}}/events path"], "absence claim"),
    (_E, 386, "C-9", "GitHub dispatch does not request return_run_details", "Accurate", [f"grep -c return_run_details {_GH} = 0"], "absence claim"),
]
# Re-audit of rejected candidates: these bold lead-ins name UI controls and are claims.
D[(_U + "websocket.md", 63, "Direction Filter")] = ("Accurate", ["pypost/ui/widgets/websocket/stream_view.py:661"],
                                                   "direction combo labelled 'Dir: All' (wrongly rejected in round 2)", "C-7")
D[(_U + "websocket.md", 64, "Frame Kind Filter")] = ("Accurate", ["pypost/ui/widgets/websocket/stream_view.py:668"],
                                                    "kind combo labelled 'Kind: All'; its values are graded separately", "C-7")
D[(_U + "websocket.md", 65, "Text Search")] = ("Accurate", ["pypost/ui/widgets/websocket/stream_view.py:655"],
                                              "search box 'Search stream...'", "C-7")

# Round 4 (coordinator review 3, gap 2): claims named by the reviewer plus a third full pass over all
# 21 files, sentence by sentence, for C-9 behaviour statements (what happens when the user does X, what
# is shown, what is preserved, masked or blocked). Oracles were read at the audit commit.
_PC, _PU, _PW = "pypost/core/", "pypost/ui/", "pypost/ui/widgets/"
_PP, _PD = "pypost/ui/presenters/", "pypost/ui/dialogs/"
_MCPP = _PP + "mcp_client_presenter.py"
ADD += [
    # doc/user/mcp-client.md
    (_U + "mcp-client.md", 4, "C-5", "outbound MCP Client connects over Streamable HTTP", "Accurate",
     [_PC + "mcp_client_service.py:12"], "from mcp.client.streamable_http import streamable_http_client"),
    (_U + "mcp-client.md", 32, "C-5", "MCP Client server URL uses Streamable HTTP", "Accurate",
     [_PC + "mcp_client_service.py:12"], "streamable_http_client"),
    (_U + "mcp-client.md", 21, "C-7", "tab-bar + button", "Accurate", [_PW + "tab_header.py:50"], "QPushButton(\"+\")"),
    (_U + "mcp-client.md", 34, "C-9", "hidden environment values are masked in the MCP Client URL and headers", "Accurate",
     [_PW + "mcp_client/mcp_client_tab.py:203-204"], "set_hidden_keys pushes hidden keys onto URL and headers widgets"),
    (_U + "mcp-client.md", 36, "C-9", "Connect initializes the session and runs list_tools", "Accurate",
     [_MCPP + ":161"], "start list_tools (kind=connect)"),
    (_U + "mcp-client.md", 39, "C-9", "Refresh re-runs list_tools; Disconnect closes the session", "Accurate",
     [_MCPP + ":172", _MCPP + ":184"], "refresh_requested, disconnect_requested"),
    (_U + "mcp-client.md", 43, "C-9", "connect failures show an error message in the tab", "Accurate",
     [_PW + "mcp_client/mcp_client_tab.py:241"], "_error_label.setText"),
    (_U + "mcp-client.md", 48, "C-9", "argument form is generated from the tool input schema, raw JSON otherwise", "Accurate",
     [_PW + "mcp_client/tool_invoke_form.py:97"], "classify_arg_schema(tool.input_schema)"),
    (_U + "mcp-client.md", 51, "C-9", "hidden secrets stay masked in displayed results", "Accurate",
     [_MCPP + ":566"], "Mask secrets in CallToolResult content and structuredContent"),
    (_U + "mcp-client.md", 57, "C-9", "active environment resolves MCP Client URL and headers", "Accurate",
     [_MCPP + ":128-135"], "render_string on URL and header keys/values"),
    # doc/user/history-and-curl.md
    (_U + "history-and-curl.md", 10, "C-9", "filter box narrows the history list by URL", "Accurate",
     [_PW + "history_panel.py:132"], "textChanged.connect(self._apply_filter)"),
    (_U + "history-and-curl.md", 13, "C-9", "Load into Editor copies method, URL, headers and body into the editor", "Accurate",
     [_PW + "history_panel.py:185"], "_on_load_into_editor"),
    (_U + "history-and-curl.md", 15, "C-9", "Delete removes one history entry", "Accurate", [_PC + "history_manager.py:132"], "def delete_entry"),
    (_U + "history-and-curl.md", 17, "C-9", "Cmd/Ctrl+C copies the selected entry as cURL", "Accurate",
     [_PW + "history_panel.py:144"], "QShortcut(QKeySequence.Copy, ...)"),
    (_U + "history-and-curl.md", 20, "C-9", "heuristic redaction may mask tokens in URLs, headers and bodies", "Accurate",
     [_PC + "sensitive_data_masking_policy.py:12"], "history-safe fields with hidden-key and heuristic redaction"),
    (_U + "history-and-curl.md", 24, "C-9", "history is capped and older rows drop off", "Accurate",
     [_PC + "history_manager.py:26", _PC + "history_manager.py:119"], "DEFAULT_MAX_ENTRIES: int = 500"),
    # doc/user/collections.md
    (_U + "collections.md", 13, "C-9", "Save As always creates a new entry", "Accurate",
     [_PU + "request_save_orchestrator.py:192"], "track_gui_save_action(\"new\")"),
    (_U + "collections.md", 28, "C-9", "New tab opens a separate editable copy", "Accurate",
     [_PP + "collection_tree_actions.py:102"], "menu.addAction(\"New tab\")"),
    (_U + "collections.md", 79, "C-9", "import asks per conflicting name", "Accurate",
     [_PC + "collection_messages.py:70"], "format_collection_import_conflict_message(name)"),
    (_U + "collections.md", 82, "C-9", "Apply to all remaining conflicts reuses the choice", "Accurate",
     [_PU + "collection_item_dialogs.py:383"], "apply_to_all_checkbox"),
    (_U + "collections.md", 86, "C-9", "sidebar tree refreshes after import", "Accurate", [_PP + "collection_import_actions.py:90"], "refresh_tree"),
    (_U + "collections.md", 98, "C-9", "unreadable file or no usable collections leaves existing collections unchanged", "Accurate",
     [_PP + "collection_import_actions.py:634"], "MSG_IMPORT_NO_VALID_COLLECTIONS; nothing persisted"),
    (_U + "collections.md", 100, "C-9", "one bad entry is listed in the summary while valid siblings import", "Accurate",
     [_PC + "collection_messages.py:65"], "SUMMARY_ERRORS_HEADER 'Entries that failed to import:'"),
    (_U + "collections.md", 121, "C-9", "export confirmation shows the path and request count", "Accurate",
     [_PC + "collection_export.py:162"], "'Exported collection ... to:'"),
    (_U + "collections.md", 144, "C-9", "Export All confirmation shows the path and collection and request counts", "Accurate",
     [_PC + "collection_export.py:175"], "'Exported N collection(s) (...) to:'"),
    (_U + "collections.md", 160, "C-9", "Delete asks for confirmation", "Accurate", [_PP + "collection_tree_actions.py:199"], "confirm_delete("),
    # doc/user/getting-started.md
    (_U + "getting-started.md", 64, "C-9", "top dropdown selects the active environment", "Accurate",
     [_PP + "env_presenter.py:112"], "_env_selector = QComboBox()"),
    # doc/user/environments.md
    (_U + "environments.md", 47, "C-9", "environment import asks per conflicting name", "Accurate",
     [_PC + "environment_messages.py:87"], "format_import_conflict_message(name)"),
    (_U + "environments.md", 57, "C-9", "Hidden variables stay Hidden after import", "Accurate",
     [_PC + "environment_import.py:160"], "hidden_keys=set(env.hidden_keys)"),
    (_U + "environments.md", 63, "C-9", "unreadable file or no usable environments leaves existing environments unchanged", "Accurate",
     [_PC + "environment_messages.py:65"], "MSG_IMPORT_NO_VALID_ENVIRONMENTS"),
    (_U + "environments.md", 78, "C-9", "one environment exports as an object, several as a list", "Accurate",
     [_PC + "environment_export.py:91-95"], "docstring: single environment one JSON object, multiple a JSON list"),
    (_U + "environments.md", 94, "C-9", "with encryption on, export writes the stored encrypted envelopes", "Accurate",
     [_PC + "environment_export.py:96"], "serialize_environment_records (stored representation)"),
    (_U + "environments.md", 106, "C-9", "MCP tool calls use the environment of their MCP Servers row", "Accurate",
     ["pypost/models/settings.py:82"], "environment_id per row"),
    # doc/user/requests.md
    (_U + "requests.md", 53, "C-9", "Add Selector adds or jumps to the trailing entry row", "Accurate",
     [_PW + "request_editor.py:225"], "QPushButton(\"Add Selector\")"),
    (_U + "requests.md", 54, "C-9", "selected selector rows are removed by button, Delete/Backspace or context menu", "Accurate",
     [_PW + "hidden_fields_table.py:90", _PW + "hidden_fields_table.py:117"], "remove_selected_rows; Key_Delete, Key_Backspace"),
    (_U + "requests.md", 86, "C-9", "hovering a masked value shows a pointing-hand cursor and a reveal tooltip", "Accurate",
     [_PW + "response_mask_controller.py:471-472"], "PointingHandCursor; 'Click to reveal'"),
    (_U + "requests.md", 90, "C-9", "a revealed value can be re-masked by clicking again", "Accurate",
     [_PW + "response_mask_controller.py:455"], "'Click to re-mask'"),
    (_U + "requests.md", 107, "C-9", "Match case makes response search case-sensitive", "Accurate",
     [_PW + "response_view.py:136"], "FindCaseSensitively"),
    # doc/user/scripts.md
    (_U + "scripts.md", 49, "C-9", "script log lines appear in the MCP envelope logs field", "Accurate",
     [_PC + "mcp_server_impl.py:90-91"], "payload[\"logs\"] = sanitize_logs(result.script_logs)"),
    # doc/user/settings.md
    (_U + "settings.md", 69, "C-9", "with encryption disabled hidden values are plaintext; non-hidden values are always plaintext", "Accurate",
     [_PC + "environment_variables_adapter.py:100"], "if should_encrypt and key in hidden_keys"),
    (_U + "settings.md", 83, "C-9", "an action encrypts hidden values still stored in plaintext", "Accurate",
     [_PW + "settings/encryption_migration_section.py:79-80"], "'Encrypt plaintext hidden values'"),
    (_U + "settings.md", 85, "C-9", "an action re-encrypts all environments with the active key", "Accurate",
     [_PW + "settings/encryption_migration_section.py:74-75"], "'Re-encrypt all environments'"),
    # doc/user/websocket.md
    (_U + "websocket.md", 28, "C-9", "handshake fields are locked while connected", "Accurate",
     [_PP + "websocket_presenter.py:433", _PW + "websocket/connection_editor.py:251-255"], "set_read_only(is_active)"),
    (_U + "websocket.md", 45, "C-9", "sent messages appear in the stream as outbound frames", "Accurate",
     [_PP + "websocket_presenter.py:467"], "direction=\"out\""),
    (_U + "websocket.md", 51, "C-9", "presets can be created, duplicated, loaded into the composer and sent", "Accurate",
     [_PW + "websocket/presets_panel.py:129-185"], "'New', 'Duplicate', 'Load into composer', 'Send now'"),
    (_U + "websocket.md", 53, "C-9", "sequences chain presets into multi-step runs", "Accurate",
     [_PW + "websocket/presets_panel.py:222"], "'New sequence'"),
    (_U + "websocket.md", 99, "C-9", "automatic reconnection uses exponential backoff", "Accurate",
     ["pypost/models/websocket.py:26-31"], "ReconnectPolicy backoff_multiplier"),
    # doc/user/mcp-tools.md
    (_U + "mcp-tools.md", 62, "C-9", "MCP Servers shows state, collection and environment per endpoint, with tools and activity", "Accurate",
     [_PD + "mcp_servers_dialog.py:66-72", _PD + "mcp_servers_dialog.py:363", _PD + "mcp_servers_dialog.py:371"],
     "columns State, Collection, Environment; _show_activity, _show_tools"),
    (_U + "mcp-tools.md", 92, "C-9", "each endpoint uses only its selected collection and environment", "Accurate",
     ["pypost/models/settings.py:77", "pypost/models/settings.py:82"], "collection_id, environment_id"),
    (_U + "mcp-tools.md", 133, "C-9", "legacy conversion copies the legacy environment into a new row", "Accurate",
     [_PD + "mcp_servers_dialog.py:163"], "tooltip: Preselects the current legacy environment"),
    # doc/user/builtin-mcp.md
    (_U + "builtin-mcp.md", 16, "C-9", "shipped collections carry a read-only marker", "Accurate",
     [_PD + "mcp_servers_dialog.py:230"], "'(read-only)'"),
    (_U + "builtin-mcp.md", 27, "C-9", "the copied environment is independent of the shipped template", "Accurate",
     [_PC + "builtin_collections.py:237"], "independent sanitized workspace copy"),
    (_U + "builtin-mcp.md", 31, "C-9", "creating the environment copy saves it before the server is saved", "Accurate",
     [_PD + "mcp_servers_dialog.py:657"], "_create_paired_environment on click"),
    (_U + "builtin-mcp.md", 75, "C-9", "a failed copy keeps the current source and shows an error", "Accurate",
     [_PU + "mcp_builtin_collection_copy.py:70-71"], "'Workspace collections are busy. Please retry.'"),
    # doc/user/workflows.md
    (_U + "workflows.md", 51, "C-9", "Tools… lists the endpoint-specific tools", "Accurate", [_PD + "mcp_servers_dialog.py:371"], "_show_tools"),
    (_U + "workflows.md", 52, "C-9", "Activity… shows the endpoint's list_tools/call_tool activity", "Accurate",
     [_PD + "mcp_servers_dialog.py:363"], "_show_activity"),
    # doc/mcp_integration.md, README.md
    ("doc/mcp_integration.md", 63, "C-9", "agent lists tools from the endpoint's collection and calls them with its environment", "Accurate",
     ["pypost/models/settings.py:77", "pypost/models/settings.py:82"], "collection_id, environment_id"),
    ("README.md", 22, "C-9", "agent gets context in each tool response", "Accurate",
     [_PC + "mcp_server_impl.py:86-91"], "envelope status, error, body, logs"),
    # doc/prometheus_monitoring.md
    (_P, 116, "C-9", "stale worker results add no MCP Client count", "Accurate",
     [_MCPP + ":326"], "mcp_client_list_tools_ignored"),
    (_P, 151, "C-9", "blocked WebSocket sends change neither message counter", "Accurate",
     [_PP + "websocket_presenter.py:320"], "websocket_send_blocked_not_open returns before tracking (:458)"),
    # examples/README.md
    (_E, 197, "C-9", "PRIVATE-TOKEN header is masked only by its hidden value, not by header name", "Accurate",
     ["grep -ci private-token pypost/core/sensitive_text_sanitizer.py = 0 (_SENSITIVE_HEADER_NAMES at :26-36 lacks it)"],
     "absence claim"),
    (_E, 331, "C-9", "GitHub owner and repository are URL-encoded as one path segment each", "Accurate",
     [_GH.replace("examples/collections/", "examples/collections/") + ":180"], "urlencode(github_owner), urlencode(github_repo)"),
    (_E, 384, "C-9", "GitHub collection has no request that reads one review by ID", "Accurate",
     [f"json.load({_GH}): 0 URLs match /reviews/{{id}}; only /pulls/{{n}}/reviews (github_mcp.json:933, :974)"], "absence claim"),
    (_E, 388, "C-9", "GitHub collection has no Actions logs, artifacts, caches, secrets or variables requests", "Accurate",
     [f"json.load({_GH}): 0 URLs match /logs, /artifacts, /caches, /secrets, /variables"], "absence claim"),
    (_E, 389, "C-9", "GitHub collection does not write files, commits, branches, tags or releases", "Accurate",
     [f"json.load({_GH}): 0 URLs match /contents, /git/, /releases"], "absence claim"),
    (_E, 390, "C-9", "GitHub collection has no organization, team, webhook or settings administration", "Accurate",
     [f"json.load({_GH}): 0 URLs match /orgs, /teams, /hooks"], "absence claim"),
    (_E, 155, "C-9", "Jira collection has no Service Desk, forms, versions, components or remote-link requests", "Accurate",
     [f"json.load({_JI}): 0 URLs match servicedesk, /form, /version, /component, remotelink"], "absence claim"),
    (_E, 263, "C-9", "GitLab collection has no groups, users, members, wikis, releases, packages or registry requests", "Accurate",
     [f"json.load({_GL}): 0 URLs match /groups, /users, /members, /wikis, /releases, /packages, /registry"], "absence claim"),
    (_E, 264, "C-9", "GitLab collection has no webhook, settings or access-token management", "Accurate",
     [f"json.load({_GL}): 0 URLs match /hooks, access_tokens"], "absence claim"),
    # doc/user/hotkeys.md (round-4 pass)
    (_U + "hotkeys.md", 58, "C-9", "Help → Hotkeys lists the MCP Client profile actions only while an MCP Client tab exists", "Accurate",
     [_PW + "mcp_client/mcp_client_tab.py:148", _PD + "hotkeys_dialog.py:41"], "tab-owned QAction; collect_hotkey_rows(root)"),
    (_U + "hotkeys.md", 70, "C-9", "request-editor shortcuts do nothing on an MCP Client tab", "Accurate",
     ["pypost/ui/presenters/tabs_presenter_hotkeys.py:138-141"], "current_request_tab() is None on MCP Client tabs"),
]
````

#### G-22 `scan/s2v2_resolve.py`

````python
"""S-2 v2 resolution: apply s2v2_decisions.py to s2v2_candidates.jsonl + s2v2_prom.jsonl.

Fails loudly (lists them) if any candidate stays 'Review'. Output: out/s2v2_final.jsonl (claims),
out/s2v2_rejected.jsonl, out/s2v2_summary.json (per doc / per type / verdict / U-reasons / shares).
"""
import collections
import json
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import s2v2_decisions as dec  # noqa: E402

TYPES = ["C-1", "C-2", "C-3", "C-4", "C-5", "C-6", "C-7", "C-8", "C-9"]


def apply(r, d):
    v, o, note = d[0], d[1], d[2]
    if len(d) > 3:
        r["type"] = d[3]
    r["verdict"], r["oracle"], r["note"] = v, o, note
    if v.startswith("U-"):
        r["verdict"], r["reason"] = "Unverifiable", v


def main():
    commit = guard.head()[:8]
    cands = [json.loads(x) for x in open(guard.out_path("s2v2_candidates.jsonl"))]
    prom = [json.loads(x) for x in open(guard.out_path("s2v2_prom.jsonl"))]
    prom_lines = {r["line"] for r in prom}
    final, rejected, pending = [], [], []
    for r in cands:
        key = (r["doc"], r["line"], r["claim"])
        if key in dec.D:
            apply(r, dec.D[key])
        elif r["doc"] == "doc/prometheus_monitoring.md" and r["line"] in prom_lines:
            r["verdict"], r["note"] = "R:duplicate span", "graded by the per-row metric check (s2v2_prom.py)"
        elif r["verdict"] in ("Review", "Accurate", "Inaccurate") and (r["doc"], r["line"]) in dec.W \
                and r["verdict"] == "Review":
            apply(r, dec.W[(r["doc"], r["line"])])
        elif r["verdict"] == "Rejected":
            r["verdict"] = "R:" + r["note"]
        if r["verdict"].startswith("R:"):
            rejected.append(r)
        elif r["verdict"] == "Review" or r["type"] == "C-?":
            pending.append(r)
        else:
            final.append(r)
    for doc, line, typ, claim, v, o, note in dec.ADD:
        r = {"commit": commit, "doc": doc, "line": line, "type": typ, "claim": claim, "source": "reading"}
        apply(r, (v, o, note))
        final.append(r)
    for r in prom:
        k = (r["line"], r["claim"])
        if k in dec.PO:
            apply(r, dec.PO[k])
        r.update(commit=commit, source="metric-row")
        if r["verdict"] == "Review":
            pending.append(r)
        else:
            final.append(r)
    def norm(c):
        c = c.replace("\u2026", "...").strip().strip("`").strip().lower()
        c = re.sub(r"(\.\.\.)+$", "", c).strip()
        while c.startswith("../"):
            c = c[3:]
        return re.sub(r"\s+", " ", c)

    def words(c):
        return {w for w in re.findall(r"[a-z0-9][a-z0-9_-]+", c.lower()) if len(w) >= 3}

    DUP = "same claim on the same line (dedupe: trailing ellipsis and leading ../ ignored)"
    seen, kept = {}, []
    for r in final:
        k = (r["doc"], r["line"], r["claim"])
        if k in getattr(dec, "REJECT", {}):
            rejected.append(dict(r, verdict="R:" + dec.REJECT[k], note="M-5 recount"))
            continue
        dk = (r["doc"], r["line"], r["type"], norm(r["claim"]))
        if dk in seen:
            old = seen[dk]
            if old.get("source") == "menu-path" and r.get("source") != "menu-path":
                kept.remove(old)
                rejected.append(dict(old, verdict="R:duplicate span", note=DUP + "; menu-path repeats the bold text"))
                seen[dk] = r
                kept.append(r)
            else:
                rejected.append(dict(r, verdict="R:duplicate span", note=DUP))
            continue
        if r.get("source") == "reading":
            wr = words(r["claim"])
            twin = next((o for o in kept if o.get("source") == "reading" and o["doc"] == r["doc"]
                         and o["line"] == r["line"] and o["type"] == r["type"] and wr and words(o["claim"])
                         and len(wr & words(o["claim"])) / len(wr | words(o["claim"])) >= 0.6), None)
            if twin is not None:
                kept.remove(twin)
                rejected.append(dict(twin, verdict="R:duplicate span",
                                     note="reworded copy of a later reading claim on the same line (word overlap >= 0.6)"))
                print("overlap-dedupe", r["doc"], r["line"], repr(twin["claim"]), "->", repr(r["claim"]))
        seen[dk] = r
        kept.append(r)
    final[:] = kept
    import oracle_tokens as ot
    try:
        auto = json.load(open(guard.out_path("oracle_fix_auto.json")))
    except FileNotFoundError:
        auto = {}
    for r in final:
        k = (r["doc"], r["line"], r["claim"])
        a = auto.get("|".join(map(str, k)))
        if a and k not in ot.FIX:
            r["oracle"], r["token"] = a["oracle"], a["token"]
        if k in ot.FIX:
            r["oracle"] = ot.FIX[k]
        if k in ot.TOKEN:
            r["token"] = ot.TOKEN[k]
        for sfx, ln, pre, toks, fix in getattr(ot, "T", []):
            d = r["doc"]
            if ln == r["line"] and (d == sfx or (sfx != "README.md" and d.endswith("/" + sfx))) \
                    and r["claim"].startswith(pre):
                if fix:
                    r["oracle"] = list(fix)
                if toks:
                    r["token"] = list(toks)
                else:
                    r.pop("token", None)
                ot.USED.add((sfx, ln, pre))
    for r in final:
        if r["doc"] == "doc/prometheus_monitoring.md" and r["verdict"] == "Inaccurate":
            r["covered_by"] = dec.PROM_COVER
        if not r.get("oracle") and r["verdict"] in ("Accurate", "Inaccurate"):
            pending.append(dict(r, problem="no oracle"))
    if pending:
        for r in pending:
            print("PENDING", r["doc"], r["line"], r["type"], repr(r["claim"][:70]), r.get("problem", ""))
        print(f"pending={len(pending)}")
    with open(guard.out_path("s2v2_final.jsonl"), "w") as fh:
        for r in sorted(final, key=lambda x: (x["doc"], x["line"], x["type"])):
            fh.write(json.dumps(r) + "\n")
    with open(guard.out_path("s2v2_rejected.jsonl"), "w") as fh:
        for r in rejected:
            fh.write(json.dumps(r) + "\n")
    per_doc = collections.defaultdict(collections.Counter)
    per_type = collections.defaultdict(collections.Counter)
    for r in final:
        per_doc[r["doc"]][r["verdict"]] += 1
        per_type[r["type"]][r["verdict"]] += 1
    tot = collections.Counter(r["verdict"] for r in final)
    summ = {"commit": commit, "candidates": len(cands) + len(prom), "rejected": len(rejected),
            "rejected_by_reason": collections.Counter(r["verdict"][2:] for r in rejected),
            "added": len(dec.ADD), "final": len(final), "totals": tot,
            "unverifiable_reasons": collections.Counter(r.get("reason") for r in final if r["verdict"] == "Unverifiable"),
            "per_doc": per_doc, "per_type": {t: per_type.get(t, {}) for t in TYPES},
            "pending": len(pending)}
    with open(guard.out_path("s2v2_summary.json"), "w") as fh:
        json.dump(summ, fh, indent=1)
    print(f"S-2v2r {commit} final={len(final)} {dict(tot)} rejected={len(rejected)} pending={len(pending)}")


if __name__ == "__main__":
    main()
````

#### G-23 `scan/show.py`

````python
"""Print an FR-2 doc with numbered lines and its S-2 v2 candidates (A=auto Accurate, ?=Review)."""
import json
import sys
doc = sys.argv[1]
rs = [json.loads(x) for x in open("/tmp/claude-501/s/111847176385/scratchpad/p1619/out/s2v2_candidates.jsonl")]
by = {}
for r in rs:
    if r["doc"] == doc:
        by.setdefault(r["line"], []).append(r)
lo, hi = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (1, 10**6)
for i, ln in enumerate(open("/home/src/" + doc, encoding="utf-8").read().splitlines(), 1):
    if not lo <= i <= hi:
        continue
    print(f"{i:4}| {ln}")
    for r in by.get(i, []):
        flag = {"Accurate": "A", "Review": "?", "Inaccurate": "X", "Rejected": "r"}[r["verdict"]]
        o = (r["oracle"] or [""])[0]
        print(f"      {flag} {r['type']} {r['claim'][:60]!r} {o}")
````

#### G-24 `scan/rd.py`

````python
import sys
p, a, b = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1, int(sys.argv[3]) if len(sys.argv) > 3 else 10**9
for i, l in enumerate(open('/home/src/' + p, encoding='utf-8'), 1):
    if a <= i <= b and l.strip():
        print(f"{i}|{l.rstrip()}")
````

#### G-25 `scan/tscan.py`

````python
"""Mechanical claim check for a long doc: backticked paths, test names, make targets, env vars."""
import os, re, subprocess, sys
ROOT = '/home/src'
doc = sys.argv[1]
lines = open(os.path.join(ROOT, doc), encoding='utf-8').read().split('\n')
mk = open(os.path.join(ROOT, 'Makefile')).read()
targets = set(re.findall(r'^([A-Za-z0-9_.-]+):', mk, re.M))
tracked = set(subprocess.run(['git', '-C', ROOT, 'ls-files'], capture_output=True, text=True).stdout.split())
def grep(pat, where):
    r = subprocess.run(['git', '-C', ROOT, 'grep', '-q', '-E', pat, '--'] + where, capture_output=True)
    return r.returncode == 0
seen = {}
for i, l in enumerate(lines, 1):
    for tok in re.findall(r'`([^`\n]+)`', l) + re.findall(r'\]\(([^)#\s]+)', l):
        for t in re.findall(r'(?:pypost|tests|scripts|doc|\.github|examples|config|ai-tasks)/[\w./-]+', tok):
            t = t.rstrip('.,:;')
            base = t.split('::')[0]
            if base not in tracked and not any(x.startswith(base.rstrip('/') + '/') for x in tracked):
                seen.setdefault(('path', base), []).append(i)
        for t in re.findall(r'\b(test_\w+)\b', tok):
            if t.endswith('_') or t == 'test_':
                continue
            if not (grep(r'def ' + t + r'\b', ['tests']) or any(x.endswith('/' + t + '.py') for x in tracked)):
                seen.setdefault(('test', t), []).append(i)
    for t in re.findall(r'\bmake\s+([a-z][\w-]*)', l):
        if t not in targets:
            seen.setdefault(('make', t), []).append(i)
    for t in re.findall(r'\b(PYPOST_[A-Z0-9_]+)\b', l):
        if not grep(t, ['pypost', 'tests', 'scripts', 'Makefile', '.github']):
            seen.setdefault(('env', t), []).append(i)
for (k, t), ls in sorted(seen.items(), key=lambda x: x[1][0]):
    print(k, t, ','.join(map(str, ls[:8])) + (' +%d' % (len(ls) - 8) if len(ls) > 8 else ''))
````

#### G-26 `scan/m11.py`

````python
"""M-11 subsystem change dating for the 196 FR-4 documents (PYPOST-1619 rework).

Subsystem paths: top-5 code targets of R-1/R-2 references by count plus every code target
named in the document's first section. Major change: a commit in <doc-last-commit>..HEAD that
touches those paths and adds/deletes a module, changes >=200 lines in them, or is a feat/feature
commit with a Jira key. Read-only git only (guard.py).
"""
from __future__ import annotations

import collections
import json
import re
import sys

sys.path.insert(0, "/tmp/claude-501/s/111847176385/scratchpad/p1619/scan")
import guard  # noqa: E402

CODE = ("pypost/", "scripts/", "tests/", ".github/", "Makefile", "pyproject.toml")
OUT = "/tmp/claude-501/s/111847176385/scratchpad/p1619/out"
inv = [json.loads(x) for x in open(f"{OUT}/s1_inventory.jsonl")]
docs = [d for d in inv if d["area"] != "doc/dev/tech-debt/"]
assert len(docs) == 196, len(docs)
refs = collections.defaultdict(list)
for x in open(f"{OUT}/s3_refs.jsonl"):
    r = json.loads(x)
    if r["kind"] not in ("R-1", "R-2"):
        continue
    rt = r.get("resolved_to")
    t = rt if isinstance(rt, str) else r["token"].split("::")[0].split("#")[0].lstrip("./")
    if t.startswith(CODE):
        refs[r["doc"]].append((r["line"], t.rstrip("/")))
FEAT = re.compile(r"^feat(ure)?(\([^)]*\))?!?:")
JIRA = re.compile(r"PYPOST-\d+")
rows = []
for d in docs:
    p = d["path"]
    text = open(f"/home/src/{p}", encoding="utf-8").read().split("\n")
    heads = [i + 1 for i, l in enumerate(text) if l.startswith("#")]
    first_end = heads[1] if len(heads) > 1 else len(text) + 1
    c = collections.Counter(t for _, t in refs[p])
    paths = [t for t, _ in c.most_common(5)]
    paths += [t for ln, t in refs[p] if ln < first_end and t not in paths]
    row = {"doc": p, "last_commit": d["last_commit"], "last_date": d["last_date"],
           "paths": paths, "major": []}
    if paths:
        log = guard.git("log", "--numstat", "--summary", "--date=short",
                        "--format=@@%h %ad %s", f"{d['last_commit']}..HEAD", "--", *paths)
        cur = None
        for line in log.splitlines():
            if line.startswith("@@"):
                h, date, subj = (line[2:].split(" ", 2) + [""])[:3]
                cur = {"commit": h, "date": date, "subject": subj, "lines": 0, "module": False}
                row.setdefault("_all", []).append(cur)
            elif cur and re.match(r"^\d+\t\d+\t", line):
                a, b, _f = line.split("\t", 2)
                cur["lines"] += int(a) + int(b)
            elif cur and re.match(r"^ (create|delete) mode \d+ .*\.py$", line):
                cur["module"] = True
        for cm in row.pop("_all", []):
            why = []
            if cm["module"]:
                why.append("module add/delete")
            if cm["lines"] >= 200:
                why.append(f"{cm['lines']} lines")
            if FEAT.match(cm["subject"]) and JIRA.search(cm["subject"]):
                why.append("feat+Jira")
            if why:
                row["major"].append({"commit": cm["commit"], "date": cm["date"], "why": why})
    rows.append(row)
with open(f"{OUT}/m11.jsonl", "w") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
changed = [r for r in rows if r["major"]]
nopath = [r for r in rows if not r["paths"]]
print(json.dumps({"docs": len(rows), "with_paths": len(rows) - len(nopath),
                  "no_code_paths": len(nopath), "changed": len(changed)}))
````

#### G-27 `scan/s4_gate.py`

````python
"""Mechanical first pass over S-4 gate flags: make targets exist; CI claims vs workflow text."""
import json, re
ROOT = '/home/src'
mk = open(f'{ROOT}/Makefile').read()
targets = set(re.findall(r'^([A-Za-z0-9_.-]+):', mk, re.M))
wf = open(f'{ROOT}/.github/workflows/test.yml').read()
check_deps = re.search(r'^check:([^#\n]*)', mk, re.M).group(1).split()
lint_deps = re.search(r'^lint:([^#\n]*)', mk, re.M).group(1).split()
out = []
for l in open('out/s4_flags.jsonl'):
    d = json.loads(l)
    if d['kind'] != 'gate':
        continue
    t = d['text']
    mt = re.findall(r'make\s+([a-z][\w-]*)', t)
    missing = [x for x in mt if x not in targets]
    ci = bool(re.search(r'\bCI\b|GitHub Actions|workflow|pipeline', t))
    scripts = re.findall(r'scripts/[\w./-]+\.py', t)
    ci_names = [x for x in mt + [s.split('/')[-1] for s in scripts]]
    in_wf = {x: (x in wf) for x in ci_names}
    rec = dict(doc=d['doc'], line=d['line'], targets=mt, missing=missing, ci=ci, in_wf=in_wf)
    out.append(rec)
with open('out/s4_gate_pass1.jsonl', 'w') as fh:
    for r in out:
        fh.write(json.dumps(r) + '\n')
print('flags', len(out), 'missing-target', sum(1 for r in out if r['missing']),
      'ci-claims', sum(1 for r in out if r['ci']),
      'ci-claims-with-name-absent-from-workflow', sum(1 for r in out if r['ci'] and r['in_wf'] and not all(r['in_wf'].values())))
for r in out:
    if r['missing'] or (r['ci'] and r['in_wf'] and not all(r['in_wf'].values())):
        print(r['doc'].replace('doc/dev/', '') + ':' + str(r['line']), r['missing'], {k: v for k, v in r['in_wf'].items() if not v})
````

#### G-28 `scan/s4_verify.py`

````python
"""Per-flag verification record for all 283 S-4 flags (120 count, 28 as-of, 135 gate)."""
import json, collections
AUD = ('architecture_audit.md', 'maintainability_audit.md', 'performance_audit.md',
       'security_audit.md', 'test_audit.md', 'observability_audit.md')
AUD_NOTE = ('audit snapshot; no pypost/ scripts/ tests/ Makefile .github change since its commit '
            '(git diff <doc-commit>..HEAD empty); spot recompute matches (333 modules; LOC table '
            ':91-107; QThread 14/23; threads 13 in 8; processEvents 15 in 11; render_string 43 in 12)')
SCEN = ('mcp_concurrent_multiserver.md', 'mcp_process_isolation.md', 'mcp_process_supervisor_evaluation.md',
        'collection_integration_harness.md', 'gui_batch_segfault.md', 'shared_venv_materialization.md',
        'template_expression_functions.md', 'websocket_test_harness.md', 'verification_artifact_contracts.md')
NC = ('environments.md', 'environments_dialog.md', 'workspace_environment_variable_import.md',
      'github_mcp_collection.md', 'gitlab_mcp_collection.md', 'foldable_plain_text_edit.md')
SPECIAL = {
 'doc/dev/architecture.md:9': ('Inaccurate', 'F-P2-011', '141 vs 333 modules'),
 'doc/dev/architecture_audit.md:85': ('Inaccurate', 'F-P3-053', '55 modules >250 LOC; recompute 87 (wc -l over git ls-files pypost/**/*.py), 75 not in FILE_CAPS'),
 'doc/dev/mcp_client_draft_tab.md:839': ('Inaccurate', 'F-P3-053', "'Current snapshot is 1039 / 1165' (:842); tabs_presenter.py is 1,080 lines"),
 'doc/dev/websocket_draft_tab.md:345': ('Inaccurate', 'F-P3-053', "'Current snapshot is 1039 / 1165' (:349); 1,080 lines"),
 'doc/dev/websocket_draft_tab.md:349': ('Inaccurate', 'F-P3-053', 'same as :345'),
 'doc/dev/logging.md:65': ('Inaccurate', 'Covered by PYPOST-1668', '~330 logger calls in 47 modules (2026-07-14) vs 1,383 in 175 now; no current figure next to it'),
 'doc/dev/collection_import.md:1362': ('Unverifiable U-RUNTIME', '-', 'collection count needs a pytest collection run (6 + 4 test functions plus parametrization)'),
 'doc/dev/maintainability_audit.md:208': ('Not a current-state claim', '-', 'past change record (PYPOST-374)'),
 'doc/dev/static_type_checking.md:221': ('Not a current-state claim', '-', 'past verification record (PYPOST-817)'),
 'doc/dev/static_type_checking.md:369': ('Historical (label)', '-', "':363' labels the breakdown 'the original July 2026 snapshot'"),
 'doc/dev/static_type_checking.md:386': ('Historical (label)', '-', 'same label'),
 'doc/dev/setup.md:420': ('Historical (label)', '-', "'As of the PYPOST-690 documentation audit'"),
 'doc/dev/setup.md:376': ('Accurate', '-', 'six-file table :380-385'),
 'doc/dev/setup.md:416': ('Not a count claim', '-', ''),
 'doc/dev/ai_task_artifacts_verification.md:56': ('Inaccurate', 'F-P3-011', '70-dev-docs.md listed as retired'),
 'doc/dev/ai_task_artifacts_verification.md:57': ('Inaccurate', 'F-P2-033', 'rule limited to PYPOST-684-689'),
 'doc/dev/testing.md:1615': ('Inaccurate', 'F-P2-016', 'module deleted'),
 'doc/dev/testing.md:1616': ('Inaccurate', 'F-P2-016', 'module deleted'),
 'doc/dev/testing.md:437': ('Not a current-state claim', '-', 'incident description (PYPOST-1117)'),
 'doc/dev/testing.md:555': ('Not a current-state claim', '-', 'verification result record (PYPOST-1217)'),
 'doc/dev/testing.md:1793': ('Not a current-state claim', '-', 'ticket summary'),
 'doc/dev/testing.md:2180': ('Historical (label)', '-', 'dated checklist (PYPOST-930, 2026-08-01)'),
 'doc/dev/testing.md:824': ('Accurate', '-', 'required false, default 50/0 (examples/collections/jira_mcp.json)'),
 'doc/dev/jira_mcp_project_default.md:122': ('Accurate', '-', 'as testing.md:824'),
 'doc/dev/template_service.md:203': ('Accurate', '-', 'FunctionRegistry.reset (function_registry.py:76) has no callers in pypost/'),
 'doc/dev/logging.md:393': ('Accurate', '-', 'single assertLogs test (tests/test_env_presenter.py:475); allowlist :82'),
 'doc/dev/maintainability_audit.md:132': ('Accurate', '-', 'make lint exit 0 this session'),
 'doc/dev/observability_audit.md:383': ('Accurate', '-', 'historical figure stated with the current one; audit snapshot, code unchanged'),
 'doc/dev/dependencies_audit.md:88': ('Unverifiable U-EXT', '-', 'PyPI state'),
 'doc/dev/github_mcp_collection.md:203': ('Unverifiable U-EXT', '-', 'GitHub API version policy'),
 'doc/dev/github_mcp_collection.md:205': ('Unverifiable U-EXT', '-', ''),
 'doc/dev/github_mcp_collection.md:208': ('Unverifiable U-EXT', '-', ''),
 'examples/README.md:320': ('Unverifiable U-EXT', '-', ''),
 'doc/dev/mcp_client_draft_tab.md:769': ('Not a count claim', '-', ''),
 'doc/dev/solid_audit.md:14': ('Historical (label)', '-', "'audit-era'"),
 'doc/dev/workspace_environment_variable_import.md:301': ('Not a current-state figure', '-', "'As of PYPOST-1427' names the ticket that introduced the behaviour"),
 # gate flags graded by hand
 'doc/dev/setup.md:424': ('Inaccurate', 'F-P2-034', 'CI does not run verify-ai-tasks (test.yml:132-160)'),
 'doc/dev/ai_task_artifacts_verification.md:5': ('Inaccurate', 'F-P2-034', ''),
 'doc/dev/static_type_checking.md:416': ('Inaccurate', 'F-P2-034', "'CI runs make check'; CI runs python -m pytest (test.yml:140)"),
 'doc/dev/mcp_process_isolation.md:952': ('Inaccurate', 'F-P2-034', "'via make check'; test.yml:140"),
 'doc/dev/static_type_checking.md:194': ('Accurate', '-', 'tests/test_mypy_baseline_live.py is not slow-marked; CI pytest runs it'),
 'doc/dev/static_type_checking.md:420': ('Accurate', '-', 'Makefile targets exist'),
 'doc/dev/jira_mcp_live_smoke.md:101': ('Accurate', '-', 'tests/test_mcp_collection_e2e.py runs in CI pytest (not slow)'),
 'doc/dev/dependencies_audit.md:77': ('Accurate', '-', 'Makefile venv-test; CI installs [dev,otel]'),
 'doc/dev/dependencies_audit.md:101': ('Accurate', '-', 'job check-license-inventory (test.yml:379)'),
 'doc/dev/test_audit.md:254': ('Accurate', '-', 'CI omits lint-tests/typecheck (test.yml)'),
 'doc/dev/test_audit.md:255': ('Accurate', '-', 'make-install-smoke runs tests/test_makefile.py (test.yml:284), which is deleted'),
 'doc/dev/setup.md:300': ('Inaccurate', 'F-P3-046', "'lint + fast tests' omits verify-ai-tasks (Makefile:251)"),
 'doc/dev/setup.md:343': ('Inaccurate', 'F-P3-046', ''),
 'doc/dev/setup.md:358': ('Inaccurate', 'F-P3-046', 'four jobs use the composite'),
 'doc/dev/setup.md:437': ('Inaccurate', 'F-P3-046', ''),
 'doc/dev/testing.md:2109': ('Inaccurate', 'F-P3-052', 'four jobs use the composite'),
 'doc/dev/testing.md:2236': ('Inaccurate', 'F-P3-052', 'check-lock-dev uv pinned'),
 'doc/dev/testing.md:2223': ('Inaccurate', 'F-P3-052', 'cache scope'),
 'doc/dev/testing.md:2550': ('Inaccurate', 'F-P3-052', 'baseline 165 vs 195'),
}
gate1 = {(r['doc'], r['line']): r for r in map(json.loads, open('out/s4_gate_pass1.jsonl'))}
res = []
for l in open('out/s4_flags.jsonl'):
    d = json.loads(l)
    key = f"{d['doc']}:{d['line']}"
    base = d['doc'].split('/')[-1]
    if key in SPECIAL:
        v, fid, ev = SPECIAL[key]
    elif d['historical']:
        v, fid, ev = 'Historical (label)', '-', 'S-4 historical label'
    elif d['doc'].startswith('ai-tasks/00-tech-debt'):
        v, fid, ev = 'Historical (ledger)', '-', 'debt ledger row quotes the figure at ticket time'
    elif d['doc'] == 'doc/dev/documentation_audit.md':
        v, fid, ev = 'Inaccurate', 'F-P3-034', 'PYPOST-690 snapshot in present tense'
    elif d['kind'] == 'gate':
        g = gate1[(d['doc'], d['line'])]
        if g['missing']:
            v, fid, ev = 'Not a target claim', '-', f"prose word after 'make': {g['missing']}"
        elif g['ci'] and g['in_wf'] and not all(g['in_wf'].values()):
            v, fid, ev = 'REVIEW', '-', ''
        elif g['ci']:
            v, fid, ev = 'Accurate', '-', 'named targets exist (Makefile); named jobs/scripts present in .github/workflows/test.yml'
        else:
            v, fid, ev = 'Accurate', '-', 'named Make targets exist (Makefile)'
    elif base in AUD:
        v, fid, ev = 'Accurate', '-', AUD_NOTE
    elif base in SCEN:
        v, fid, ev = 'Not a current-state claim', '-', 'test scenario parameter or dated measurement record'
    elif base in NC:
        v, fid, ev = 'Not a count claim', '-', 'row index, line duplication history, or field list'
    elif base == 'solid_audit.md':
        v, fid, ev = 'Not a current-state claim', '-', 'past refresh record naming its ticket'
    elif d['kind'] == 'asof':
        v, fid, ev = 'Not a dated figure', '-', "'currently' describes runtime state; behaviour checked under M-8 where the doc is in the priority set"
    else:
        v, fid, ev = 'REVIEW', '-', ''
    res.append(dict(kind=d['kind'], doc=d['doc'], line=d['line'], verdict=v, finding=fid, evidence=ev))
with open('out/s4_verify.jsonl', 'w') as fh:
    fh.write(''.join(json.dumps(r) + '\n' for r in res))
c = collections.Counter((r['kind'], r['verdict']) for r in res)
for k in sorted(c):
    print(k, c[k])
print('review', [f"{r['doc']}:{r['line']}" for r in res if r['verdict'] == 'REVIEW'])
````

#### G-29 `scan/apply_rework.py`

````python
"""Apply the rework patches (out/patch/*.md) to a copy of 30-audit-report.md. Writes out/30-work.md."""
import sys
P = "/tmp/claude-501/s/111847176385/scratchpad/p1619/out/"
src = sys.argv[1] if len(sys.argv) > 1 else P + "30-report.before-rework.md"
s = open(src).read()


def rd(n):
    return open(P + "patch/" + n).read().rstrip("\n") + "\n"


def between(s, a, b, new):
    i = s.index(a)
    j = s.index(b, i + len(a))
    return s[:i] + new + "\n" + s[j:]


# section 1 through 1.2 (keeps 1.3)
s = between(s, "## 1. Executive Summary", "### 1.3 Jira scope coverage map", rd("s1_new.md"))
s = s.replace("| Scope (1) | Freshness (stale references to removed or renamed code) | `FR-4` | 7, `E-3.2` |",
              "| Scope (1) | Freshness (stale references to removed or renamed code) | `FR-4` | 7, `E-3.2`, `E-8`, `E-9` |")
s = s.replace("| Scope (1) | Accuracy of `doc/dev/` | `FR-3` | 6, `E-3` |",
              "| Scope (1) | Accuracy of `doc/dev/` | `FR-3` | 6, `E-3`, `E-7` |")
s = s.replace("""with a P2 accuracy backlog
in the settings and WebSocket pages. The architecture record is not: the ADR index and the
onboarding architecture guides describe the system as of mid-2026. No finding blocks this audit,
and every pre-existing test failure is NON-BLOCKER.""", """with a P2 accuracy backlog
in the settings and WebSocket pages (the metric-catalog drift is owned by `PYPOST-1667`). The
architecture record is not: the ADR index and the onboarding architecture guides describe the
system as of mid-2026. No finding blocks this audit, and every pre-existing test failure is
NON-BLOCKER.""")
# 2.2 matrix
s = s.replace("| `doc/user/` + `doc/README.md` | 17 | Full (`S-2`, hand-resolved) |",
              "| `doc/user/` + `doc/README.md` | 17 | Full (every line read, `M-5` one claim per occurrence) |")
s = s.replace("| Priority set `31` (targeted, D-2) |", "| Priority set `31` (read in full) |")
# 2.3 scanners
lines = s.split("\n")
out = []
for ln in lines:
    if ln.startswith("| `S-2` `s2_s4_scan.py`, `s2_verify.py`, `s2_resolve.py`"):
        out += rd("s23_rows.md").rstrip("\n").split("\n")
        continue
    if ln.startswith("| `p3_priority.py`, `gen_evidence.py` |"):
        out += rd("s23_tail.md").rstrip("\n").split("\n")
        continue
    out.append(ln)
s = "\n".join(out)
s = s.replace("`scripts/verify_ai_task_artifacts.py:21`–`69`; a byte diff confirmed each copy (`VERBATIM-OK`).",
              "`scripts/verify_ai_task_artifacts.py:21`–`69`; a byte diff confirmed each copy (`VERBATIM-OK`).\n"
              "The scanners added in the rework are read-only too (`guard.git` allows only read-only git).")
# 2.5 + 2.6
s = between(s, "### 2.5 Coverage honesty table", "## 3. Gate Results", rd("s25_new.md") + "\n---\n")
# 5
s = between(s, "## 5. User and Operator Accuracy", "## 6. Developer Documents", rd("s5_new.md") + "\n---\n")
# 6.2
s = between(s, "### 6.2 Narrative verdicts for the priority set", "### 6.3 Agent rules", rd("s62_new.md"))
# 7.1 tail + 7.2
i = s.index("Clearly historical content was not graded: `template_service.md:6`")
j = s.index("### 7.3 Gate and CI claims")
s = s[:i].rstrip("\n") + "\n" + rd("s7_new.md") + "\n" + s[j:]
s = between(s, "### 7.3 Gate and CI claims", "## 8. Completeness", rd("s73_new.md") + "\n---\n")
for n in ["s91", "s103", "s122", "s132", "s14", "s16", "s_appI"]:
    try:
        exec(open(P + "patch/" + n + ".py").read())
    except FileNotFoundError:
        print("skip", n)
open(P + "30-work.md", "w").write(s)
print("ok", s.count("\n"))
````

#### G-30 `scan/oracle_repoint.py`

````python
"""Propose precise oracles for rows that fail verify_oracles.py.

Rules (in order): (1) the claim is a UI string or literal: exact literal match in pypost/ (ellipsis
normalized, '&' mnemonics removed, trailing dots kept), UI files preferred; (2) the claim is a model
field ("key: value", "key (object)", bare field name): class-aware pydantic field location in the
model named by FIELD_CLASS for that document line range. Output: out/oracle_fix_auto.json.
"""
import ast
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
import oracle  # noqa: E402

MODEL_FILES = ["pypost/models/models.py", "pypost/models/websocket.py", "pypost/models/settings.py",
               "pypost/models/library_manifest.py", "pypost/models/response.py", "pypost/models/request.py"]
# (doc, first line, last line) -> candidate classes, in order
FIELD_CLASS = [
    ("doc/user/collections.md", 50, 54, ["Collection"]),
    ("doc/user/collections.md", 55, 62, ["RequestData"]),
    ("doc/user/collections.md", 63, 64, ["Collection"]),
    ("doc/user/collections.md", 65, 72, ["WebSocketConnection"]),
    ("doc/user/collections.md", 73, 115, ["Collection", "RequestData"]),
    ("doc/user/environments.md", 30, 60, ["Environment"]),
    ("doc/user/requests.md", 1, 200, ["RequestData"]),
    ("doc/user/websocket.md", 1, 200, ["WebSocketConnection", "AppSettings"]),
    ("doc/user/settings.md", 1, 200, ["AppSettings"]),
    ("doc/user/scripts.md", 1, 200, ["ResponseData", "RequestData"]),
]


def class_fields():
    idx = collections.defaultdict(dict)
    for p in MODEL_FILES:
        try:
            src = guard.read(p)
        except Exception:
            continue
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.ClassDef):
                for b in n.body:
                    if isinstance(b, ast.AnnAssign) and isinstance(b.target, ast.Name):
                        idx[n.name][b.target.id] = f"{p}:{b.lineno}"
    return idx


COMMON = {"true", "false", "none", "null", "json", "text", "name", "host", "port", "save", "body", "size",
          "list", "dict", "type", "data", "id", "url", "key", "value", "path", "mode", "cancel", "ok", "add",
          "edit", "close", "open", "copy", "delete", "remove", "start", "stop", "send", "yes", "no", "all",
          "status", "error", "result", "headers", "params", "method", "default", "enabled", "string"}


def weak(token):
    """Short or common tokens occur on many unrelated lines: never auto re-pointed, and only
    accepted by verify_oracles.py inside the claim's binding module (oracle_tokens.BIND)."""
    t = token.replace("…", "...").strip().strip("`*\"' ").lower()
    return len(t) <= 4 or t in COMMON


def literal(claim):
    c = claim.replace("…", "...").replace("&", "").strip().strip("`*")
    hits = []
    for s, locs in oracle.strings().items():
        t = s.replace("…", "...").replace("&", "")
        if t == c or t.rstrip(":") == c:
            hits += locs
    ui = [x for x in hits if x.startswith("pypost/ui/")]
    return sorted(ui or hits)[:3]


def main():
    cf = class_fields()
    rows = {(x["doc"], x["line"], x["claim"]): x for x in map(json.loads, open(guard.out_path("oracle_verify.jsonl")))}
    final = {(r["doc"], r["line"], r["claim"]): r for r in map(json.loads, open(guard.out_path("s2v2_final.jsonl")))}
    try:
        out = json.load(open(guard.out_path("oracle_fix_auto.json")))
    except FileNotFoundError:
        out = {}
    for k, v in rows.items():
        if v["status"] != "FAIL" or v["verdict"] != "Accurate":
            continue
        claim = k[2].strip()
        m = re.match(r"^([a-z_]+)(?:\s*:\s*.+|\s*\((?:object|array|list)\))?$", claim)
        if m:
            fld = m.group(1)
            for doc, a, b, classes in FIELD_CLASS:
                if doc == k[0] and a <= k[1] <= b:
                    for c in classes:
                        if fld in cf.get(c, {}):
                            out["|".join(map(str, k))] = {"oracle": [cf[c][fld]], "token": [fld],
                                                         "rule": f"field {c}.{fld}"}
                            break
                    break
            if "|".join(map(str, k)) in out:
                continue
        if len(claim) <= 60 and final[k]["type"] in ("C-7", "C-3", "C-5", "C-9", "C-6") and not weak(claim):
            loc = literal(claim)
            if loc:
                out["|".join(map(str, k))] = {"oracle": loc, "token": [claim.replace("…", "...").replace("&", "")],
                                             "rule": "exact literal"}
    with open(guard.out_path("oracle_fix_auto.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print("auto fixes", len(out), collections.Counter(v["rule"].split()[0] for v in out.values()))


if __name__ == "__main__":
    main()
````

#### G-31 `scan/oracle_tokens.py`

````python
"""Manual oracle re-points and documented equivalents after verify_oracles.py (round 3).

ENTRIES rows: (doc suffix, line, claim prefix, tokens, fix). A row matches a final claim when
the doc equals the suffix (root README.md) or ends with "/" + suffix, the line is equal and the
claim starts with the prefix. `fix` (optional) replaces the oracle list; `tokens` is the code text
that decides the claim (a documented equivalent): verify_oracles.py requires one token at one of
the oracle lines. Absence claims get a command oracle instead (reported as NA, M-6 command form).
Applied by s2v2_resolve.py.
"""
C, U, W, P, D, M = ("pypost/core/", "pypost/ui/", "pypost/ui/widgets/", "pypost/ui/presenters/",
                    "pypost/ui/dialogs/", "pypost/models/")
MSI = C + "mcp_server_impl.py"
JINJA = (["jinja2"], [C + "template_service.py:7"])
WSURL = (['scheme == "ws"'], [C + "websocket_security_policy.py:109"])
MASK = (['hidden_mask = "********"'], [C + "constants.py:4"])
RETARGET = (["track_mcp_active_env_changed()"], [P + "mcp_controls_presenter.py:204-209"])
MCPURL = (['"/mcp"'], [C + "mcp_transport_routes.py:8"])
LOCAL9080 = (["9080", '"/mcp"'], [M + "settings.py:152", M + "settings.py:153", C + "mcp_transport_routes.py:8"])
BADGE = W + "websocket/state_badge.py:33-39"
HB, RC = M + "settings.py:168", M + "settings.py:169"
T = []


def e(doc, line, prefix, tokens, fix=None):
    T.append((doc, line, prefix, list(tokens), fix))


def eg(doc, line, prefix, group):
    e(doc, line, prefix, group[0], group[1])


# README.md
e("README.md", 34, "methods GET", ['"patch"'])
e("README.md", 35, "collections organize", ["requests: list[requestdata]"])
e("README.md", 36, "Request Editor configures", ['"params"', '"headers"', '"body"'])
e("README.md", 37, "response viewer shows", ['qlabel("status: -")', "body_view"])
e("README.md", 38, "environment variables switch", ["_env_selector = qcombobox()"])
e("README.md", 41, "saved requests exposed", ["register_tools"])
e("README.md", 42, "/metrics has request", ["requests_sent_total"])
e("README.md", 57, "Make optional", ['pip install -e ".[dev,otel]"'], ["Makefile:53"])
e("README.md", 69, "make install creates", ["-m venv", "pip install -e"])
e("README.md", 75, "python3 -m venv", ["-m venv"])
e("README.md", 92, "make run starts", ["pypost/main.py"])
e("README.md", 99, "PYTHONPATH=. python", ["pypost/main.py"])
e("README.md", 108, "make test runs", ["run fast test suite"])
e("README.md", 109, "make clean removes", ["rm -rf $(venv)", '-name "__pycache__"'])
# doc/mcp_integration.md
e("mcp_integration.md", 11, "saved requests exposed", ["register_tools"])
e("mcp_integration.md", 26, "top bar shows aggregate", ["{running} running"])
e("mcp_integration.md", 27, "dialog shows each", ['"state"', "status.state"])
eg("mcp_integration.md", 40, "http://127.0.0.1:9080", LOCAL9080)
eg("mcp_integration.md", 70, "switching top-bar", RETARGET)
e("mcp_integration.md", 72, "ports unique", ["unique ports"])
e("mcp_integration.md", 75, "conversion preselects", ["preselects the current legacy environment"])
e("mcp_integration.md", 76, "conversion does not alter", ["does not alter the legacy setting"])
e("mcp_integration.md", 80, "TextContent.text", ['textcontent(type="text", text=output_text)'], [MSI + ":249"])
e("mcp_integration.md", 162, "TextContent.text", ['textcontent(type="text", text=output_text)'], [MSI + ":249"])
e("mcp_integration.md", 88, "str", ["sanitize_body("])
e("mcp_integration.md", 89, "string[]", ["sanitize_logs("])
e("mcp_integration.md", 96, "payload = json.loads", ["json.dumps(payload"], [MSI + ":101"])
e("mcp_integration.md", 97, 'if payload["error"]', ['"error":'])
e("mcp_integration.md", 98, "raise RuntimeError", ['payload["error_message"]'], [MSI + ":96"])
e("mcp_integration.md", 98, "error_message field", ['payload["error_message"]'], [MSI + ":96"])
e("mcp_integration.md", 99, "http_status", ['"status":'])
e("mcp_integration.md", 100, "response_body", ['"body": body'])
e("mcp_integration.md", 101, "script_logs", ['payload["logs"]'])
e("mcp_integration.md", 105, "protocol errors", ['raise valueerror(f"tool {name} not found")'], [MSI + ":156"])
e("mcp_integration.md", 141, "/sse/", ['"/sse"'])
e("mcp_integration.md", 141, "legacy SSE", ["mount(mcp_legacy_sse_mount_path"])
e("mcp_integration.md", 151, "running-row edit", ["_rollback_reconfiguration"])
# doc/prometheus_monitoring.md
PM = "prometheus_monitoring.md"
e(PM, 3, "metrics cover HTTP", ["requests_sent_total"])
e(PM, 4, "metrics stay local", ['mount("/metrics"'])
e(PM, 9, "observability server starts", ["start_server("])
eg(PM, 15, "http://127.0.0.1:9080", LOCAL9080)
eg(PM, 181, "http://127.0.0.1:9080", LOCAL9080)
e(PM, 21, "after saving", ["restart_server("])
e(PM, 43, "rg 'Counter", [], ["rg 'Counter\\(|Histogram\\(|Gauge\\(' pypost/core/metrics_registry.py | wc -l = 67"
                              " (55 Counter + 5 Gauge + 7 Histogram)"])
e(PM, 57, "gui_response_search_actions_total value true", ["str(has_matches).lower()"])
e(PM, 57, "gui_response_search_actions_total value false", ["str(has_matches).lower()"])
eg(PM, 77, "{{", JINJA)
e(PM, 82, "template_expression_render_attempts_total", ["track_template_expression_render_attempt("])
e(PM, 93, "mcp_server_up value", ["1 if ready else 0"], [C + "metrics_registry.py:578"])
e(PM, 93, "mcp_server_up has a production caller", ["set_mcp_server_instance_counts(counts)"])
e(PM, 94, "mcp_server_instances has a production caller", ["set_mcp_server_instance_counts(counts)"])
e(PM, 96, "mcp_active_env_changes_total does not retarget", ["track_mcp_active_env_changed()"],
  [P + "mcp_controls_presenter.py:204-209", C + "metrics_registry.py:433"])
e(PM, 114, "mcp_client_call_tool_total", ["track_mcp_client_call_tool(result)"])
e(PM, 117, "metrics=", ["metrics: metricstrackerprotocol | none = none"], [P + "mcp_client_presenter.py:78"])
e(PM, 118, "TabsPresenter._metrics", ["metrics=self._metrics"], [P + "tabs_presenter.py:347"])
e(PM, 141, "websocket_active_sessions has", ["set_websocket_active_sessions(slots.active_count)"])
e(PM, 145, "websocket_messages_total", ['track_websocket_message("outbound"'])
e(PM, 146, 'kind="binary"', ['hex = "hex"'], [M + "websocket.py:14-17"])
e(PM, 147, "websocket_message_bytes_total", ['track_websocket_message_bytes("outbound"'])
e(PM, 149, "empty accepted message", ["frame.byte_size"])
e(PM, 174, "metrics_path", ['mount("/metrics"'])
e(PM, 188, "troubleshooting", ["metrics_port", "metrics_host"])
# doc/user/README.md
e("user/README.md", 10, "HTTP methods", ['"patch"'])
eg("user/README.md", 11, "ws://", WSURL)
e("user/README.md", 13, "switch environments", ["_env_selector = qcombobox()"])
eg("user/README.md", 14, "{{", JINJA)
eg("user/README.md", 31, "{{", JINJA)
e("user/README.md", 15, "post-response Python", ["scriptexecutor.execute("], [C + "request_service.py:413"])
e("user/README.md", 16, "history and copy", ['render_path="curl"', "history.json"])
e("user/README.md", 17, "MCP Client tab", ["track_mcp_client_call_tool(result)"])
e("user/README.md", 18, "requests and WebSocket", ['qcheckbox("mcp tool")'])
e("user/README.md", 19, "Settings: timeouts", ["request_timeout", "themesetting", "metrics_port"])
# doc/user/builtin-mcp.md
B = "builtin-mcp.md"
e(B, 24, "paired environment copy", ['candidate.variables[key] = ""'], [C + "builtin_collections.py:249-251"])
e(B, 38, "built-in source resolves", ["def resolve_path("], [C + "mcp_server_registry.py:78"])
e(B, 47, "Workspace", ['"workspace"'], [U + "mcp_builtin_collection_copy.py:77", D + "mcp_servers_dialog.py:515"])
e(B, 49, "Collection (copy)", ['(copy)"'])
e(B, 51, "no longer receives", ["no longer receive shipped updates"])
e(B, 61, "Library Manager offers", ['"copy_to_editable"'], [W + "library_manager_panel.py:601"])
# doc/user/collections.md
CO = "collections.md"
e(CO, 10, "save dialog picks", ['add "new collection" option'], [D + "save_dialog.py:43"])
e(CO, 27, "left-click on WebSocket", ['item_type == "websocket"'])
e(CO, 35, "expand/collapse", ["expanded_collections"])
e(CO, 44, "import accepts one object", ["isinstance(data, dict)", "isinstance(data, list)"], [C + "collection_import.py:96-99"])
e(CO, 45, "import accepts several", ["isinstance(data, list)"])
for _l in (47, 125):
    e(CO, _l, "collections/<id>.json", ['f"{collection_id}.json"'], [C + "storage.py:100"])
e(CO, 109, "collections/*.json", ['f"{collection_id}.json"'], [C + "storage.py:100"])
e(CO, 81, "Copy of <name>", ['copy of x'])
e(CO, 84, "summary dialog", ['summary_collections_skipped'], [C + "collection_messages.py:60"])
e(CO, 90, "import prepare runs", ["collectionimportparseworker("], [P + "collection_import_actions.py:610"])
e(CO, 94, "Overwrite replaces", ["importconflictdecision.overwrite"])
eg(CO, 105, "{{host}}", JINJA)
e(CO, 110, "no Postman", [], ["grep -rliE 'postman|insomnia|openapi' pypost = 0 files"])
e(CO, 120, "default export filename", ["suggested_export_filename"])
e(CO, 130, "export with nothing", ["select a collection in the tree to export"])
e(CO, 162, "deleting a collection", ["delete_collection_item("], [P + "collection_tree_actions.py:336"])
# doc/user/environments.md
EN = "environments.md"
e(EN, 9, "add environment", ['button_add = "add"'])
e(EN, 17, "rename via F2", ['"f2"'])
e(EN, 27, "import accepts one environment", ["isinstance(data, list)"])
e(EN, 49, "Copy of <name>", ['copy of {name}'])
e(EN, 52, "import summary dialog", ["summary for the import result dialog"], [C + "environment_import.py:180"])
e(EN, 60, "foreign-key encrypted", ["per-record failures"], [C + "environment_import.py:62"])
e(EN, 73, "export Selected Environment", ['"selected environment"', '"all environments"'], [C + "environment_messages.py:26-27"])
e(EN, 75, "confirm when export", ["export_includes_hidden"])
e(EN, 88, "export includes Hidden", ["env.hidden_keys"])
eg(EN, 103, "{{", JINJA)
eg(EN, 107, "top-bar selection", RETARGET)
eg(EN, 114, "********", MASK)
e(EN, 116, "hidden-derived values masked", ["build_history_safe_fields("])
e(EN, 118, "variable row context menu", ["action_delete"])
e(EN, 123, "only Hidden variables encrypted", ["key in hidden_keys"], [C + "environment_variables_adapter.py:100"])
e(EN, 126, "key sources", ["pypost_env_encryption_key", "os keyring"])
e(EN, 148, "{{ env(API_KEY) }}", ['"env": _env'], [C + "function_registry.py:62"])
e(EN, 151, "variable values can reference", ["def resolve("])
e(EN, 152, "env(...)", ['"env": _env'])
e(EN, 152, "urlencode(...)", ['"urlencode": _urlencode'])
e(EN, 154, "expressions evaluated", ['render_path="curl"', 'render_path: str = "runtime"'])
e(EN, 156, "circular references", ["in visiting", "max_variable_resolution_depth = 32"])
# doc/user/getting-started.md
GS = "getting-started.md"
e(GS, 16, "make install creates", ["-m venv", "pip install -e"])
e(GS, 21, "python3 -m venv", ["-m venv"])
e(GS, 34, "pip install -e .", ["pip install -e"], ["Makefile:53"])
e(GS, 50, "PYTHONPATH=. python", ["pypost/main.py"])
e(GS, 53, "no end-user CLI", ['pypost = "pypost.main:main"', 'pypost-daemon = "pypost.daemon:main"'],
  ["pyproject.toml:47-50"])
e(GS, 66, "Send button", ['("f5"', '("ctrl+return"'])
e(GS, 67, "response pane shows", ['qlabel("status: -")'])
e(GS, 96, "collections/", ['"collections"'])
e(GS, 96, "alert log in data dir", ["user_data_dir"])
eg(GS, 108, "http://<host>:<port>/mcp", MCPURL)
# doc/user/history-and-curl.md
HC = "history-and-curl.md"
e(HC, 5, "history newest first", ["newest-first", "insert(0, entry)"])
e(HC, 16, "Clear All requires", ["confirm_clear_history("])
e(HC, 20, "hidden-derived values redacted", ["build_history_safe_fields("])
e(HC, 32, "cURL includes", ["request.headers.items()", "if request.body"])
e(HC, 33, "cURL merges Params", ["parse_qsl(parsed_url.query)"])
e(HC, 34, "cURL uses JSON wire", ["request.yaml_as_json"])
# doc/user/hotkeys.md
HK = "hotkeys.md"
e(HK, 20, "Ctrl+N opens", ['handle_new_tab("shortcut")'])
for _c in ("Alt+1", "Alt+9"):
    e(HK, 24, _c, ['label="switch to tab 1-9"', 'f"alt+{index}"'], [U + "main_window.py:294-296"])
    e("interface.md", 61, _c, ['label="switch to tab 1-9"', 'f"alt+{index}"'], [U + "main_window.py:294-296"])
e(HK, 41, "WS save rows", ['label="save websocket profile"'])
e(HK, 53, "request-editor shortcuts", ["isinstance(tab, requesttab)"])
e(HK, 80, "Shift+Tab", [], ["grep -rn 'Key_Backtab\\|Shift+Tab' pypost/ui = 0 matches"])
e(HK, 86, "F3", ["returnpressed"], [W + "response_view.py:91"])
e(HK, 87, "Esc", [], ["grep -n 'Key_Escape\\|\"Esc' pypost/ui/widgets/response_view.py = 0 matches"])
# doc/user/interface.md
IF = "interface.md"
e(IF, 9, "menu bar File", ['addmenu("file")', 'addmenu("help")'])
eg(IF, 35, "top-bar environment", RETARGET)
e(IF, 39, "MCP status", ['"mcp servers: {running} running'])
e(IF, 48, "collection tree context menu", ['addaction("rename")', 'addaction("delete'])
e(IF, 57, "protocol picker", ['"http request"', '"websocket"', '"mcp client"'], [W + "new_tab_protocol_picker.py:36-40"])
e(IF, 59, "closing last tab", ['handle_new_tab("last_tab")'])
e(MC := "mcp-client.md", 24, "closing last tab", ['handle_new_tab("last_tab")'])
eg(IF, 77, "ws://", WSURL)
_BL = {"DISCONNECTED": '"idle"', "CONNECTING": '"connecting..."', "CONNECTED": '"open"',
       "CLOSING": '"closing..."', "RECONNECTING": '"reconnecting"'}
for _d, _l, _cs in ((IF, 78, ("DISCONNECTED", "CONNECTING", "CONNECTED")),
                    ("websocket.md", 27, ("DISCONNECTED", "CONNECTING")),
                    ("websocket.md", 28, ("CONNECTED", "CLOSING", "RECONNECTING"))):
    for _c in _cs:
        e(_d, _l, _c, [_BL[_c], '"failed"'], [BADGE])
e(IF, 82, "Stream Inspector", ["_stream_view"])
e(IF, 83, "stream inspector", ["set_direction_filter"])
e(IF, 84, "composer formats", ['"hex"', '"base64"'], [W + "websocket/composer.py:99-102"])
e(IF, 84, "Composer & Messages", ['"messages"', "_composer"])
eg(IF, 96, "{{", JINJA)
e(IF, 99, "Tool browser", ["mcpclienttoolbrowser("])
e(IF, 100, "Invoke column", ["invoke_column"])
e(IF, 101, "result pane shows elapsed", ["self._elapsed"])
# doc/user/mcp-client.md
e(MC, 22, "draft tab titled", ['"new mcp client"'])
e(MC, 26, "saved MCP Client profiles", ['"mcp_client"', 'track_gui_save_action("overwrite")'])
eg(MC, 33, "{{", JINJA)
e(MC, 37, "tool browser shows", ["mcpclienttoolbrowser("])
e(MC, 42, "CONNECTING", ['"connecting"'], [W + "mcp_client/connection_bar.py:27"])
e(MC, 50, "result pane shows output", ["errors plus elapsed time"])
e(MC, 63, 'method: "MCP"', ['"mcp"'])
# doc/user/mcp-tools.md
MT = "mcp-tools.md"
e(MT, 44, "{{ mcp.request", ["mcp\\.request\\."])
e(MT, 47, "parameters table syncs", ["extract_mcp_request_variables"])
e(MT, 49, "env variables not agent-visible", ["without env or hidden secrets", "forbidden = (env_names | hidden)"])
e(MT, 115, "hidden secrets masked", ["sanitize the transcript"])
e(MT, 121, "MCP Servers dialog", ['"add…"', '"edit…"', '"start"', '"stop"', '"tools…"', '"activity…"'],
  [D + "mcp_servers_dialog.py:138-150"])
e(MT, 129, "hidden env vars used", ["without env or hidden secrets", "execution_environment_var"])
# doc/user/requests.md
RQ = "requests.md"
e(RQ, 5, "+ button then", ['handle_new_tab("plus_button")', '"http request"'])
e(RQ, 24, "new empty row", ["setrowcount(self.rowcount() + 1)"], [W + "empty_row_key_value_table.py:40"])
eg(RQ, 25, "{{", JINJA)
e(RQ, 27, "query params applied", ['"params": params'], [C + "http_client.py:191"])
e(RQ, 31, "body formats", ["bodyformat.xml", 'kwargs["data"] = body'], [W + "request_editor.py:57", C + "http_client.py:216"])
e(RQ, 37, "YAML as JSON converts", ["yaml_as_json"])
e(RQ, 39, "body-oriented method", ["track_gui_method_body_autoswitch"])
e(RQ, 52, "new selector row", ["always leave a trailing empty row"], [W + "hidden_fields_table.py:75"])
e(RQ, 56, "selectors saved", ["hidden_response_fields"], [M + "models.py:113"])
e(RQ, 63, "auth.token", ["dotted path (auth.token)"], [C + "field_selector_syntax.py:21"])
e(RQ, 63, "user.secret", ["dotted path (auth.token)"], [C + "field_selector_syntax.py:21"])
e(RQ, 73, "response pane shows", ['qlabel("status: -")'])
e(RQ, 97, "Set Variable", ['addmenu("set variable")'])
e(RQ, 106, "Enter moves", ['_find_next(source="ent'])
e(RQ, 108, "2 of 5", ['f"{current} of {total_label}"'])
e(RQ, 112, "Save creates", ['track_gui_save_action("overwrite")', 'track_gui_save_action("new")'])
# doc/user/scripts.md
SC = "scripts.md"
e(SC, 14, ".json()", ["def json("], [M + "response.py:16"])
e(SC, 29, "token = response.json()", ["def json("], [M + "response.py:16"])
e(SC, 14, ".text", ["def text("], [M + "response.py:21"])
e(SC, 14, ".body", ["body: str"])
e(SC, 14, ".headers", ["headers: dict[str, str]"])
e(SC, 15, ".size", ["size: int"])
e(SC, 19, "pypost.env.set", ["def set(self, key: str, value: any)"], [C + "script_executor.py:27"])
e(SC, 30, "pypost.env.set", ["def set(self, key: str, value: any)"], [C + "script_executor.py:27"])
e(SC, 20, "pypost.env.set persists", ["self._env_modified = true", "updated_variables"],
  [C + "script_executor.py:30", C + "request_service.py:413"])
e(SC, 21, "pypost.env.get", ["def get(self, key: str, default: any = none)"])
e(SC, 22, "pypost.log(message)", ["def log(self, message: any)"])
e(SC, 46, "pypost.log(f", ["def log(self, message: any)"])
e(SC, 24, "print(...)", ["[stdout]"])
e(SC, 24, "[STDOUT]", ["[stdout]"])
eg(SC, 40, "********", MASK)
e(SC, 45, "if response.status_code", ["status_code: int"])
e(SC, 54, "script exception recorded", ["errorcategory.script"])
# doc/user/settings.md
ST = "settings.md"
e(ST, 3, "changes apply after saving", ["restart_server("])
e(ST, 9, "theme system", ['literal["system", "light", "dark"]'])
e(ST, 14, "Confirm before overwrite", ["confirm before overwriting requests"], [W + "settings/request_section.py:26-28"])
e(ST, 18, "retry delay", ["retry delay", "retry backoff"])
e(ST, 22, "alert log default", ["user_data_dir"])
e(ST, 24, "webhook auth header", ["echomode.password"])
for _d, _l, _c in ((ST, 34, "ws_heartbeat_interval_sec"), (ST, 35, "ws_heartbeat_timeout_sec"),
                   ("websocket.md", 102, "ws_heartbeat_interval_sec"), ("websocket.md", 103, "ws_heartbeat_timeout_sec")):
    e(_d, _l, _c, ["ws_default_heartbeat: heartbeatpolicy"], [HB])
for _d, _l, _c in ((ST, 36, "ws_reconnect_max_attempts"), (ST, 37, "ws_reconnect_backoff_base_sec"),
                   (ST, 38, "ws_reconnect_backoff_max_sec"), ("websocket.md", 100, "ws_reconnect_max_attempts"),
                   ("websocket.md", 101, "ws_reconnect_backoff_base_sec"), ("websocket.md", 101, "ws_reconnect_backoff_max_sec")):
    e(_d, _l, _c, ["ws_default_reconnect: reconnectpolicy"], [RC])
e(ST, 50, "saving Settings does not rebind", ["self.metrics.restart_server("], [U + "main_window.py:407"])
e(ST, 52, "changing metrics host/port", ["self.metrics.restart_server("])
eg(ST, 57, "http://<endpoint-host>", MCPURL)
e(ST, 88, "export files contain decrypted", ["serialize_environment_records("])
e(ST, 96, "hidden values masked in logs", ["sanitize_text(", 'hidden_placeholder = "***"'])
# doc/user/templating.md
TP = "templating.md"
e(TP, 14, "cURL copy resolves", ['render_path="curl"'])
e(TP, 17, "{{ ... }}", ['render_path="hover"'])
eg(TP, 18, "********", MASK)
e(TP, 22, "only urlencode", ['"to_int": _to_int'], [C + "function_registry.py:57-66"])
e(TP, 27, "{{ urlencode(query) }}", ['"urlencode": _urlencode'])
e(TP, 34, "{{ md5(urlencode", ['"md5": _md5'])
e(TP, 42, "invalid/unresolved", ["fallback_content_after_render_exception("])
e(TP, 49, "mcp.request params", ["extract_mcp_request_variables"])
# doc/user/websocket.md
WS = "websocket.md"
eg(WS, 4, "ws://", WSURL)
eg(WS, 20, "ws://", WSURL)
e(WS, 15, "draft tab titled", ['"new websocket"'])
e(WS, 17, "ws <name>", ['item_type == "websocket"'])
e(WS, 39, "JSON auto-format", ['"ctrl+shift+f"'])
e(WS, 54, "per-step delay", ["delay_ms"])
e(WS, 71, "word wrap toggle", ['qpushbutton("wrap"', 'qpushbutton("hex"'])
e(WS, 76, "Clear button", ['qpushbutton("clear"'])
e(WS, 92, "drop counter notice", ["_update_drop_notice()"])
e(WS, 94, "connecting beyond limit", ["acquire_result.limit"])
eg(WS, 109, "{{", JINJA)
e(WS, 123, "agents receive bounded", ["track_websocket_probe_duration("])
# doc/user/workflows.md
WF = "workflows.md"
e(WF, 26, "pypost.env.set('auth_token'", ["def set(self, key: str, value: any)"])
e(WF, 38, "{{ mcp.request", ["mcp\\.request\\."])
eg(WF, 43, "http://<host>:<port>/mcp", MCPURL)
e(WF, 58, "History", ['"copy as curl"'])
# examples/README.md
EX = "examples/README.md"
e(EX, 3, "Collection Library", ['schema_version: "1.0.0"'], ["examples/pypost-library.yaml:1"])
e(EX, 7, "Ctrl+Shift+L", [], ["grep -rn 'Ctrl+Shift+L' pypost = 0 matches (main_window.py:226 action has no shortcut)"])
e(EX, 13, "presets never carry tokens", [], ["examples/pypost-library.yaml presets block (:52-62) has no *_token key; tokens are variables only (:22-50)"])
e(EX, 110, "42", ["isinstance(value, int)"])
e(EX, 110, '"42"', ['re.fullmatch(r"[+-]?[0-9]+", value)'])
e(EX, 124, "booleans/floats", ["not isinstance(value, bool)", "raise i"])
e(EX, 144, "fields.parent", ["fields.parent"], ["examples/collections/jira_mcp.json:579"])
e(EX, 161, "jira_batch_create_issues", [],
  ["json.load(examples/collections/jira_mcp.json): no request name normalizes to jira_batch_create_issues (23 requests)"])
e(EX, 193, "token never published", ["without env or hidden secrets"])
for _c in ("group/subgroup/project", "group%2Fsubgroup%2Fproject", "src/app/main.py", "src%2Fapp%2Fmain.py",
           "feature/x", "feature%2Fx"):
    e(EX, 218 if "group" in _c and "%" not in _c else (219 if "group" in _c else 225), _c,
      ['quote(str(value), safe="")', "urlencode("])
for _c in ("a.md", "../x", "..%2Fx"):
    e(EX, 230, _c, ["percent-encoded lookalikes", "whole-segment"], [C + "http_client.py:55-56"])
e(EX, 347, "ci.yml", ["whole-segment", "_assert_no_dot_path_segments"])
e(EX, 293, "GET /user", ['/user"'])
FIX = {}
TOKEN = {}
USED = set()
# Inaccurate rows: the token is the actual code value the oracle line shows instead of the claim.
e(PM, 38, "histograms = MCP tool call", ["= histogram("])
e(HK, 86, "Shift+F3", ["search_prev_btn"], [W + "response_view.py:93"])
_EXP = ["export as json transcript", "export as plain text transcript"]
e(IF, 83, "stream export formats", _EXP)
e(WS, 83, "NDJSON", _EXP)
e(WS, 84, "CSV", _EXP)
e(MT, 113, "probe runs initial message", ["initial_payload"])
e(ST, 75, "Key Identifier", ["kid: str"])
e(WS, 54, "optional sequence stop", ["class websocketsequencestep(basemodel)", "class websocketsequence(basemodel)"])
for _c in ("Text", "Binary", "Ping", "Pong", "Close", "Error"):
    e(WS, 64, _c, ['"kind: all"', '"messages"'])

# ---- Round 4: binding modules. A weak token (<= 4 characters or a common word such as `Save`, `true`,
# `json`, `0`) decides a claim only at a line inside one of these files for that document range.
_RE, _MW, _MH = W + "request_editor.py", U + "main_window.py", U + "main_window_protocol_hotkeys.py"
_SET, _MSD, _RT, _MSI = M + "settings.py", D + "mcp_servers_dialog.py", C + "mcp_transport_routes.py", MSI
BIND = [
    ("README.md", 1, 9999, [_SET, "Makefile", "pyproject.toml", _RE]),
    ("mcp_integration.md", 1, 9999, [_SET, _RE, _MSD, _RT, _MSI, C + "metrics_server.py"]),
    (PM, 1, 9999, [_SET, _MW, _MH, C + "metrics_server.py", P + "mcp_client_presenter.py",
                   C + "websocket_transport_protocol.py"]),
    (B, 1, 9999, [_MSD]),
    (CO, 1, 9999, [_RE, M + "models.py", M + "websocket.py", C + "collection_import.py",
                   C + "environment_messages.py", P + "collection_tree_actions.py", P + "collection_export_actions.py"]),
    (EN, 1, 9999, [C + "environment_messages.py", W + "environments/", M + "models.py", C + "function_registry.py"]),
    (GS, 1, 9999, ["pyproject.toml", "Makefile", _SET, _RE, _MW, _MH, _RT]),
    (HC, 1, 9999, [W + "history_panel.py", C + "curl_generator.py"]),
    (HC, 30, 40, [_RE]),
    (HK, 1, 9999, [_MW, _MH, W + "history_panel.py", W + "code_editor.py"]),
    (IF, 1, 62, [_MW]),
    (IF, 63, 72, [_RE]),
    (IF, 73, 88, [W + "websocket/"]),
    (IF, 89, 108, [W + "mcp_client/", _RE]),
    (IF, 109, 9999, [_MW]),
    (MC, 1, 9999, [W + "mcp_client/", M + "models.py", M + "mcp_client.py", P + "mcp_client_presenter.py"]),
    (MT, 1, 9999, [_RE, _MSD, _SET, _RT, _MSI]),
    (RQ, 1, 9999, [_RE, _MW, _MH, W + "hidden_fields_table.py", _SET, W + "response_mask_controller.py",
                   W + "response_view.py", C + "curl_generator.py"]),
    (SC, 1, 9999, [M + "response.py", C + "script_executor.py", _MSI, _RE]),
    (ST, 1, 9999, [_SET, M + "websocket.py", _MW, U + "styles/style_manager.py", _RT, W + "settings/"]),
    (TP, 1, 9999, [C + "function_registry.py", C + "mcp_secrets_policy.py"]),
    (WS, 1, 9999, [W + "websocket/", _SET, _MW, _MH]),
    (WF, 1, 9999, [_RE, _MW, _MH, _MSD, _RT, C + "metrics_server.py", _SET]),
    (EX, 1, 9999, ["examples/", M + "library_manifest.py", _MSD, _RT]),
]
# ---- Round 4: oracle corrections found by the binding rule and by the coordinator's review.
e("mcp_integration.md", 86, "0", ["status_code == 0", "0"], [MSI + ":67"])
e("mcp_integration.md", 87, "true", ["_tool_result_has_error", "true"], [MSI + ":63-67"])
e("mcp_integration.md", 87, "false", ["_tool_result_has_error", "false"], [MSI + ":63-67"])
e(SC, 10, "json", ["def json("], [M + "response.py:16"])
e(SC, 10, "text", ["def text("], [M + "response.py:21"])
e(SC, 10, "body", ["body: str"], [M + "response.py:12"])
e(CO, 148, "[]", ["list", "[]"], [P + "collection_export_actions.py:114"])
for _l in (13, 33, 55):
    e(B, _l, "Save", ["standardbutton.save"], [_MSD + ":668"])
for _l in (31, 55):
    e(B, _l, "Cancel", ["standardbutton.cancel"], [_MSD + ":668"])
e(EX, 10, "name", ["name: str"], [M + "library_manifest.py:79"])
e(EX, 10, "id", ["id: str"], [M + "library_manifest.py:78"])
e(CO, 81, "Skip", ['button_skip = "skip"'], [C + "environment_messages.py:31"])
e(HC, 11, "Headers", ['"headers:"'], [W + "history_panel.py:174"])
e(HC, 12, "Body", ['"body:"'], [W + "history_panel.py:175"])
for _d, _l in ((MC, 34), (MC, 57), (IF, 96)):
    e(_d, _l, "Headers", ['qlabel("headers"'], [W + "mcp_client/mcp_client_tab.py:99"])
e(WS, 22, "Params", ['"params")'], [W + "websocket/connection_editor.py:117"])
e(WS, 23, "Headers", ['"headers")'], [W + "websocket/connection_editor.py:122"])
e(IF, 79, "Params", ['"params")'], [W + "websocket/connection_editor.py:117"])
e(IF, 79, "Headers", ['"headers")'], [W + "websocket/connection_editor.py:122"])
# Settings ruling (coordinator, round 4): :69 Inaccurate, :71 Accurate with the visible label.
T[:] = [x for x in T if not (x[0] == ST and x[1] in (69, 71))]
e(ST, 69, "Encryption Mode", ["environment encryption at rest:"], [W + "settings/encryption_config_section.py:115"])
e(ST, 71, "Key Source", ["encryption key source:"], [W + "settings/encryption_config_section.py:119"])
_H1, _H9 = _SET + ":140", _SET + ":153"
e("mcp_integration.md", 37, "http://localhost:1080/mcp", ["mcp_port: int = 1080", '"/mcp"'], [_RT + ":8", _SET + ":139"])
for _d, _l, _c in (("mcp_integration.md", 61, "http://127.0.0.1:1080/mcp"), ("mcp_integration.md", 159, "http://127.0.0.1:1080/mcp"),
                   ("mcp_integration.md", 145, "http://127.0.0.1:1080/sse/"), (MT, 82, 'url: "http://127.0.0.1:1080/mcp"')):
    e(_d, _l, _c, ['mcp_host: str = "127.0.0.1"'], [_RT + (":9" if "sse" in _c else ":8"), _SET + ":139", _H1])
for _d, _l in ((PM, 28), (WF, 66)):
    e(_d, _l, "curl -s http://127.0.0.1:9080/metrics", ['metrics_host: str = "127.0.0.1"'],
      [C + "metrics_server.py:165", _SET + ":152", _H9])
e(CO, 77, "id", ["uuid.uuid4()"])
T[:] = [x for x in T if not (x[0] == CO and x[1] == 148 and x[2] == "[]")]
e(CO, 148, "[]", ["list(self._request_manager.get_collections())"], [P + "collection_export_actions.py:114-119"])
e(GS, 68, "Actions → Save", ['qaction("save"'], [_RE + ":113", _RE + ":120"])
e(HK, 80, "Tab", ["qt.key.key_tab"], [W + "code_editor.py:158"])
e(MT, 109, "30s", ["ws_mcp_probe_max_duration_ms: int = 10_000"])
e(ST, 39, "30.0", ["ws_mcp_probe_max_duration_ms: int = 10_000"])
e(RQ, 78, "50 MB", ["max_response_bytes: int = 52_428_800"])
e(WS, 94, "ws_max_concurrent_sessions default 10", ["ws_max_concurrent_sessions: int = 8"])
e(WS, 138, "ws_*", ["ws_max_stream_entries"])
e(RQ, 54, "Delete", ["key_delete"])
for _l in (84, 88, 92):
    e(RQ, _l, '"***"', ['\'"***"\''])
e(TP, 48, "{{ mcp.request.param_name }}", ["mcp\\.request\\."])
e(EX, 338, "ci.yml", ["urlencode(mcp.request.workflow_id)"])
# ---- Round 4 C-9 additions: decisive code text (the stricter key-atom rule needs it stated).
e("README.md", 22, "agent gets context", ['payload["logs"]', '"status":'], [MSI + ":86-91"])
e(B, 27, "the copied environment is independent", ["independent sanitized workspace copy"])
e(CO, 13, "Save As always creates", ['track_gui_save_action("new")'])
e(CO, 121, "export confirmation shows", ["exported collection"])
e(CO, 144, "Export All confirmation", ["collection(s) ({counts}) to:"])
e(EN, 78, "one environment exports", ["exported as one json object"], [C + "environment_export.py:91-95"])
e(HC, 20, "heuristic redaction may mask", ["heuristic redaction"])
e(MC, 21, "tab-bar + button", ['qpushbutton("+")'])
e(MC, 39, "Refresh re-runs list_tools", ["def refresh_requested", "def disconnect_requested"])
e(MC, 51, "hidden secrets stay masked", ["mask secrets in calltoolresult content"])
e(MT, 133, "legacy conversion copies", ["preselects the current legacy environment"])
e(RQ, 107, "Match case makes", ["findcasesensitively"])
e(WS, 45, "sent messages appear", ['direction="out"'])
e(WF, 52, "Activity… shows", ["def _show_activity"])
e(HK, 53, "request-editor shortcuts do nothing", ["current_request_tab(presenter)"])
e(HK, 58, "Help → Hotkeys lists the MCP Client", ["save mcp client profile", "collect_hotkey_rows(root)"])
e(HK, 70, "request-editor shortcuts do nothing", ["current_request_tab(presenter)"])
````

#### G-32 `scan/verify_oracles.py`

````python
"""Check that each oracle path:line (or range) contains the claimed token or a documented equivalent.

Output: out/oracle_verify.jsonl (one row per claim: status PASS/FAIL/NA, reason). Read-only on the repo.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import guard  # noqa: E402
try:
    import oracle_tokens  # noqa: E402
except ImportError:
    oracle_tokens = None

ROOT = "/home/src/"
LOC = re.compile(r"^([\w./-]+\.(?:py|toml|json|yaml|yml|md|cfg|txt)|Makefile|\.github/[\w./-]+):(\d+)(?:[-–](\d+))?")
cache = {}


def lines(p):
    if p not in cache:
        try:
            cache[p] = guard.read(p).split("\n")
        except Exception:
            cache[p] = None
    return cache[p]


def norm(t):
    t = t.replace("…", "...").strip()
    return t


CODEY = re.compile(r"[A-Za-z_][\w.]*[_.\d][\w.]*|[a-z]+[A-Z]\w+|[A-Z][a-z]+[A-Z]\w+|\d{2,}|(?<=\d)/[a-z][\w-]*|^/[a-z][\w-]*")
TOKEN = {}  # (doc, line, claim) -> list of accepted tokens (documented equivalents), filled from decisions


def window(m, L, extra):
    a = int(m.group(2))
    b = int(m.group(3)) if m.group(3) else a
    return "\n".join(L[a - 1:min(b + extra, len(L))]).lower().replace("\u2026", "...").replace("…", "...")


COMMON = {"true", "false", "none", "null", "json", "text", "name", "host", "port", "save", "body", "size",
          "list", "dict", "type", "data", "id", "url", "key", "value", "path", "mode", "cancel", "ok", "add",
          "edit", "close", "open", "copy", "delete", "remove", "start", "stop", "send", "yes", "no", "all",
          "status", "error", "result", "headers", "params", "method", "default", "enabled", "string"}


def weak(token):
    """Same rule as oracle_repoint.weak: short or common tokens."""
    t = token.replace("\u2026", "...").strip().strip("`*\"' ").lower()
    return len(t) <= 4 or t in COMMON


def bound(r, o):
    """True when the oracle file is a binding module for this claim (oracle_tokens.BIND)."""
    f = o.split(":")[0]
    for sfx, a, b, paths in getattr(oracle_tokens, "BIND", []):
        d = r["doc"]
        if (d == sfx or (sfx != "README.md" and d.endswith("/" + sfx))) and a <= r["line"] <= b:
            if any(f == x or (x.endswith("/") and f.startswith(x)) for x in paths):
                return True
    return False


def hit(tok, t0, r, o):
    """A token decides a claim at an oracle line. Weak tokens (<= 4 characters or common words)
    must match as a whole word and only inside the claim's binding module."""
    if tok not in t0:
        return False
    if not weak(tok):
        return True
    return bool(re.search(r"(?<![\w])" + re.escape(tok) + r"(?![\w])", t0)) and bound(r, o)


def check(r):
    if r["verdict"] == "Unverifiable":
        return "NA", "no oracle (Unverifiable)"
    locs = [o for o in r.get("oracle") or [] if LOC.match(o)]
    if not locs:
        return "NA", "non-line oracle: " + "; ".join(r.get("oracle") or [])
    texts = []
    for o in locs:
        m = LOC.match(o)
        L = lines(m.group(1))
        if L is None:
            return "FAIL", "missing file " + m.group(1)
        if int(m.group(2)) > len(L):
            return "FAIL", "line out of range " + o
        texts.append((o, window(m, L, 0), window(m, L, 3)))
    c = norm(r["claim"])
    key = (r["doc"], r["line"], r["claim"])
    if r.get("token") and key not in TOKEN:
        TOKEN[key] = r["token"]
    if key in TOKEN:
        toks = [t.lower() for t in TOKEN[key]]
        for o, t0, t3 in texts:
            if any(hit(t, t0, r, o) for t in toks):
                return "PASS", "documented equivalent " + repr(TOKEN[key]) + " at " + o
        return "FAIL", f"documented token {TOKEN[key]!r} not in {locs}"
    if r["type"] == "C-8":
        return "NA", "count: recomputed by the command in the note; oracle names the counted source " + locs[0]
    if r.get("source") == "metric-row":
        name = c.split()[0].lower()
        rest = c[len(name):].strip()
        if rest == "exists" or rest.startswith("type "):
            for o, t0, t3 in texts:
                if f'"{name}"' in t3 and (rest == "exists" or rest.split()[1].lower() + "(" in t3):
                    return "PASS", "metric constructor " + o
            return "FAIL", f"constructor for {name} not at {locs}"
        if rest.startswith("labels"):
            labs = [x.strip(" `'\"[]") for x in rest[6:].split(",") if x.strip(" `'\"[]—-")]
            for o, t0, t3 in texts:
                if all(f'"{x.lower()}"' in t3 for x in labs) and (labs or "registry" in t3 or ")" in t3):
                    return "PASS", "labelnames " + o
            return "FAIL", f"labels {labs} not at {locs}"
        if rest.startswith("has a production caller"):
            for o, t0, t3 in texts:
                if "metrics_registry.py" not in o and ("track" in t0 or ".inc(" in t0 or ".observe(" in t0 or ".set(" in t0):
                    return "PASS", "call site " + o
            if r["verdict"] == "Inaccurate":
                return "PASS", "absence: definition " + locs[0]
            return "FAIL", f"no call site in {locs}"
        mv = re.match(r"value (\S+)", rest)
        if mv:
            v = mv.group(1).lower()
            if r["verdict"] == "Inaccurate":
                return "PASS", "absence: emission sites " + "; ".join(locs)
            for o, t0, t3 in texts:
                if v in t0:
                    return "PASS", "value literal " + o
            return "FAIL", f"value {v} not at {locs}"
    exact = c.strip("`*\"' ").lower()
    exact = re.sub(r"\.\.\.$", "...", exact)
    parts = [x.strip() for x in re.split(r"\s*(?:→|->)\s*", exact) if x.strip()]
    def trim(x):
        return x[:-1] if x.endswith(".") and not x.endswith("...") else x
    cands = {exact, trim(exact)} | ({trim(parts[-1])} if parts else set())
    mk = re.match(r"^make ([\w-]+)$", exact)
    if mk:
        cands.add(mk.group(1) + ":")
    for o, t0, t3 in texts:
        if any(x and hit(x, t0, r, o) for x in cands):
            return "PASS", "exact " + o
    # Documented equivalent 1: MCP tool names are normalize_mcp_tool_name(request name)
    # (pypost/core/mcp_tool_contract.py:124-126), so the oracle is the request "name" line.
    for o, t0, t3 in texts:
        mn = re.search(r'"name":\s*"([^"]+)"', t0)
        if mn and "".join(ch if ch.isalnum() else "_" for ch in mn.group(1).lower()) == exact:
            return "PASS", "normalized tool name of request " + repr(mn.group(1)) + " at " + o
    # Documented equivalent 2: Qt key names (Enter = Return, Esc = Escape).
    qk = exact.replace("ctrl+enter", "ctrl+return").replace("esc", "escape") if "+" in exact or exact == "esc" else None
    if qk:
        for o, t0, t3 in texts:
            if qk in t0 or (exact == "esc" and ("key_escape" in t0 or '"escape"' in t0)):
                return "PASS", "Qt key name " + repr(qk) + " at " + o
    if r["verdict"] == "Inaccurate":
        natoms = {a.lower().strip(".") for a in CODEY.findall(r.get("note") or "")} | \
            {q.lower() for q in re.findall(r"'([^']{2,})'", r.get("note") or "")}
        if any(hit(a, t0, r, o) for a in natoms for o, t0, t3 in texts):
            return "PASS", "Inaccurate: oracle shows the value named in the note " + locs[0]
    atoms = {a.lower().strip(".") for a in CODEY.findall(c.replace("...", " "))}
    atoms = {a for a in atoms if re.search(r"[_.\d/]", a) or a.isdigit()}
    note = r.get("note") or ""
    natoms = {a.lower().strip(".") for a in CODEY.findall(note.replace("...", " "))}
    natoms = {a for a in natoms if re.search(r"[_.\d/(]", a) and len(a) > 3}
    natoms |= {q.lower() for q in re.findall(r"['\"`]([^'\"`]{3,})['\"`]", note)}
    # Every key atom must be found (at one of the oracle lines); a single matching atom is not enough.
    for label, pool in (("key atoms", atoms), ("note equivalent", natoms if not atoms else set())):
        if pool and all(any(hit(a, t0, r, o) for o, t0, t3 in texts) for a in pool):
            return "PASS", label + " (all) " + repr(sorted(pool))[:120]
    return "FAIL", f"claim {c!r} not at {locs}"


def main():
    if oracle_tokens:
        TOKEN.update(oracle_tokens.TOKEN)
    rows = [json.loads(x) for x in open(guard.out_path("s2v2_final.jsonl"))]
    out = []
    for r in rows:
        st, why = check(r)
        out.append({"doc": r["doc"], "line": r["line"], "type": r["type"], "claim": r["claim"],
                    "verdict": r["verdict"], "status": st, "why": why, "oracle": r.get("oracle")})
    with open(guard.out_path("oracle_verify.jsonl"), "w") as fh:
        for x in out:
            fh.write(json.dumps(x) + "\n")
    import collections
    print(collections.Counter(x["status"] for x in out))


if __name__ == "__main__":
    main()
````

#### G-33 `scan/s5_gen.py`

````python
"""Regenerate the section 5.1/5.2 tables and the rejected-candidate line in out/patch/s5_new.md
from out/s2v2_final.jsonl and out/s2v2_rejected.jsonl (round 3)."""
import collections, json, re

F = [json.loads(x) for x in open("out/s2v2_final.jsonl")]
R = [json.loads(x) for x in open("out/s2v2_rejected.jsonl")]
V = ("Accurate", "Inaccurate", "Unverifiable")


def n(x):
    return f"{x:,}"


def pct(i, t):
    return f"{100 * i / t:.1f}%" if t else "0.0%"


docs = collections.defaultdict(collections.Counter)
types = collections.defaultdict(collections.Counter)
for r in F:
    docs[r["doc"]][r["verdict"]] += 1
    types[r["type"]][r["verdict"]] += 1
tot = collections.Counter(r["verdict"] for r in F)
T = len(F)
rows = ["| Document | Claims | Accurate | Inaccurate | Unverifiable | Inaccurate share |",
        "| --- | ---: | ---: | ---: | ---: | ---: |"]
order = sorted(docs, key=lambda d: (0 if d == "README.md" else 1 if d == "doc/README.md" else
                                    2 if d.startswith("doc/") and "/user/" not in d else
                                    3 if "/user/" in d else 4, d))
for d in order:
    c = docs[d]
    s = sum(c.values())
    rows.append(f"| `{d}` | {n(s)} | {n(c['Accurate'])} | {c['Inaccurate']} | {c['Unverifiable']} | "
                f"{pct(c['Inaccurate'], s)} |")
ver = T - tot["Unverifiable"]
rows.append(f"| **Total (`{len(docs)}` files)** | **{n(T)}** | **{n(tot['Accurate'])}** | **{tot['Inaccurate']}** | "
            f"**{tot['Unverifiable']}** | **{pct(tot['Inaccurate'], T)}** (`{pct(tot['Inaccurate'], ver)}` of verifiable) |")
t51 = "\n".join(rows)
names = {"C-1": "command or target", "C-2": "path", "C-3": "settings key or value", "C-4": "metric or endpoint",
         "C-5": "MCP transport, port, tool", "C-6": "limit or threshold", "C-7": "menu, dialog, hotkey",
         "C-8": "count", "C-9": "behavior"}
rows = ["| Type | Claims | Accurate | Inaccurate | Unverifiable |", "| --- | ---: | ---: | ---: | ---: |"]
for k in sorted(types):
    c = types[k]
    rows.append(f"| `{k}` {names[k]} | {n(sum(c.values()))} | {n(c['Accurate'])} | {c['Inaccurate']} | {c['Unverifiable']} |")
rows.append(f"| **Total** | **{n(T)}** | **{n(tot['Accurate'])}** | **{tot['Inaccurate']}** | **{tot['Unverifiable']}** |")
t52 = "\n".join(rows)
rc = collections.Counter(r["verdict"][2:] for r in R)
rej = (f"Rejected candidates (`M-5`, `E-2.1`): `{len(R)}` (`not a claim` `{rc['not a claim']}`, "
       f"`duplicate span` `{rc['duplicate span']}`,\n`example placeholder` `{rc['example placeholder']}`, "
       f"`external fact` `{rc['external fact']}`).")
p = "out/patch/s5_new.md"
s = open(p).read()
s = re.sub(r"\| Document \| Claims.*?\n(?=\n)", t51 + "\n", s, count=1, flags=re.S)
s = re.sub(r"\| Type \| Claims.*?\n(?=\n)", t52 + "\n", s, count=1, flags=re.S)
s = re.sub(r"Rejected candidates \(`M-5`, `E-2.1`\):.*?\)\.", rej, s, count=1, flags=re.S)
open(p, "w").write(s)
print(T, dict(tot), len(R), dict(rc), "reading", sum(1 for r in F if r.get("source") == "reading"))
````

#### G-34 `scan/dumpfail.py`

````python
import json, re
G = '/home/src/'
def txt(o):
    m = re.match(r'^(.+?):(\d+)(?:[-–](\d+))?$', o)
    if not m:
        return o[:60]
    L = open(G + m.group(1)).read().split('\n')
    return m.group(1).split('/')[-1] + ':' + m.group(2) + ' ' + L[int(m.group(2)) - 1].strip()[:75]
n = 0
for l in open('out/oracle_verify.jsonl'):
    x = json.loads(l)
    if x['status'] != 'FAIL':
        continue
    n += 1
    print(f"{x['doc'].split('/')[-1]}:{x['line']}|{x['claim'][:55]} => " + ' || '.join(txt(o) for o in (x['oracle'] or [])[:2]))
````

### H. Exact commands

Repository commands (all from `/home/src`):

```bash
td-log run test --task PYPOST-1619 -- make test
# gates.sh: once each
for t in help lint lint-docs check-docs-links typecheck verify-ai-tasks \
    check-baseline-metrics check-mcp-fixtures check-ci-duration-evidence; do
  td-log run test --task PYPOST-1619 -- make $t
done
# flake_runs.sh: one re-run per failing file, for example
td-log run test --task PYPOST-1619 -- make test PYTEST_ARGS="tests/test_env_dialog.py"
td-log run test --task PYPOST-1619 -- make test \
  PYTEST_ARGS="tests/test_collection_import_profile.py::test_plan_collection_import_large_dataset_performance tests/test_collection_import_profile.py::test_plan_collection_import_conflict_matrix_profile"
# final validation
td-log run test --task PYPOST-1619 -- make lint
td-log run test --task PYPOST-1619 -- make verify-ai-tasks
git --no-optional-locks status --porcelain
```

Scanners (from `/tmp/claude-501/s/111847176385/scratchpad/p1619/`):

```bash
python3 -I -B scan/make_fixtures.py
python3 -I -B scan/s1_inventory.py /home/src
python3 -I -B scan/s5_lint.py /home/src
python3 -I -B scan/s5_lint.py --files out/fixtures/*.md          # SC-5
python3 -I -B scan/s6_links.py /home/src
python3 -I -B scan/s6_links.py --fixture out/fixtures/links.md doc/dev/_fixture_links.md  # SC-6
python3 -I -B scan/s7_shapes.py /home/src
python3 -I -B scan/s3_refs.py /home/src
python3 -I -B scan/s3_confirm.py /home/src
python3 -I -B scan/s2_s4_scan.py /home/src
python3 -I -B scan/s2_verify.py /home/src
python3 -I -B scan/s2_resolve.py /home/src
python3 -I -B scan/s8_history.py /home/src
python3 -I -B scan/p3_priority.py /home/src
python3 -I -B scan/gen_evidence.py /home/src
# rework (2026-12-08)
python3 -I -B scan/s2v2_extract.py
python3 -I -B scan/s2v2_prom.py
python3 -I -B scan/s2v2_resolve.py                 # applies s2v2_decisions.py, validates oracles
python3 -I -B scan/verify_oracles.py               # oracle line holds the claimed token
python3 -I -B scan/oracle_repoint.py               # exact-literal and field re-points
python3 -I -B scan/s2v2_resolve.py                 # applies re-points and oracle_tokens.py
python3 -I -B scan/verify_oracles.py               # 1,557 PASS, 205 NA, 0 FAIL
python3 -I -B scan/dumpfail.py                     # lists FAIL rows (none)
python3 -I -B scan/s5_gen.py                       # section 5.1/5.2 tables
python3 -I -B scan/tscan.py doc/dev/testing.md
python3 -I -B scan/m11.py
python3 -I -B scan/s4_gate.py
python3 -I -B scan/s4_verify.py
python3 -I -B scan/gen_evidence.py
python3 -I -B scan/apply_rework.py                # report sections from out/patch/
```

Read-only inspection used throughout: `git --no-optional-locks` `ls-files`, `log`, `show`,
`grep`, `ls-tree`, `check-ignore`; `grep`, `sed -n`, `wc`, `awk` on tracked files.

### I. Jira query ledger

No row was run in Step 4. The orchestrator ran every row in Step 7 (2026-12-08); "Result" records
the outcome, and no result is provisional any more. Dedupe rows (`J-31`–`J-83`) returned only
code and test issues, sibling audit keys (`PYPOST-1621`–`PYPOST-1693`), and the doc-adjacent keys
named in the rows; the decision for each doc-adjacent key is in [60-tech-debt.md](60-tech-debt.md).

| Row | Kind | Query | Purpose | IDs | Result |
| --- | --- | --- | --- | --- | --- |
| `J-01` | failing-test | `text ~ "test_explicit_packages_cover_application_tree_and_examples"`, then `text ~ "test_bundled_examples_packaging"` | confirm `PYPOST-1474` | triage | `PYPOST-1474` To Do; summary matches (packaging and install seed); mapping confirmed |
| `J-02` | failing-test | `text ~ "test_committed_seed_covers_independent_source_inventory"`, then `text ~ "test_makefile_install_seed_contract"` | confirm `PYPOST-1474` | triage | `PYPOST-1474` To Do; mapping confirmed |
| `J-03` | failing-test | `text ~ "test_repro_check_lock_dev_detects_no_drift"`, then `text ~ "test_lockfile_verification"` | confirm `PYPOST-1567` | triage | `PYPOST-1567` To Do (`check-lock-dev` drift); mapping confirmed |
| `J-04` | failing-test | `text ~ "test_markdown_snapshot_matches_current_metrics"`, then `text ~ "test_solid_audit_baseline"` | confirm `PYPOST-1554`; `R-P3-004` residual | triage, 12.2 | `PYPOST-1554` To Do (SOLID snapshot); mapping and `R-P3-004` Covered confirmed |
| `J-05` | failing-test | `text ~ "test_dialog_audit_report_has_full_discovery_and_coherent_aggregates"`, then `text ~ "test_pypost_1077_verification_artifacts"` | confirm `PYPOST-1554` | triage | `PYPOST-1554` To Do; mapping confirmed |
| `J-06` | failing-test | `text ~ "test_live_report_inventory_loc_matches_discovery"`, then `text ~ "test_pypost_1287_failing_repro"` | confirm `PYPOST-1554` | triage | `PYPOST-1554` To Do; mapping confirmed |
| `J-07` | failing-test | `text ~ "test_env_dialog"` | confirm `PYPOST-1636` | triage | `PYPOST-1636` To Do (native Qt crashes); mapping confirmed |
| `J-08` | failing-test | `text ~ "test_tabs_presenter_response_display"` | confirm `PYPOST-1636` | triage | `PYPOST-1636` To Do; mapping confirmed |
| `J-09` | failing-test | `text ~ "test_enter_key_finds_next_match"`, then `text ~ "test_response_search_flow_integration"` | confirm `PYPOST-1636` | triage | `PYPOST-1636` To Do; mapping confirmed |
| `J-10` | failing-test | `text ~ "test_model_setData_invalid_then_valid_updates_roles"`, then `text ~ "test_hidden_fields_syntax_validation_repro"` | confirm `PYPOST-1566` | triage | `PYPOST-1566` To Do (`ToolTipRole` wording); mapping confirmed |
| `J-11` | failing-test | `text ~ "test_initial_start_failure_does_not_trigger_auto_restart"`, then `text ~ "test_mcp_process_autorestart_repro"` | confirm `PYPOST-1553` | triage | `PYPOST-1553` To Do (autorestart initial-start port); mapping confirmed |
| `J-12` | failing-test | `text ~ "test_process_reconfigure_rejects_candidate_and_restores_service"`, then `text ~ "test_mcp_process_reconfigure_repro"` | confirm `PYPOST-1552` | triage | `PYPOST-1552` To Do (reconfigure port-bind flake); mapping confirmed |
| `J-13` | failing-test | `text ~ "test_hard_memory_limit_escalates_and_terminates_runaway_worker"`, then `text ~ "test_mcp_process_resource_limits_repro"` | confirm `PYPOST-1639` | triage | `PYPOST-1639` To Do (MCP process stress and isolation); mapping confirmed, no longer provisional |
| `J-14` | failing-test | `text ~ "test_plan_collection_import_large_dataset_performance"`, `text ~ "test_plan_collection_import_conflict_matrix_profile"`, then `text ~ "test_collection_import_profile"` | `FT-1`: find an open key or create `TD-12` | triage | Already ticketed: `PYPOST-1338` (large-dataset performance node) and `PYPOST-1318` (conflict-matrix profile node), both To Do; no new issue, `TD-12` dropped |
| `J-15`–`J-26` | status | `key in (PYPOST-765, …, PYPOST-776)` (one row per key) | Jira status column of 12.2 | 12.2 | All twelve Done; 12.2 Jira status column filled |
| `J-27` | status | `key in (PYPOST-1474, PYPOST-1567, PYPOST-1554, PYPOST-1636, PYPOST-1566, PYPOST-1553, PYPOST-1552, PYPOST-1639)` | still open | triage | All eight To Do |
| `J-28` | status | `key in (PYPOST-1657, PYPOST-1667, PYPOST-1668, PYPOST-1679, PYPOST-1687, PYPOST-1689)` | doc-drift keys: cross-reference only | 13.2 | All six To Do; `PYPOST-1657`, `1667`, `1668` Covered confirmed; `1679`, `1687`, `1689` coordination only |
| `J-29` | status | `key in (PYPOST-1628, PYPOST-1629, PYPOST-1631, PYPOST-1635, PYPOST-1627, PYPOST-1632)` | coordination keys open (`PYPOST-1627`, `PYPOST-1632`: code-only partial cover of `F-P2-035`, `F-P2-037`) | 13.1, 13.2 | All six To Do; `1628`, `1629`, `1631` code-only (`DI-9`–`DI-12` Partly covered confirmed); `1627`, `1632` code-only partial cover |
| `J-30` | status | `key = PYPOST-1612` | epic open for Phase D | 15 | `PYPOST-1612` To Do (open); Phase D parent |
| `J-31` | dedupe | `project = PYPOST AND statusCategory != Done AND text ~ "doc/adr"`, then `text ~ "ADR"` | `F-P1-003`–`F-P1-012`, `F-P2-022`–`F-P2-025`, `F-P3-005` | `TD-1`, `TD-2` | No open owner of an ADR record or the ADR index → New |
| `J-32` | dedupe | `… AND text ~ "Library Manager"`, then `text ~ "libraries.md"` | `F-P1-001`, `F-P2-038` | `TD-3` | No open owner of a User Guide page → New |
| `J-33` | dedupe | `… AND text ~ "daemon"` with `text ~ "doc/user"` | `F-P2-008` | `TD-3` | No open owner; `PYPOST-1622` (composition, code) coordination only → New |
| `J-34` | dedupe | `… AND text ~ "builtin-mcp.md"`, then `text ~ "builtin-mcp"` | `F-P2-009`, `F-P3-009` | `TD-3` | No open owner → New |
| `J-35` | dedupe | `… AND text ~ "doc/user/settings.md"`, then `text ~ "settings.md"` | `F-P2-001`, `F-P2-002`, `F-P2-040` | `TD-4` | No open owner → New |
| `J-36` | dedupe | `… AND text ~ "git_library_service.md"`; `key = PYPOST-1628` (read description and acceptance criteria) | `F-P2-018` (`DI-9`), `F-P3-045` | `TD-10`, `TD-9` | No doc owner; `PYPOST-1628` To Do, code only → Partly covered |
| `J-37` | dedupe | `… AND text ~ "library_manifest_and_overlay.md"`; `key = PYPOST-1629` | `F-P2-019` (`DI-10`) | `TD-10` | No doc owner; `PYPOST-1629` To Do, code only → Partly covered |
| `J-38` | dedupe | `… AND text ~ "mcp_proxy.md"`, `text ~ "mcp_trust_model.md"`; `key = PYPOST-1631` | `F-P2-020`, `F-P2-021`, `F-P2-036` | `TD-10` | No doc owner; `PYPOST-1631` To Do, code only → Partly covered; `PYPOST-1670` (proxy end-to-end tests) coordination only |
| `J-39` | dedupe | `… AND text ~ "doc/user/websocket.md"`, then `text ~ "websocket.md"` | `F-P2-003` | `TD-4` | No open owner → New |
| `J-40` | dedupe | `… AND text ~ "doc/user/mcp-tools.md"`, then `text ~ "mcp-tools.md"` | `F-P2-004` | `TD-4` | No open owner → New |
| `J-41` | dedupe | `… AND text ~ "doc/user/interface.md"`, then `text ~ "interface.md"` | `F-P2-005` | `TD-4` | No open owner → New |
| `J-42` | dedupe | `… AND text ~ "doc/user/hotkeys.md"`, then `text ~ "hotkeys.md"` | `F-P2-006` | `TD-4` | No open owner → New |
| `J-43` | dedupe | `… AND text ~ "doc/user/templating.md"`, then `text ~ "templating.md"` | `F-P2-007` | `TD-4` | No open owner → New |
| `J-44` | dedupe | `… AND text ~ "doc/user/environments.md"`, then `text ~ "environments.md"` | `F-P3-001`, `F-P3-055` | `TD-4` | No open owner → New |
| `J-45` | dedupe | `… AND text ~ "doc/mcp_integration.md"`, then `text ~ "mcp_integration.md"` | `F-P3-002`, `F-P2-015` and `F-P3-051` (dev page) | `TD-4`, `TD-9` | No open owner; `PYPOST-1098` (dev guide `model_post_init` note) same file, unrelated → New |
| `J-46` | dedupe | `… AND text ~ "examples/README.md"` | `F-P2-038`, `F-P3-027`, `F-P3-054` | `TD-3`, `TD-7`, `TD-4` | No open owner; `PYPOST-1341`, `PYPOST-1344` change the "Explicit gaps" claims (coordination) → New |
| `J-47` | dedupe | `… AND text ~ "doc/dev/README.md"`, then `text ~ "table of contents"` | `F-P2-010` | `TD-8` | No open owner of the `doc/dev/` TOC → New |
| `J-48` | dedupe | `… AND text ~ "doc/dev/architecture.md"`, then `text ~ "architecture.md"` | `F-P2-011` (`DI-6`), `F-P2-035` | `TD-8`, `TD-10` | No doc owner; `PYPOST-1627` code only → `F-P2-035` Partly covered; `F-P2-011` New |
| `J-49` | dedupe | `… AND text ~ "presenter_architecture.md"`, then `text ~ "HistoryPresenter"` | `F-P2-012` (`DI-7`) | `TD-8` | No open owner → New |
| `J-50` | dedupe | `… AND text ~ "testability.md"`, then `text ~ "mcp_registry"` | `F-P2-013` (`DI-8`) | `TD-8` | No open owner; `PYPOST-1622` (composition) coordination only → New |
| `J-51` | dedupe | `… AND text ~ "websocket_architecture.md"` | `F-P2-014` | `TD-8` | No open owner; `PYPOST-1665` (WebSocket counters wire or drop) coordination only → New |
| `J-52` | dedupe | `… AND text ~ "daemon.md"` | `F-P3-031` | `TD-8` | No open owner; `PYPOST-1633` (stdio fields), `PYPOST-1622` coordination only → New |
| `J-53` | dedupe | `… AND text ~ "doc/dev/testing.md"`, then `text ~ "testing.md"` | `F-P2-015`, `F-P2-016`, `F-P2-026`, `F-P3-032`, `F-P3-052` | `TD-9`, `TD-5` | No open owner; `PYPOST-1488` (timer wording), `PYPOST-1307` (dialog inventory commands) coordination only → New |
| `J-54` | dedupe | `… AND text ~ "core/qt/metrics.py"`, then `text ~ "core/metrics.py"` | `F-P2-015` | `TD-9` | No open owner → New |
| `J-55` | dedupe | `… AND text ~ "test_makefile.py"` | `F-P2-016` | `TD-9` | No open owner → New |
| `J-56` | dedupe | `… AND text ~ "solid_audit.md"` | `F-P3-004`, `F-P3-008`, `F-P3-039` | `TD-9` | No open owner; `PYPOST-1309` (dialog re-audit), `PYPOST-1307`, `PYPOST-1554` coordination only → New |
| `J-57` | dedupe | `… AND text ~ "security_audit.md"`, then `text ~ "architecture_audit.md"`, `text ~ "draft_tab.md"` | `F-P2-017`, `F-P3-010`, `F-P3-053` | `TD-9` | No open owner → New |
| `J-58` | dedupe | `… AND text ~ "template_expression_functions.md"` | `F-P2-017` | `TD-9` | No open owner → New |
| `J-59` | dedupe | `… AND text ~ "predefined_collection_library.md"` | `F-P2-017`, `F-P2-010` | `TD-9` | No open owner → New |
| `J-60` | dedupe | `… AND text ~ "doc/dev/setup.md"`, then `text ~ "setup.md"` | `F-P1-002`, `F-P2-034`, `F-P3-012`, `F-P3-046` | `TD-5`, `TD-11` | No open owner → New |
| `J-61` | dedupe | `… AND text ~ "AGENTS.md"` | `F-P1-002`, `F-P3-028` | `TD-5` | No open owner → New |
| `J-62` | dedupe | `… AND text ~ ".cursor"`, then `text ~ ".claude/skills"` | `F-P2-026` | `TD-5` | No open owner → New |
| `J-63` | dedupe | `… AND text ~ "tech_debt_jira_sync.md"`, then `text ~ "tech_debt_inventory.md"` | `F-P2-026`, `F-P3-033` | `TD-5`, `TD-11` | No open owner → New |
| `J-64` | dedupe | `… AND text ~ "user_guide.md"` | `F-P2-026`, `F-P3-049` | `TD-5`, `TD-3` | No open owner → New |
| `J-65` | dedupe | `… AND text ~ "licensing.md"` | `F-P2-027` | `TD-6` | No open owner → New |
| `J-66` | dedupe | `… AND text ~ "file://"` | `F-P2-030` | `TD-6` | No open owner of `file://` links → New |
| `J-67` | dedupe | `… AND text ~ "lint_user_docs"`, then `text ~ "check_user_docs_links"` | `F-P2-031`, `F-P3-013`–`F-P3-030` | `TD-6`, `TD-7` | No open owner of the Markdown gates (`PYPOST-1635` is a different gate) → New |
| `J-68` | dedupe | `… AND text ~ "prometheus_monitoring.md"` | `F-P2-029`, `F-P3-024` (overlap with `PYPOST-1667`) | `TD-6` | `PYPOST-1667` To Do (`31` claims Covered); `PYPOST-1665`, `PYPOST-1692` coordination only; `F-P2-029` coordination only (`TD-6`) |
| `J-69` | dedupe | `… AND text ~ "mcp_process_isolation.md"`, then `text ~ "jira_mcp_path_freshness.md"` | `F-P2-028`, `F-P2-034`, `F-P3-032`, `F-P3-050` | `TD-6`, `TD-11`, `TD-9` | No open owner → New |
| `J-70` | dedupe | `… AND text ~ "verify_ai_task_artifacts"`, then `text ~ "verify-ai-tasks"` | `F-P2-032`–`F-P2-034` | `TD-11` | No open owner of `verify-ai-tasks` drift → New |
| `J-71` | dedupe | `… AND text ~ "ai_task_artifacts_verification.md"` | `F-P2-034`, `F-P3-011`, `F-P3-012` | `TD-11` | No open owner → New |
| `J-72` | dedupe | `… AND text ~ "70-dev-docs"` | `F-P3-011` | `TD-11` | No open owner → New |
| `J-73` | dedupe | `… AND text ~ "documentation_audit.md"` | `F-P3-007`, `F-P3-034` (Step 8) | Step 8 | No open owner → Step 8 |
| `J-74` | indeterminate folders | none needed: no finding depends on one of the `166` Indeterminate roadmaps | — | — | Not run (none needed) |
| `J-75` | dedupe | `… AND text ~ "sensitive_data_masking_policy.md"` | `F-P2-037`, `F-P3-032`, `F-P3-035`, `F-P3-036` | `TD-10`, `TD-9` | No doc owner; `PYPOST-1632` code only → `F-P2-037` Partly covered; others New |
| `J-76` | dedupe | `… AND text ~ "doc/user/mcp-client.md"` | `F-P2-039` | `TD-4` | No open owner → New |
| `J-77` | dedupe | `… AND text ~ "request_execution.md"` | `F-P3-037`, `F-P3-038` | `TD-9` | No open owner → New |
| `J-78` | dedupe | `… AND text ~ "template_service.md"` | `F-P3-041`, `F-P3-042` | `TD-9` | No open owner → New |
| `J-79` | dedupe | `… AND text ~ "environment_storage_async.md"` | `F-P3-032`, `F-P3-040` | `TD-9` | No open owner; `PYPOST-1488` coordination only → New |
| `J-80` | dedupe | `… AND text ~ "collection_tree_actions.md"` | `F-P3-043` | `TD-9` | No open owner → New |
| `J-81` | dedupe | `… AND text ~ "library_manager_ui.md"` | `F-P3-044` | `TD-9` | No open owner → New |
| `J-82` | dedupe | `… AND text ~ "mcp_concurrent_multiserver.md"` | `F-P3-048` | `TD-9` | No open owner → New |
| `J-83` | dedupe | `… AND text ~ "agent_ui_actions_mcp.md"` | `F-P3-047` | `TD-9` | No open owner → New |

Rows `J-15`–`J-26` are twelve rows, so the ledger has `83` rows in total (`J-75`–`J-83` were
added in the third review round for the documents behind `F-P2-035`–`F-P2-040` and
`F-P3-032`–`F-P3-055`).
