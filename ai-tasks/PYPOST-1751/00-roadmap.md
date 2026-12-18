# Roadmap: PYPOST-1751

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded the five modules, the limit rule and acceptance criteria in `10-requirements.md`.
- [x] **STEP 2: High-Level Architecture Design**
  - Planned a data-only `FILE_CAPS` change, the red test and the checks in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - Red test: `tests/test_solid_audit_baseline.py::test_mid_size_module_cap_registered`.
  - Command: `make test PYTEST_ARGS="tests/test_solid_audit_baseline.py"`.
  - Observed: all five cases fail with `AssertionError: assert None == <limit>` because the
    modules are not in `FILE_CAPS`; the seven existing tests pass.
- [x] **STEP 4: Development**
  - [x] Registered the five limits in `FILE_CAPS` (1012, 943, 874, 828, 808); the measured
    sizes match the requirements table.
  - [x] Regenerated `ai-tasks/PYPOST-376/baseline-metrics.md`: exactly five added rows.
  - Tests: the four focused files pass, including the unmodified Step 3 test.
  - Static: `lint`, `typecheck`, `check-complexity`, `check-baseline-metrics` and
    `verify-ai-tasks` pass.
- [x] **STEP 5: Code Cleanup**
  - Read the whole diff; no code changes were needed.
  - The five static checks pass; results and coverage limits are in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - No logs or metrics are needed: no application code changed. `50-observability.md` describes
    how a violated limit and an outdated snapshot are reported.
- [x] **STEP 7: Technical Debt Analysis**
  - No BLOCKER and no new issue to file; details are in `60-tech-debt.md`.
  - Existing debt: the outdated table in `doc/dev/solid_audit.md` (PYPOST-1702) and `scripts/`
    outside lint and typecheck (PYPOST-1725).
  - Full `make test`: 523 files passed, 9 failed, 7 skipped. The nine files also failed before this
    task and have Jira issues; there are no new failures.
- [x] **STEP 8: Dev Docs**
  - Documented the five limits and how to maintain them in `doc/dev/solid_audit.md`; noted their
    registration in `doc/dev/maintainability_audit.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1751/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1751/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1751/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1751/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1751/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
