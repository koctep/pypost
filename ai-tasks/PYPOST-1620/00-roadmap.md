# Roadmap: PYPOST-1620

## Task Metadata

- **Implementation language**: Python dependency and supply-chain audit of a Python codebase (audit and analysis; no production, test, script, build, lock file, CI, or runtime configuration changes in scope)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - [ai-tasks/PYPOST-1620/10-requirements.md](10-requirements.md) — business goals, audit scope mapped bullet by bullet to the Jira description (`3` scope bullets, `2` deliverables), `FR-1`–`FR-14`, `AC-1`–`AC-15`; Step 1 indicators at `87155c13` (`11` direct runtime dependencies, `9` exact pins and `2` ranges; `10` dev extras, all ranges; `2` OTel extras, exact; locks `52` / `49` / `4` pinned packages with `0` hashes; CI installs from `pyproject.toml` ranges, not from the locks; `pip-audit` covers only `requirements.txt`; `10` CI jobs, `4` third-party actions all SHA-pinned, `1` of `10` jobs declares `permissions`; `LICENSES/transitive.csv` `52` rows, `4` PySide6-family LGPL/GPL rows and `1` MPL-2.0 row; `5` third-party modules imported but declared only transitively; the setuptools package list omits `pypost.ui.models`, `views`, `workers` (`PYPOST-1474`) and the `__init__`-less `pypost/ui/styles`, `theme`, `resources/icons`, while `check-package-data` checks only bundled examples and entry points); `PYPOST-691` delta baseline (`12` follow-ups `R-P1-001`–`R-P3-004` = `PYPOST-777`–`PYPOST-788`, all Jira Done at Step 1, each to be scored Resolved / Partially resolved / Regressed / Not addressed from repository evidence; later keys `PYPOST-805`, `806`, `809`, `810`, `998`; unticketed `D-003`, `V-002`, `L-003`); network decision (available at Step 1; needed by `test`, `check-lock*`, `check-package-data`, `security-audit`, `check-license-inventory`; no fallback to raw tools or network queries); `make` allowlist with ordering (baseline `make test` before any target that runs `install`) and capability gaps with no `make` target (outdated report, advisory scan of dev and OTel locks, unused-dependency check, wheel member listing, SBOM, a check that installs match the locks); supply-chain `P0`–`P3` rubric and finding card; open-issue dedupe set (`PYPOST-1474`, `1567`, `1385`, `1640`, `1635`, `1644`, `1667`, `1621`, `1270`–`1277`); failing-test triage per `failing-tests-triage.md` (`14` known failing files from `PYPOST-1619`); git-ignored `/home/src/core` left alone; read-only constraint (`doc/` edited only in Step 8); Step 8 requirements (`dependencies_audit.md` refresh, `doc/dev/README.md` Audits entry, `documentation_audit.md` hub marks `PYPOST-1620` completed); Q&A with documented defaults; Step 3 `N/A` rationale prepared for Step 2
  - Review fix round 1 (3 blocking + 5 minor): read-only PyPI/advisory lookup fallback removed everywhere (no `make` target → `Unverifiable — no make target`, gap owned by a follow-up; `AC-12` forbids any network query or network scratch script); `make test` added to the network targets (`tests/test_lockfile_verification.py:46`–`49` runs `make check-lock-dev`) and `git status` captured around every `make test` run incl. `PYTEST_ARGS` re-runs; venv-stamp guard added to `AC-12` (`.venv/.venv-test-3.13`, `.venv/.venv-otel-3.13` 2026-12-04 newer than `pyproject.toml` 2026-10-15; only `security-audit` and `check-license-inventory` install); `FR-6`/`FR-8` built `METADATA` `Unverifiable — no make target` (wheel built in a deleted temp dir); `AC-13` flaky pass/fail rate, node IDs one per line, ~15-line excerpt, priority from impact; Step 8 hub edits pinned to `documentation_audit.md:126`, `:100`–`101`, `:259`; roadmap capability-gap list matches `FR-14` (`6`); `PYPOST-691` baseline wording `14` fully unpinned, only `pydantic>=2.0` lower bound
  - Re-review: 7 of 8 fixes confirmed; Q&A row on missing `make` targets now names `FR-3`, `FR-4`, `FR-6`, `FR-8`, `FR-9` (orchestrator, reviewer-exact); Step 1 PASS
- [x] **STEP 2: High-Level Architecture Design**
  - [ai-tasks/PYPOST-1620/20-architecture.md](20-architecture.md) — 16-phase read-only supply-chain audit design: Phase 0 preflight, integrity baseline, stamp guard, `make help`, baseline `make test` (network: runs `make check-lock-dev`) with `git status` captures and `AC-13` triage, offline gates; Phase 1 `check-lock`, `check-lock-dev`, `check-lock-otel`, `check-package-data`; Phase 2 `security-audit`, `check-license-inventory` (install log kept as evidence); Phases 3–13 inventory, pinning and locks, outdated and unused, advisories, optional groups, licenses, CI, packaging, reproducibility, documentation claims, `PYPOST-691` delta; Phase 14 capability gaps (`CG-1`–`CG-6`), dedupe, Jira query ledger (orchestrator runs it; Step 4 makes no Jira calls); Phase 15 synthesis into `30-audit-report.md` + `31-audit-evidence.md` (`E-1`–`E-7`)
  - Methods `M-1`–`M-23`, guarded stdlib scanners `S-1`–`S-8` in `/tmp/claude-501/s/111847176385/scratchpad/p1620/` with self-checks `SC-1`–`SC-8`, record schemas, exhaustive coverage contract (every declared dependency, `105` lock pins / `97` names, `10` CI jobs and every step, `52` license rows, every `pypost/` directory and resource, every `PYPOST-691` item), verdict vocabulary, severity refinements, `PYPOST-691` P1–P3 comparison table, four-state delta rubric with precedence
  - Step 2 snapshot at `87155c13`: Step 1 indicators reproduced; new observations — `check-lock*` compare against a fresh resolution (`.check` output has no preferences), `lock-dev` uses `--upgrade`; runtime pin `platformdirs==4.10.0` vs dev lock `4.14.5`; `check-license-inventory` measures the installed venv, not the lock; `check_package_data.py` requires every `pypost/**/__init__.py` (expected to fail on `PYPOST-1474`), never sees `__init__`-less dirs; no CI job runs `check-package-data`; CI `security-audit` and license jobs run raw commands; local PATH `uv` version unknown vs CI `0.11.31`; `PYPOST-783` has no commit (landed in `155e6c98`)
  - Step 3 decision: `N/A — no behavioral change (audit/analysis only)`; `AC-15` forbids edits to `tests/`
  - Review fix round 1 (9 gaps): G-0 and `check-package-data` list git-ignored `build/` / `pypost.egg-info/` before and after (stale `build/lib/pypost/ui/styles`, `theme` from `2026-10-09`; pre-populated `build/` = not a clean build) and `M-19` input for reused `build/lib`; install log reworded as incremental-install evidence, not a fresh resolution (Phase 2, Q&A); stamp guard requires stamps newer than `pyproject.toml` and `.venv/.initialized-3.13` (`Makefile:44`, `:48`); dist-info `Version`/`License`/`License-Expression`/`Classifier`/`Requires-Dist` never evidence, names listed in appendix `H`; Partially resolved covers partly implemented fixes; Phase 0 leftover `*.check`/`*.body` removal rule (untracked artifacts only, logged with path and size); risk row for a failed midway `install`; `FR-14` report sections `3, 4, 17`; Jira ledger adds the `AC-13` expected keys and a CI-input dedupe row
  - Re-review: 9 of 9 fixes confirmed (leftover `.check`/`.body` removal accepted under `AC-12`); recipe table stamp rule aligned with `M-2` (orchestrator, reviewer-exact); `10-requirements.md` `AC-12` stamp guard aligned (orchestrator); Step 2 PASS
- [x] **STEP 3: Failing Repro Test**
  - [x] N/A — no behavioral change (audit/analysis only); decided in Step 2 (see [20-architecture.md](20-architecture.md), "Mandatory — Failing Repro"): `AC-15` forbids edits to `tests/`, and the task changes no runtime behavior
- [x] **STEP 4: Development**
  - [x] Audit executed per [20-architecture.md](20-architecture.md); Step 4 review passed (fix rounds 1–2)
  - [x] Phase 0: preflight, `G-0` integrity, stamp guard, `make help`, baseline `make test` (`11` failing files, all expected, `0` new), `11` re-runs, `lint`/`typecheck`/`verify-ai-tasks`
  - [x] Phase 1: `check-lock` / `check-lock-dev` drift (exit `2`), `check-lock-otel` pass, `check-package-data` exit `2`
  - [x] Phase 2: `security-audit` exit `2` (`27` IDs, `5` packages), `check-license-inventory` exit `2`
  - [x] Phase 3: scanners `S-1`–`S-8` written under the scratchpad, self-checks `SC-1`–`SC-8` and guard probe pass
  - [x] Phases 4–12: inventory, pinning and locks, outdated and unused, advisories, optional groups, licenses, CI, packaging, reproducibility, documentation claims (`156`)
  - [x] Phase 13: `PYPOST-691` delta (`6` Resolved, `3` Partially resolved, `3` Regressed)
  - [x] Phase 14: findings (`34` active: `6` P0, `7` P1, `16` P2, `5` P3; `F-P1-002` withdrawn), dedupe, capability gaps `CG-1`–`CG-8`, Jira query ledger (`98` rows)
  - [x] Phase 15: [30-audit-report.md](30-audit-report.md) and [31-audit-evidence.md](31-audit-evidence.md) written; integrity re-check; `make lint`, `make verify-ai-tasks`
  - [x] Review fix round 1 (11 gaps): card severities cite the `FR-13` row and tie rules (UTC run times); `Lock` category; `F-P1-002` withdrawn into `F-P1-004` / `F-P2-014`; `uses:` = `24` third-party + `4` local; counts (`94` install-log versions, `13` node IDs, `10` non-SPDX rows); facts (urllib3 via `requests`, manual-dispatch-only Jira job, `:110`–`121`, `pip-audit` alone spans majors, dev-lock refresh `801d2803`); per-package advisory audience; `include-package-data` default and stale `SOURCES.txt` in `F-P2-013` / § 12; generator sources, `DV-7`, `H.2` full, `H.3` final guards, `H.7` dist-info list; ledger node-ID JQL and `8` new dedupe rows (`98`); `M-2` target list
  - [x] Review fix round 2 (3 gaps): Jira ledger JQL split into `JQL (node ID)` and `JQL` columns (one runnable query per cell; crash note moved to Purpose; `J-30` terms quoted; row IDs unchanged, `98` rows); `E-7` now lists runs 23–26 as Pass / not needed; appendix outputs byte-faithful (`rstrip("\n")`); final render, then gates run 27 `make lint` (`09:49:33Z`–`09:49:42Z`) exit `0` and run 28 `make verify-ai-tasks` (`09:49:43Z`–`09:49:44Z`) exit `0`, stamp guard PASS, status equals `G-0`
  - [x] Re-review 2: round-2 fixes confirmed by orchestrator (98 ledger rows with one runnable query per cell, E-7 runs 23–26, appendices byte-faithful); Step 4 PASS
- [x] **STEP 5: Code Cleanup**
  - [ai-tasks/PYPOST-1620/40-code-cleanup.md](40-code-cleanup.md) — Markdown-only cleanup (`AC-15`): tables, lists, headings, fences, whitespace, prose line length, links and anchors, section references, ID formats, terminology, and cross-section counts checked in all five artifacts (`124` tables, `64` fences, `0` broken relative links); `21` prose lines rewrapped in `30-audit-report.md` and `12` in `31-audit-evidence.md` (text unchanged); extra final blank line removed from the report; `4` finding headings over `100` characters left (titles repeated verbatim in § 16.1); trailing spaces inside `3` verbatim output fences kept
  - Factual fixes (exact, recorded in `40-code-cleanup.md`): report § 5 "`7` names appear in two locks" → "in more than one lock (`typing-extensions` in all three)" (`6` + `1`, `105` − `97` = `8` repeats); `E-6` "Inaccurate share" rounded instead of truncated (`licensing.md` `34%` → `35%`, total `27%` → `28%`, now equal to report § 1); no finding, severity, owner, or verdict changed
  - Integrity: `21` Appendix G listings byte-identical to `p1620/` sources; all `35` Appendix H and `5` `E-7` output fences found verbatim in scratch files; counts consistent across § 1, § 3.3, § 14, § 15, § 16, § 17, § 18, `E-1`–`E-7`, and the roadmap; note: evidence and report § 16–19 now differ from the generator output (`gen_evidence.py`, `gen_tail.py` not editable as Appendix G listings)
- [x] **STEP 6: Observability**
  - [ai-tasks/PYPOST-1620/50-observability.md](50-observability.md) — audit-only (`AC-15`): production logging, metrics, dashboards, and alerting `N/A`; supply-chain drift-signal view instead, every file, target, job, and test name grep-verified at `87155c13`: `9` existing signals (`security-audit` in `make` and CI, lock gates and CI lock jobs, the network lock test in `make test`, lock-gate contract tests, `pyproject`/`.in` parity tests, license inventory gate, `check-package-data` local-only via `test-slow`, Dependabot, apt-parity test) with their failure output and what it omits (`diff -q` names no pin, no tool versions, no row diff); blind spots mapped to `CG-1`–`CG-8` plus cross-lock, hashes, CI hardening, documents, and no `schedule` trigger (`test.yml:3`–`8`); signal index over all `34` active findings (`7` Yes, `5` Partial, `22` None; all three `PYPOST-691` Regressed rows regressed with no signal firing); `7` open keys referenced, not re-proposed
  - Step 7 notes: `tests/test_pyproject.py:58`–`59` pin `requires-python = ">=3.11"` and `license = {text = "MIT"}` (`F-P2-015`, `F-P3-002`); CI summary steps under `if: always()` print fixed "Verified … matches" text even on failure (`test.yml:406`–`412`, `:429`–`434`, `:451`–`456`, `:473`–`478`; not a report finding); no scheduled workflow for the off-push currency and advisory checks; `PYSEC-2026-4146` keeps `security-audit` red after `TD-1` until an exception exists (`F-P3-005`)
  - Steps 5–6 review fix round 1 (4 reviewer-exact gaps, orchestrator): `40-code-cleanup.md` link bullet rewrapped; `DV-7` notes the hand edits after the last render; `PYPOST-810` is Done, so `7` open keys; `PYPOST-1635` credited for the `check-package-data` CI job; Steps 5–6 PASS
- [x] **STEP 7: Technical Debt Analysis**
  - [ai-tasks/PYPOST-1620/60-tech-debt.md](60-tech-debt.md) — `12` unticketed `Debt` items (`TD-1`–`TD-12`, every row `Jira: _none_`), **`0` BLOCKER**: `TD-1` Highest (`F-P0-001`–`005`, `F-P1-001`; ~5 SP), `TD-2` Highest (`F-P0-006`, `F-P2-001`; ~3), `TD-3` High (`F-P1-003`, `F-P2-003`, `F-P2-015`, `F-P2-016`; ~8), `TD-4` High (`F-P1-004`, `F-P2-014`; ~8), `TD-5` High (`F-P1-005`, `F-P2-009`, `F-P3-001`; ~5), `TD-6` High (`F-P1-006`, `F-P2-008`, `F-P2-010`, `F-P3-005`; ~5), `TD-7` High (`F-P1-008`, `F-P2-004`–`006`; ~3), `TD-8` High (`F-P1-007`, `F-P2-013`; ~5), `TD-9` Medium (`F-P2-007`, `F-P3-004`; ~3), `TD-10` Medium (`F-P2-002`; ~3), `TD-11` Medium (`F-P2-012`; ~3), `TD-12` Low (`F-P3-002`, `F-P3-003`; ~2); total ≈ `53` SP; `F-P2-011` → Step 8; coverage matrix `34` of `34`, `CG-1`–`CG-8` each owned once
  - Jira ledger results (orchestrator, `2026-12-09`, authoritative) applied: `0` Covered, `4` Partly covered (`F-P0-006` `PYPOST-1474` → `TD-2` delta; `F-P1-004` `PYPOST-1567` → `TD-4` delta; `F-P1-007` `PYPOST-1385` + `PYPOST-1635` → `TD-8` delta; `F-P2-007` `PYPOST-1635` → `TD-9` delta), `30` New; failing tests `FT-1`–`FT-7` mapped to open keys (`FT-3` adds `PYPOST-1475` for `test_pypost_1287_failing_repro.py`), no new failing-test issue
  - Step 6 notes decided: CI `if: always()` summaries folded into `TD-9` (no finding addendum); `TD-4` creates the scheduled workflow, `TD-6` joins it; `TD-6` suppression file is its first PR, before or with `TD-1` (`PYSEC-2026-4146`); `tests/test_pyproject.py:58` → `TD-3`, `:59` → `TD-12`; `PYPOST-810` questions routed (Q1, Q2 → `TD-11`; Q3 → `TD-5`; Q4 → `TD-12`)
  - Report corrections (ledger-exposed, minimal): § 17.1 coordination line (`1275` Done and unrelated, `1307` is the dialog-inventory target, `810` Done); § 2, § 10.2, and evidence `C-065` binary keys; `PYPOST-1635` credited for `F-P1-007` (§ 11.3, § 16.1, card, § 17.1) and `F-P2-007` (card); § 3.3 `J-6` → `PYPOST-1475` + `1554`; § 17.1 / § 17.3 / appendix `I` states final, Result column filled (`98` rows), `J-45` `50`-result cap recorded; `DV-7` notes the Step 7 hand edits
  - Gates (after stamp guard PASS, `git status` equal before and after): `td-log run test --task PYPOST-1620 -- make lint` `14:55:32Z`–`14:55:40Z` exit `0`; `make verify-ai-tasks` `14:55:43Z`–`14:55:44Z` exit `0`; `git diff --stat HEAD` empty
  - Review fix round 1 (1 reviewer-exact gap, orchestrator): Appendix I `J-37`/`J-38` Result cells now match the ledger results (`1640`, `1567`); Phase C blocker review `SAFE TO CLOSE` (`AC-1`–`AC-15` PASS, `AC-14` conditional on Phase D); `J-38` cell aligned with the results file
  - Phase D (`2026-12-09`): `12` `Debt` issues `PYPOST-1705`–`PYPOST-1716` created and verified (`79` SP; split candidates `PYPOST-1707` and `PYPOST-1708` at `13` SP); keys written to `60-tech-debt.md` and linked from report § 16.1, the finding cards, and § 18
- [x] **STEP 8: Dev Docs**
  - Dev docs: `doc/dev/dependencies_audit.md` refreshed as the living summary (`PYPOST-691` kept as historical baseline; `F-P2-011` resolved), `doc/dev/README.md` Audits entry, `documentation_audit.md` hub marked `PYPOST-1620` completed; `70-dev-docs.md`. Review: round 1 FAIL (5 fixable gaps), re-review FAIL (1 gap), reviewer-exact fixes applied by orchestrator → PASS
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1620/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1620/20-architecture.md`

### STEP 3: Failing Repro

- Expected N/A note in this roadmap (audit/analysis only; `AC-15` forbids edits to `tests/`)

### STEP 4: Development

- `ai-tasks/PYPOST-1620/30-audit-report.md` (read-only audit report; zero edits to source, tests, scripts, build files, lock files, CI, or docs)
- `ai-tasks/PYPOST-1620/31-audit-evidence.md` (evidence tables `E-1`–`E-7`)

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1620/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1620/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1620/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/dependencies_audit.md` (`PYPOST-1620` re-audit summary, with `PYPOST-691` as the historical baseline)
- `doc/dev/README.md` (Audits index entry)
- `doc/dev/documentation_audit.md` (Code Audit hub: `PYPOST-1620` marked completed)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
