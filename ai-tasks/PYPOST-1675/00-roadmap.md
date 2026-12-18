# Roadmap: PYPOST-1675

## Task Metadata

- **Implementation language** — Markdown and Jira records. Python belongs to the child tasks.

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded the epic scope, child issue contents and Jira checks in `10-requirements.md`.
  - Measured TD-10 again at `be6797f4`: 62 handlers in the four modules, 10 listed silent sites,
    24 direct dialog calls and 205 handlers in `pypost/` against the epic's limit of 204.
- [x] **STEP 2: High-Level Architecture Design**
  - Split the epic into four children in `20-architecture.md`: A persistence (13 handlers),
    B supervisor and WebSocket transport (20 + 3), C registry, library presenter and file readers
    (12 + 17), D library dialogs (24 calls). Expected codebase count: 187.
  - Broad handlers log call frames without the exception message, so secrets stay out of the logs.
- [x] **STEP 3: Failing Repro Test**
  - N/A — no behavioral change. This task creates planning records and Jira issues. Each child
    writes its own failing tests.
- [x] **STEP 4: Development**
  - Created PYPOST-1756 (5 SP), PYPOST-1757 (5), PYPOST-1758 (8) and PYPOST-1759 (3) in sprint
    2136. Both Jira checks pass; evidence is in `30-development.md`.
- [x] **STEP 5: Code Cleanup**
  - Planning records are consistent; no Python code changed.
- [x] **STEP 6: Observability**
  - No runtime change. The children own the logging work.
- [x] **STEP 7: Technical Debt Analysis**
  - No new debt. All work is tracked in the four children and in the linked open issues.
- [x] **STEP 8: Dev Docs**
  - Added the TD-10 delivery order to `doc/dev/maintainability_audit.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1675/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1675/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- `ai-tasks/PYPOST-1675/30-development.md`

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1675/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1675/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1675/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
