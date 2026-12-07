# Roadmap: PYPOST-1618

## Task Metadata

- **Implementation language**: Python (audit and analysis; no production, test, script, or runtime code changes in scope)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [ai-tasks/PYPOST-1618/10-requirements.md](10-requirements.md) — business goals, audit scope mapped bullet-by-bullet to the Jira description, `FR-1`–`FR-12`, `AC-1`–`AC-12`, reference workload profiles for "large" inputs, `PYPOST-689` delta baseline (`doc/dev/performance_audit.md`; `12` follow-ups `R-P1-001`–`R-P3-004` = `PYPOST-753`–`PYPOST-764`, all `Done` in Jira, each to be scored Resolved / Partially resolved / Regressed / Not addressed from code evidence; `3` unticketed findings `P-004`, `P-005`, `P-015` and the unticketed main-thread items re-checked), evidence and measurement discipline (`file:line`, existing `make` targets only, read-only bounded scratch scripts outside the repo), failing-test triage per `failing-tests-triage.md` (`make test` on the unmodified base-commit tree, one `make test PYTEST_ARGS="<node id>"` re-run for flakes, link only to open keys naming the same node ID or file, otherwise `NON-BLOCKER — pre-existing` plus a Phase D `Debt` issue labelled `tech-debt`, `failing-test`), explicit `make` target allowlist, cross-audit boundary table for `PYPOST-1613`–`PYPOST-1617` performance-adjacent keys, explicit non-goals including the no-code-change criterion (`AC-12`), Q&A with documented defaults, and the Step 3 `N/A` rationale prepared for Step 2
- [x] **STEP 2: High-Level Architecture Design**
  - [ai-tasks/PYPOST-1618/20-architecture.md](20-architecture.md) — 11-phase read-only performance and scalability audit plan (Phase 0 gates and `AC-11` baseline triage, then concurrency, main thread, payloads, folding/search, MCP, Git, startup, storage/import, `PYPOST-689` delta, synthesis) mapping `FR-1`–`FR-12`, `AC-1`–`AC-12`, and every Jira scope row; verified inventory at `35db8735` (`333` modules / `70,191` LOC, `14` `QThread` subclasses, `15` AST / `23` text `QThread` modules, `13` `threading.Thread` sites in `8` modules, `1` executor, `2` `Process` sites, `1` `Popen`, `15` `processEvents`, `168` lock-acquisition sites in `25` modules, `99` JSON calls, `12` YAML modules, `13` perf/stress test modules); deterministic methods `M-1`–`M-14` including the sandboxed bounded measurement harness (`MS-1`–`MS-10`, Qt-free logic only, no offscreen Qt, no network, servers, or Git subprocess; audit-hook write, `os.open`/`chmod`, network, fork/spawn and `multiprocessing` guards; `RLIMIT_DATA` `3 GiB` with evidence-gated memory failures); criteria-only `P0`–`P3` rubric (`100 ms` / `1 s` blocking, unbounded memory or cancel, `10 s` cancel ceiling, base judged at the size the trigger needs, then one reachability adjustment with a `64 MiB` above-cap value, no escalation) with `PYPOST-689` P1–P3 comparison table; four-state delta rubric for `PYPOST-753`–`PYPOST-764` and unticketed items (Regressed precedence, effectiveness defined for non-size follow-ups); three-part sibling dedup rule; report outline with finding card and scorecard templates; explicit `Step 3: N/A — no behavioral change (audit/analysis only)` rationale
- [x] **STEP 3: Failing Repro Test**
  - [x] N/A — no behavioral change (audit/analysis only); see [20-architecture.md](20-architecture.md) Step 3 decision (`AC-12` forbids edits to `tests/`)
- [x] **STEP 4: Development**
  - [x] Phase 0: venv stamp pre-check passed; `make test` exit `2` (`494` passed, `12` failed, `7` skipped of `513` files); lint, typecheck, verify-ai-tasks, check-baseline-metrics, check-mcp-fixtures, check-ci-duration-evidence exit `0`; all `12` failing files mapped by node ID or file to open sibling keys `PYPOST-1474`, `1567`, `1554`, `1636`, `1566`, `1553`, `1552` (open (To Do), confirmed in Jira 2026-12-07), `0` new failing-test Debt candidates; `test_lockfile_verification.py` re-run skipped (`make check-lock-dev` outside `AC-10`)
  - [x] Phases 1–2: concurrency inventory (`14` `QThread` subclasses, `13` thread sites, executor, `spawn` processes, `Popen`) and `22`-row main-thread inventory with `processEvents` review
  - [x] Phases 3–8: payloads, folding/search, MCP, Git, startup, storage/import traced; `M-14` harness `MS-1`–`MS-10` run in the sandbox (`115` records, bounds held, one `180 s` timeout as designed); review round added `9` unit-cost proxy runs (`results_r1.jsonl`; `7` Qt-free, `2` `qitem_build` runs with Qt data objects and no application object, disclosed as an `M-14` deviation) and `3` re-runs (`sanitize 50MiB`, YAML `10MB` memory); `git status` and file-age check unchanged
  - [x] Phase 9: `PYPOST-689` delta: `6` Resolved, `6` Partially resolved, `0` Regressed, `0` Not addressed; unticketed `6` Not addressed, `1` Regressed
  - [x] Phase 10: [30-audit-report.md](30-audit-report.md): `1` P0, `6` P1, `4` P2, `7` P3, `5` Covered by sibling keys (review round 1: `M-5` timeouts applied literally, unit costs sourced, computed memory failure for YAML detection)
- [x] **STEP 5: Code Cleanup**
  - [ai-tasks/PYPOST-1618/40-code-cleanup.md](40-code-cleanup.md) — Markdown-only cleanup (`AC-12`): tables, lists, headings, fences, whitespace, links, section references, and ID formats checked in all four artifacts; `2` whitespace fixes in `30-audit-report.md` (blank line before `### 13.2`, extra blank line at EOF); `2` bare flow-ID ranges backticked in `20-architecture.md` (L348, L540); `13` appendix listings byte-identical to scratch sources; `0` substantive inconsistencies; `make lint` and `make verify-ai-tasks` exit `0`
- [x] **STEP 6: Observability**
  - [ai-tasks/PYPOST-1618/50-observability.md](50-observability.md) — audit-only (`AC-12`): production logging, metrics, dashboards, and alerting `N/A`; `5` groups of verified performance-observability controls (`render_path`, MCP, and lifecycle duration histograms; cap and guard signals; timing logs; size and count context; state and readiness), every name grep-verified at `35db8735`; cross-cutting gaps (no main-thread stall signal, process-mode `NullMetrics` `PYPOST-1661`, daemon log without timestamp `PYPOST-1660`); one shared bounded histogram convention (`operation` × `thread` × `size_class`, ≤ `150` label combinations) plus `elapsed_ms` fields; `18`-row signal index (`1` P0 / `6` P1 / `4` P2 / `7` P3) with today's signal, the signal to add, and an acceptance hook; `8` `PYPOST-1617` keys referenced instead of re-proposed (`PYPOST-1659`–`1663`, `1667`–`1669`), `4` checked and not applicable; `PYPOST-689` observability delta (`R-P3-001` render metric Partially resolved, residual `template_service.py:217` unowned, left to Step 7); exclusions; `3` minor `file:line` drifts corrected in `30-audit-report.md` by the orchestrator (`stream_view.py:544`/`:552`; `qt/mcp_server.py:193`–`233`, join `:217`–`222`, reference `:217`–`224`); `make lint` and `make verify-ai-tasks` exit `0`
- [x] **STEP 7: Technical Debt Analysis**
  - [ai-tasks/PYPOST-1618/60-tech-debt.md](60-tech-debt.md) — `0` BLOCKER (all `18` findings `NON-BLOCKER` for this audit story, P0 included; `F-P0-001` → `Highest`); debt introduced `None` (empty diff at `35db8735`); `12` pre-existing failing files mapped to open keys (`PYPOST-1474`, `1567`, `1554`, `1636`, `1566`, `1553`, `1552`), no new failing-test issue; `5` § 12.3 candidates fully covered (`PYPOST-1647`, `1649` ×2, `1646`, `1621`); overlap dedupe: `PYPOST-1402` partially covers `F-P1-001` (priority raise to High recommended), `PYPOST-1400` partially covers `F-P3-007`, `PYPOST-1319` owns the import planning-duration signal, `1401`/`1653`/`1627`/`1633`/`1632`/`1623`/`1622` coordination only, `1652` sequencing (`FILE_CAPS` for `TD-5`, `TD-8`, `TD-12`, `TD-16`), `1404`/`1596`/`1460`/`1461`/`1101` unrelated; `16` new Debt items `TD-1`–`TD-16` (`1` Highest, `6` High, `4` Medium, `5` Low; ≈ `62` SP), `TD-1`–`TD-14` own the `18` findings once each, `TD-15` shared `gui_operation_duration_seconds` histogram (own ticket, not folded into the P0), `TD-16` `R-P3-001` render-metric residual (ticketed, Low); `PYPOST-689` residual owners recorded; `4` discrepancies reported (`F-P3-002` key corrected to `PYPOST-1633` in `30-audit-report.md` by the orchestrator; keys absent from the candidate list confirmed `To Do` by JQL; "immediate blocker" wording; sibling-run node drift); `make lint` and `make verify-ai-tasks` exit `0`; review fix round 1: `PYPOST-1652` sequencing, `PYPOST-1632`/`1623`/`1622` coordination rows, `TD-15` consumer mapping (`TD-6` records `history_load_wait`), `TD-9` citation `tabs_presenter.py:1068`, discrepancy list corrected; gates re-run exit `0`; Phase C blocker review `SAFE TO CLOSE`; Phase D: `16` `Debt` issues created, [PYPOST-1678](https://pypost.atlassian.net/browse/PYPOST-1678)–[PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693) (`96` SP)
- [x] **STEP 8: Dev Docs**
  - [doc/dev/performance_audit.md](../../doc/dev/performance_audit.md) refreshed as the living performance-audit summary (`AC-12`: `doc/` only): `PYPOST-1618` executive summary (`1` P0 / `6` P1 / `4` P2 / `7` P3, `5` covered by sibling keys; verdict HIGH RISK for large payloads and MCP lifecycle actions), headline measurements and inventory from [30-audit-report.md](30-audit-report.md), verified positive controls, 18-row finding → `TD-*` → Jira map and `TD-1`–`TD-16` → [PYPOST-1678](https://pypost.atlassian.net/browse/PYPOST-1678)–[PYPOST-1693](https://pypost.atlassian.net/browse/PYPOST-1693) table with cross-referenced keys, developer performance guidance, refreshed thread model (stale `#thread-model` self-link replaced by a link to report § 3), workload profiles, method and reproducibility note (§ 13), observability hooks (`gui_operation_duration_seconds`, `PYPOST-1692`), `PYPOST-689` figures relabelled as the historical baseline with the 12-row scorecard (`6` / `6` / `0` / `0`) and `7` unticketed items (`6` Not addressed / `1` Regressed); [doc/dev/README.md](../../doc/dev/README.md) Audits entry → `(PYPOST-689 / PYPOST-1618)`; [70-dev-docs.md](70-dev-docs.md); links and anchors checked; `make lint` and `make verify-ai-tasks` exit `0`
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1618/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1618/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- `ai-tasks/PYPOST-1618/30-audit-report.md` (read-only audit report; zero edits to source, tests, scripts, or docs)

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1618/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1618/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1618/60-tech-debt.md`

### STEP 8: Dev Docs

- [70-dev-docs.md](70-dev-docs.md) (Step 8 dev-docs summary, maintainer takeaways, & Jira links)
- [doc/dev/performance_audit.md](../../doc/dev/performance_audit.md) (`PYPOST-1618` re-audit summary + `PYPOST-689` historical baseline)
- [doc/dev/README.md](../../doc/dev/README.md) (Audits index entry)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
