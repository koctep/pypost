# Roadmap: PYPOST-1717

## Task Metadata

- **Implementation language**: Python (stdlib only; repository tooling script, Make targets,
  tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1717/10-requirements.md`.
  - Business reason (from the issue and PYPOST-1672): epic PYPOST-1648 AC-1 (`CC < 15`,
    `ND <= 3` per function) cannot be verified under the make-only rule because no make target
    measures `CC` / `ND`. This tooling child makes it provable for the six function children.
  - Sources read: Jira PYPOST-1717 (description, 6 AC, 1 comment), PYPOST-1672
    `20-architecture.md` § DCF-7 and § Child Issue Content, `PYPOST-1648/decomposition-notes.md`,
    PYPOST-1672 `60-tech-debt.md` TD-4 / TD-5 / TD-10, PYPOST-1616 metric definitions,
    `doc/dev/maintainability_audit.md` § Complexity Hotspots, `Makefile`, CI `test.yml` job,
    precedent PYPOST-1303 (`lint-tests` gate).
  - Verified `git diff ef032ce3 HEAD -- pypost scripts Makefile .github` is empty: live code
    equals the frozen calibration revision.
  - Sibling children PYPOST-1718..1724 are all To Do (Jira, 2026-12-09): no extracted helpers
    exist yet; the comment's "register closed siblings' helpers" item is conditional (FR-6).
  - Decided: lambda bodies count toward the enclosing function (`resolve` expected `79`, not
    `75`); audit-mismatch policy and failure format fixed in FR-5 / FR-3; registry location left
    to Step 2 as the issue states.
  - Ordering constraint (Jira AC-6): none; this child runs first in sprint 2133.
  - Requirements complete for independent review.
  - Review: FAIL (4 fixable gaps: make exit status, CI `test` job, ND nested-def rule source,
    duplicate qualnames) → fixed → re-review PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1717/20-architecture.md`.
  - D-1 registry: `function-complexity-caps.toml` at repo root (stdlib `tomllib`, comments carry
    audit / mismatch notes, duplicate keys rejected natively, `--registry` override for tests).
    Rejected: Python dict in the script, next to `FILE_CAPS`, JSON.
  - D-2 one script `scripts/check_function_complexity.py` (check default, `--report PATH`),
    exit 0 / 1 / 2; malformed input aborts with 2 before violations.
  - D-3 ownership rule: body minus nested `def` / `class` bodies; decorators / defaults /
    annotations go to the evaluating scope; lambdas to the innermost `def`. D-4 wildcard =
    unguarded `case _:`. D-5 `elif` = inner `If` with the same `col_offset` (verified).
  - Make: `check-complexity` / `complexity-report` depend on `$(VENV_MARKER)` only;
    `check: lint check-complexity test verify-ai-tasks`. CI: job `test` step after `Run lint`.
  - Fixtures: `tests/fixtures/complexity/*.py.txt` (verbatim `ef032ce3` spans + class shells;
    non-`.py` so `lint-tests` ignores them) + `README.md`.
  - Step 3 red repro: `tests/test_check_function_complexity.py` (calibration to audit values,
    synthetic rules, exit contract, report); Step 4 adds `tests/test_makefile_complexity_gate.py`.
  - Finding: `scripts/` is outside `make lint` and `make typecheck`; style kept by convention and
    review (tech-debt candidate for Step 7).
  - Seed values: none fixed here; measured in Step 4 (FR-5 on mismatch).
  - Review: FAIL (2 fixable gaps: red loader must be a per-test `_gate()` helper, not a fixture;
    CI bare `.venv` side effect) → reviewer-exact fixes applied by orchestrator → PASS
- [x] **STEP 3: Failing Repro Test**
  - Red test: `tests/test_check_function_complexity.py` (98 items: calibration 6, fixture
    nested defs 2, counting rules 39, measurement / key / registry units, check exit 0 / 1 / 2,
    one bounded subprocess test (2 cases), report mode). `pytestmark` timeout 30 s.
  - Fixtures: `tests/fixtures/complexity/*.py.txt` (six verbatim `ef032ce3` spans with class
    shells, LOC 267 / 340 / 209 / 229 / 169 / 63 from the `def` line) and `README.md`
    (provenance).
  - Artifact: `ai-tasks/PYPOST-1717/25-failing-repro.md` (command, red summary, test → FR / AC
    map, green path).
  - Red run: `td-log run test --task PYPOST-1717 -- make test
    PYTEST_ARGS="tests/test_check_function_complexity.py"` → 98 failed, 0 passed, 0 errors,
    0 collection errors; every failure is
    `scripts/check_function_complexity.py missing (PYPOST-1717 red)` (cached `_gate()` helper,
    not a fixture).
  - Gates: `make lint` exit 0 (`Test lint OK (408 accepted legacy occurrences)`);
    `make verify-ai-tasks` exit 0.
  - No production, script, registry, Makefile, CI, or `AGENTS.md` change.
  - Review: PASS (98 FAILED via `_gate()`, 0 ERROR; fixtures verbatim; a scratch implementation
    of the design turns all 98 green; each single-rule break is caught)
- [x] **STEP 4: Development**
  - Artifact: `ai-tasks/PYPOST-1717/30-development.md`.
  - [x] Gate script `scripts/check_function_complexity.py` (stdlib only; interfaces of
    `20-architecture.md` § Interfaces; ownership walk, `elif` by `col_offset`, unguarded
    `case _:` wildcard; check / `--report` modes, exit 0 / 1 / 2). Self-report: max `CC 7`,
    `ND 3` over its 37 functions; scoped temp-Make flake8 + `mypy --strict` clean.
  - [x] Red repro green: `tests/test_check_function_complexity.py` 99 passed (98 reviewed +
    live-registry schema test). Step 4 refinements only: exact nested-def values replace the
    `cc >= 1` placeholder; `_gate()` pops `sys.modules` when `exec_module` fails.
  - [x] Measured live targets with `make complexity-report MODULE=<path>` (live = `ef032ce3`):
    `resolve` 79 / 5, `_monitor_loop` 65 / 10, `worker_main` 45 / 5,
    `_McpServerEditor.__init__` 43 / 4, `reconcile_references` 40 / 4, `_on_ssl_errors` 19 / 6;
    all equal the audit, so FR-5 does not apply (no PYPOST-1648 comment needed). Nested defs:
    `is_other_collection_var` 9 / 2, `_apply_entry` 7 / 3, `_send_ipc` 2 / 2.
  - [x] Registry `function-complexity-caps.toml` seeded with the 9 measured entries; header
    documents the ratchet policy; siblings PYPOST-1718..1724 all To Do, no helper registered.
  - [x] Makefile `check-complexity` / `complexity-report` (dep `$(VENV_MARKER)` only, `.PHONY`,
    `##` help); `check: lint check-complexity test verify-ai-tasks`. CI job `test` step
    `make check-complexity` right after `Run lint`.
  - [x] Make-level tests `tests/test_makefile_complexity_gate.py` (15 passed).
  - [x] Docs: `AGENTS.md` rows; `doc/dev/function_complexity_gate.md` (written here, at the
    orchestrator's request, instead of Step 8); `doc/dev/README.md` index;
    `doc/dev/maintainability_audit.md` § Complexity Hotspots link.
  - [x] Gates: `make check-complexity` exit 0 (`9 entries checked, 0 violations`); `make lint`
    exit 0; `make verify-ai-tasks` exit 0. Full `make test`: 515 files, 496 passed / 12 failed /
    7 skipped = the 11 baseline files + `test_collection_import_async_gaps` (timing-dependent
    teardown segfault after 4/4 pass; passes on a cold bytecode cache and in a clean HEAD
    export; not caused by this task, to triage).
  - Review: PASS (2 non-blocking nits for Step 5: two missing docstrings; record the temporary
    `.venv` editable repoint in 30-development.md)
  - Full suite: 11 baseline files + `test_collection_import_async_gaps.py` (4 pass, SIGSEGV at
    teardown; no `pypost/` change) → triaged to PYPOST-1636 (comment)
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1717/40-code-cleanup.md`.
  - [x] Step 4 review nits: docstrings on `_print_error` / `_build_parser`; `30-development.md`
    § Decisions and Deviations records the shared `.venv` editable repoint (restored with
    `make install`) and the scratch-Makefile `mypy --strict` run (`scripts/` not in
    `make typecheck`).
  - [x] Cleanup pass: one-line docstrings on 8 test helpers and a comment on the bare `_gate()`
    red guard; no unused imports, dead code, or debug prints; no test assertion changed.
    `scripts/` style reviewed by reading (100 columns, import order).
  - [x] Gates: `make test PYTEST_ARGS="<both gate test files>"` 2 / 2 files passed;
    `make check-complexity` `9 entries checked, 0 violations`; `make complexity-report
    MODULE=scripts/check_function_complexity.py` max `CC 7` / `ND 3`; `make lint` exit 0;
    `make verify-ai-tasks` exit 0.
  - Review: PASS (long TOML section headers justified: keys cannot be split, D-1)
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1717/50-observability.md`.
  - Decision: no runtime logging or metrics. The gate is a developer / CI tool with no
    `pypost/` change; its stdout lines, `check-complexity: error:` / `complexity-report: error:`
    stderr lines, and exit 0 / 1 / 2 are its observability and are contract-tested.
  - Diagnosability verified by reading: violations name `path::qualname`, metric, measured value,
    and cap; errors name the registry file (basename), key, or `MODULE`; the summary counts
    entries and violations; no absolute path, timestamp, or secret in any message (NFR-2).
  - No code change. Residual for Step 7: an unexpected exception (not `GateError`) exits 1 with
    a traceback, the same code as "violations" (distinguishable only by the missing summary
    line).
  - Gates: `make check-complexity` exit 0; `make lint` exit 0; `make verify-ai-tasks` exit 0.
  - Review: FAIL (2 doc gaps: argparse usage-error row; traceback absolute paths) →
    reviewer-exact fixes applied by orchestrator → PASS
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1717/60-tech-debt.md`.
  - Verdict: 0 BLOCKER. AC-4 re-run here: `make lint`, `make typecheck`,
    `make check-baseline-metrics` exit 0.
  - Proposed Debt (Jira: _none_, not created): TD-1 `scripts/` outside flake8 / mypy (Medium);
    TD-2 + TD-3 catch-all exit 2 with path-free error and a path-free output test (Low); TD-4
    raised-cap detection (Low).
  - Owned by existing issues: TD-5 cap updates PYPOST-1718..1724; TD-6 teardown SIGSEGV
    PYPOST-1636; TD-8 raw CI calls PYPOST-1635; TD-9 baseline failures (PYPOST-1620 FT keys).
  - Accepted, no follow-up: TD-7 two TOML headers over 100 columns.
  - Review: PASS; Phase C blocker review: SAFE TO CLOSE (TD-1..TD-9 NON-BLOCKER)
- [x] **STEP 8: Dev Docs**
  - Artifact: `ai-tasks/PYPOST-1717/70-dev-docs.md`.
  - [x] Verified Step 4 docs against the script, registry, `Makefile`, CI step, and FR-9: no
    inaccuracy found; `AGENTS.md`, `doc/dev/README.md`, `maintainability_audit.md` unchanged.
  - [x] `doc/dev/function_complexity_gate.md`: sibling guidance for PYPOST-1718..PYPOST-1724
    (owner table, rename = delete + add, TOML example, FR-6 back-fill); crash exit `1` note;
    Known Limits TD-1 / TD-2 / TD-4 linking PYPOST-1725 / 1726 / 1727 and `60-tech-debt.md`.
  - [x] Gates: `make lint` exit 0; `make verify-ai-tasks` exit 0; `make check-complexity`
    exit 0 (`9 entries checked, 0 violations`).
  - Review: FAIL (5 wording fixes: stale "no Jira keys" notes; PYPOST-1723 owns no entry) →
    reviewer-exact fixes applied by orchestrator → PASS
- [x] **COMMIT: Commit Changes**
  - `make check`: lint, check-complexity (9 entries, 0 violations), verify-ai-tasks pass;
    `make test` 515 files, 495 passed / 13 failed / 7 skipped. Failures = the PYPOST-1620
    baseline set except `test_env_dialog.py` (passed this run), plus native crashes under
    parallel load in `test_collection_import_async_gaps.py`,
    `test_collection_import_library_pypost_1279_repro.py` (SIGBUS) and `test_mcp_client_tab.py`
    (SIGSEGV); the latter two pass alone. No `pypost/` change; triaged to PYPOST-1636 (comments).

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1717/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1717/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1717/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1717/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1717/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
