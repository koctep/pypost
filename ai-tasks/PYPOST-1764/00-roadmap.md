# Roadmap: PYPOST-1764

## Task Metadata

- **Implementation language** — Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded authorization, recovery and disclosure criteria in `10-requirements.md`.
- [x] **STEP 2: High-Level Architecture Design**
  - Planned local fault controls and credential observations in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - N/A — no behavioral change. These probes characterize the existing proxy.
- [x] **STEP 4: Development**
  - Added loopback rotation, disclosure, failure and recovery probes.
  - Ran `make test-mcp-proxy-wire` with 20 passes and 3 strict expected failures.
  - Confirmed the truncated response stall with `--runxfail` after testing recovery.
  - Moved the authorization module into `tests/integration/`. Two isolated
    `tests/test_history_panel.py` runs then passed in 1.18 s and 1.23 s.
    The wire rerun recorded 20 passes and 3 strict expected failures in 32.05 s.
- [x] **STEP 5: Code Cleanup**
  - Recorded line wrapping, timeout coverage and validation in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - Recorded diagnostic boundaries and the disconnect signal in `50-observability.md`.
- [x] **STEP 7: Technical Debt Analysis**
  - Preserved baseline triage and recorded the disconnect defect in `60-tech-debt.md`.
- [x] **STEP 8: Dev Docs**
  - Added outcomes, trust boundaries and a reproduction command to
    `doc/dev/mcp_runtime_validation.md`.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1764/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1764/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- `tests/integration/test_mcp_proxy_authorization.py`, `tests/helpers/mcp_proxy_wire.py` and `Makefile`
- [JUnit results](mcp-proxy-wire.xml)

### STEP 5: Code Cleanup
  - Recorded line wrapping, timeout coverage and validation in `40-code-cleanup.md`.

- `ai-tasks/PYPOST-1764/40-code-cleanup.md`

### STEP 6: Observability
  - Recorded diagnostic boundaries and the disconnect signal in `50-observability.md`.

- `ai-tasks/PYPOST-1764/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1764/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
