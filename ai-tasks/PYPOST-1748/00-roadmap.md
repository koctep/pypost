# Roadmap: PYPOST-1748

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded tree and import behavior, scope and acceptance criteria in `10-requirements.md`.
  - Jira requires typed parameter dataclasses and at most seven inputs per constructor
    excluding `self`, with all callers migrated. See the [plan](../PYPOST-1674/20-architecture.md).
- [x] **STEP 2: High-Level Architecture Design**
  - Planned typed callback groups, ownership and regression checks in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - `tests/test_collection_action_dependencies.py` failed as expected before migration.
    Tree and import constructors take 19 and 16 inputs respectively, above the limit of seven.
- [x] **STEP 4: Development**
  - [x] Grouped tree operations and events, keeping optional callbacks and delegate wiring.
  - [x] Grouped import callbacks, library services and runtime settings with explicit ownership.
  - [x] Migrated presenter and test callers. Both constructors take six inputs.
  - [x] Added ownership coverage and passed ten focused test files including the Step 3 repro.
  - [x] Passed `make lint`, `make check-baseline-metrics` and `make typecheck` (175 known errors).
- [x] **STEP 5: Code Cleanup**
  - Checked all callers, timeouts, formatting and static analysis in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - Verified tracker routing, wait logs and cancellation metrics in `50-observability.md`.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded baseline and intermittent failures with Jira links in `60-tech-debt.md`.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/collection_tree_actions.md` and `doc/dev/collection_import.md`
    with typed groups, optional settings and ownership rules.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1748/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1748/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development
  - [x] Grouped tree operations and events, keeping optional callbacks and delegate wiring.
  - [x] Grouped import callbacks, library services and runtime settings with explicit ownership.
  - [x] Migrated presenter and test callers. Both constructors take six inputs.
  - [x] Added ownership coverage and passed ten focused test files including the Step 3 repro.
  - [x] Passed `make lint`, `make check-baseline-metrics` and `make typecheck` (175 known errors).

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup
  - Checked all callers, timeouts, formatting and static analysis in `40-code-cleanup.md`.

- `ai-tasks/PYPOST-1748/40-code-cleanup.md`

### STEP 6: Observability
  - Verified tracker routing, wait logs and cancellation metrics in `50-observability.md`.

- `ai-tasks/PYPOST-1748/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1748/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
