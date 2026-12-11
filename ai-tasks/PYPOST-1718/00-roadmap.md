# Roadmap: PYPOST-1718

## Task Metadata

- **Implementation language**: Python (behaviour-preserving refactor of
  `pypost/core/variable_resolver.py`; pytest characterization tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1718/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) requires every
    function at `CC < 15`, `ND <= 3`; `LibraryVariableResolver.resolve` is the worst hotspot
    (row 1) and blocks safe change of library variable resolution.
  - Sources read: Jira PYPOST-1718 (description, 6 AC, 0 comments), PYPOST-1672
    `20-architecture.md` § DCF-1, `50-observability.md` § PYPOST-1718,
    `PYPOST-1648/decomposition-notes.md` (DCF-1), `doc/dev/function_complexity_gate.md`,
    `function-complexity-caps.toml`, tests referencing the resolver.
  - Baseline `make complexity-report MODULE=pypost/core/variable_resolver.py` at `024814c4`:
    `resolve` 267 / 79 / 5; `resolve.<locals>.is_other_collection_var` 16 / 9 / 2;
    `resolve.<locals>._apply_entry` 17 / 7 / 3; `resolve_context` 11 / 1 / 0;
    `resolve_effective_variables` 16 / 1 / 0; `resolve_detailed_variables` 45 / 15 / 3
    (not a target, out of scope). Values equal the registry seed.
  - Ordering (Jira AC-6): PYPOST-1717 (DCF-7, soft) is Done and merged (`024814c4`), so
    `make check-complexity` is available and the FR-9 fallback does not apply.
  - Coverage finding: the 9 covering files named in Jira AC-2 exist. Not pinned by any test:
    the `variable_resolution_validation_failed` WARNING, the `strict_required` codes
    (`MISSING_REQUIRED_SECRET`, `TYPE_MISMATCH`), result / provenance key order, and the
    prefix-variant matrix (only 3 namespace tests). New
    `tests/test_variable_resolver_characterization.py` is required before any production edit.
  - Review: FAIL (3 fixable gaps: full write order, collection filter rule, secret-redaction
    wording) → reviewer-exact fixes applied by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1718/20-architecture.md`.
  - Design: two private carriers `_CollectionScope` (frozen; closure `is_other_collection_var`
    becomes a method) and `_LayerAccumulator` (closure `_apply_entry` → `apply`; the 4 sort-key
    lambdas → one in `apply_mapping`), plus 13 module helpers; `resolve` keeps the 3 log calls
    verbatim and only orchestrates (est. CC 4 / ND 1; every helper est. CC <= 11, ND <= 3).
  - Registry plan: lower `resolve`, replace the 2 `<locals>` keys with the method keys, register
    every helper at its measured value (Step 4).
  - Step 3 plan: green characterization suite `tests/test_variable_resolver_characterization.py`
    (CH-1..CH-15) plus red `tests/test_variable_resolver_complexity.py` (live module measured
    `cc < 15` / `nd <= 3`, no `resolve.<locals>`, registry caps lowered), per `td-25`.
  - Review: PASS (scratch sketch measured: `_apply_profile_layer` 11/3; all helpers within caps)
- [x] **STEP 3: Failing Repro Test**
  - Artifact: `ai-tasks/PYPOST-1718/25-failing-repro.md`.
  - Green characterization suite: `tests/test_variable_resolver_characterization.py`
    (CH-1..CH-15, 38 items) — 38 passed on `024814c4`.
  - Red test: `tests/test_variable_resolver_complexity.py` (3 items) — 3 FAILED, 0 ERROR:
    `resolve` CC 79 / ND 5, two `resolve.<locals>` defs, registry cap 79 / 5 plus 2 stale
    `<locals>` keys.
  - No change to `pypost/`, `function-complexity-caps.toml`, or `scripts/`.
  - Review: FAIL (11-mutation check: 3 survived → CH-14 counts made distinct; `if var_name:`
    guard pinned via `svc.` key) → reviewer-exact fixes applied by orchestrator; 38 PASS, 3 red;
    all 11 mutations caught on the reviewer's scratch copy → PASS
- [x] **STEP 4: Development**
  - Artifact: `ai-tasks/PYPOST-1718/30-development.md`.
  - [x] Split `resolve` into `_CollectionScope` / `_LayerAccumulator` plus module helpers per
    `20-architecture.md`; 3 log calls kept verbatim in `resolve`; public API unchanged.
    Measured (CC / ND): `resolve` 4 / 1, `is_other_collection_var` 9 / 2, `apply` 7 / 3,
    `apply_mapping` 3 / 1, `_collection_variables` 4 / 1, `_own_prefixes` 5 / 2,
    `_stem_is_own` 6 / 1, `_add_stem_variants` 1 / 0 (extra helper, see deviations),
    `_partition_manifest_stems` 7 / 2, `_build_scope` 2 / 1, `_collect_schemas` 6 / 3,
    `_apply_defaults` 8 / 3, `_select_profile` 3 / 0, `_apply_profile_layer` 11 / 3,
    `_apply_overlay_layer` 4 / 1, `_validate` 9 / 3, `_provenance_counts` 5 / 0,
    `_raise_if_strict` 3 / 1.
  - [x] Registry: `resolve` 79 / 5 -> 4 / 1; 2 `resolve.<locals>` keys removed; 17 helper /
    method keys added at measured values (`Target: PYPOST-1718`).
  - [x] Tests: complexity 3 PASS; characterization 38 PASS (unchanged); 11 existing resolver
    files PASS (13/13 files). Gates: `check-complexity` 0 violations, `typecheck`, `lint`,
    `verify-ai-tasks`, `check-baseline-metrics` exit 0.
  - Review: FAIL (1 doc gap: estimate drift missed `_apply_overlay_layer`) → fixed by
    orchestrator → PASS (behaviour equivalence confirmed side by side; 13/13 test files green)
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1718/40-code-cleanup.md`.
  - [x] `variable_resolver.py`: stdlib import order (`dataclasses` before `pathlib`);
    `_stem_is_own` no-else-return; `apply_mapping` lambda param `k` -> `key` (no shadowing).
    CC / ND unchanged (`_stem_is_own` 6 / 1, `apply_mapping` 3 / 1); no registry change.
  - [x] Tests: one-line docstrings on 8 characterization helpers and `_measured`; no assertion
    changed.
  - [x] Gates: 13/13 test files PASS; `check-complexity` 24 entries, 0 violations; `lint`,
    `typecheck`, `verify-ai-tasks` exit 0.
  - Review: PASS
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1718/50-observability.md`.
  - [x] Decision: no code change, no new metrics. The 3 `resolve` log sites are byte-identical
    to `024814c4` (empty `diff` of old :261-288 against new :80-107): DEBUG
    `variable_resolution_completed`, WARNING `variable_resolution_missing_required`, WARNING
    `variable_resolution_validation_failed`. They keep their order and run before the result
    build and `_raise_if_strict`.
  - [x] Helpers add no `logger` or `print` calls (module total 4 `logger.*`, unchanged).
    `[REDACTED]` for secret schemas is unchanged in `_validate`.
  - [x] Pinned by the CH-14 tests (exact level, message, order, `funcName`, strict path, secret
    absent) plus `test_library_manifest_observability.py` (names). Corrected the PYPOST-1672
    note: `test_library_manifest_and_overlay_repro.py` has no `caplog` check.
  - Review: PASS (optional wording fix applied: redaction line identical apart from indentation)
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1718/60-tech-debt.md`.
  - [x] 7 items, 0 BLOCKER. Proposed Debt (Low, not created): TD-1 `resolve_detailed_variables`
    CC 15 / ND 3 unregistered; TD-6 `make test` summary counts files, not items.
  - [x] Accepted, no issue: TD-2 frozen scope with mutable sets, TD-3 `has_collection` once,
    TD-4 module 386 -> 466 lines, TD-5 stale PYPOST-1672 note (corrected in Step 6).
  - [x] Pre-existing: TD-7 native Qt crashes in the full suite -> PYPOST-1636.
  - [x] Jira read-only (JQL): no owner for TD-1 / TD-6. Timeout markers present (no blocker).
  - Review: PASS; Phase C: SAFE TO CLOSE; Phase D: PYPOST-1728 (TD-1), PYPOST-1729 (TD-6) created
- [x] **STEP 8: Dev Docs**
  - Artifact: `ai-tasks/PYPOST-1718/70-dev-docs.md`.
  - [x] `doc/dev/maintainability_audit.md` § Complexity Hotspots: PYPOST-1718 Done (`CC 4` /
    `ND 1`, was `79` / `5`); audit table kept as historical baseline (`ef032ce3`); PYPOST-1717 /
    PYPOST-1718 Done, six open; `resolve_detailed_variables` unregistered -> PYPOST-1728.
  - [x] `doc/dev/function_complexity_gate.md`: owner row Done with renamed method keys; summary
    examples `24` entries; `resolve 79` report and lambda-rule text labelled `ef032ce3`.
  - [x] Verified unchanged: `collection_scoped_variables.md`, `library_manifest_and_overlay.md`
    (behaviour / public API only).
  - [x] `make lint`, `make verify-ai-tasks` exit 0.
  - Review: FAIL (1 gap: `make complexity-report` does not exist at `ef032ce3` → `024814c4`)
    → fixed by orchestrator → PASS
- [x] **COMMIT: Commit Changes**
  - `make check`: lint, check-complexity (24 entries, 0 violations), verify-ai-tasks pass;
    `make test` 517 files, 498 passed / 12 failed / 7 skipped: the PYPOST-1620 baseline set plus
    `test_env_persistence_e2e.py` (native crash; also crashes with the base resolver restored, so
    pre-existing) → PYPOST-1636 (comment). No resolver test failed.

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1718/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1718/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1718/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1718/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1718/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
