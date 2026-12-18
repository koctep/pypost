# Roadmap: PYPOST-1749

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded the six limits and behavior guarantees in `10-requirements.md`.
  - Follow [plan A](../PYPOST-1674/20-architecture.md) and shared checks. The presenter starts
    at 532 lines after PYPOST-1748.
- [x] **STEP 2: High-Level Architecture Design**
  - Planned six extractions, patch compatibility and live size checks in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - `make test PYTEST_ARGS=tests/test_module_headroom.py` failed all six size assertions.
    In plan order, measured lines were 83, 170, 532, 264, 399 and 129. All cap checks passed.
- [x] **STEP 4: Development**
  - [x] Shared strategy lookup and covered explicit empty maps (72/83 lines).
  - [x] Extracted worker injection diagnostics (160/180).
  - [x] Shared saved-item insertion and tested MCP selection retention (479/535).
  - [x] Moved strict expression checks into the render helpers (230/265).
  - [x] Extracted sanitized MCP result formatting (357/407).
  - [x] Delegated request-first resolution against the live WebSocket index (117/131).
  - [x] Regenerated the snapshot via `make baseline-metrics`. All 16 focused files passed,
    including the headroom regression and snapshot comparison.
  - [x] Review fix moved lookup to the strategy module and restored dispatch formatting
    (70/83 lines). Refreshed the snapshot and passed five focused files again.
- [x] **STEP 5: Code Cleanup**
  - Recorded post-fix checks and timeout coverage in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - Recorded logger routing, execution IDs and metrics checks in `50-observability.md`.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded nine baseline failures by file and one intermittent file in `60-tech-debt.md`.
- [x] **STEP 8: Dev Docs**
  - Mapped six helper modules and documented reserve checks in `doc/dev/solid_audit.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1749/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1749/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1749/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1749/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1749/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
